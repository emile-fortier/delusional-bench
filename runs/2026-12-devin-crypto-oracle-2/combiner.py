import argparse
from functools import partial

import numpy as np
from scipy.special import logit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from alt_models import analog
from campaign import logistic, score, splits
from dev import DATA
from engine import engine_data
from models import boosted, distribution, genetic, sequence
from next_models import tree
from temporal import fit as temporal_fit

LEDGER = DATA / "nested-experts.npz"
INNER = 90


def daily(fit, x, y, days):
    return fit(x[:, :10], y, days[:, :10])


EXPERTS = {
    "daily": partial(daily, logistic),
    "flow": logistic,
    "reservoir": partial(daily, sequence),
    "boosting": boosted,
    "forest": partial(tree, ("forest", 6, 35)),
    "symbolic": partial(daily, partial(genetic, seed=11)),
    "quantiles": partial(daily, distribution),
    "analog": partial(daily, partial(analog, count=45)),
    "tcn": partial(daily, partial(temporal_fit, "tcn")),
    "attention": partial(daily, partial(temporal_fit, "transformer")),
}


def expert_matrix(x, y, left, right, experts):
    return np.column_stack([fit(x[:left], y[:left], x[left:right]) for fit in experts.values()])


def split_ledgers(x, y, experts):
    for left, right in splits(len(y)):
        start = left - 3*INNER
        inner = np.vstack([expert_matrix(x, y, i, i+INNER, experts)
                           for i in range(start, left, INNER)])
        outer = expert_matrix(x, y, left, right, experts)
        yield inner, outer


def build():
    x, y, opens, final = engine_data()
    ledgers = {}
    for i, (inner, outer) in enumerate(split_ledgers(x, y, EXPERTS)):
        ledgers[f"inner{i}"], ledgers[f"outer{i}"] = inner, outer
        print(f"Fold {i+1}: {len(inner)} inner rows, {len(outer)} outer rows, {inner.shape[1]} experts.",
              flush=True)
    np.savez_compressed(LEDGER, x=x[:, :10], y=y, opens=opens, final=final, **ledgers)


def logistic_meta(x, y, test, strength):
    if np.unique(y).size < 2:
        return np.full(len(test), (np.sum(y)+1)/(len(y)+2))
    model = make_pipeline(StandardScaler(), LogisticRegression(C=strength, max_iter=500))
    return model.fit(x, y).predict_proba(test)[:, 1]


def calibrated(inner, y, outer):
    raw = logit(inner.mean(1).clip(.02, .98)).reshape(-1, 1)
    test = logit(outer.mean(1).clip(.02, .98)).reshape(-1, 1)
    if np.unique(y).size < 2:
        return np.full(len(test), (y.sum()+1)/(len(y)+2))
    model = LogisticRegression(C=0.5, max_iter=500).fit(raw, y)
    if model.coef_[0, 0] < 0:
        return np.full(len(test), y.mean())
    return model.predict_proba(test)[:, 1]


def prediction_sets(reference, y, target, alpha=.10):
    target = np.asarray(target)
    p_values = []
    for label in (False, True):
        calibration = np.sort((1-reference if label else reference)[y == label])
        tested = 1-target if label else target
        ge = len(calibration) - np.searchsorted(calibration, tested, side="left")
        p_values.append((ge+1)/(len(calibration)+1))
    return np.column_stack(p_values) > alpha


def meta_inputs(probability, market):
    first = probability[:, 0]
    return np.column_stack((np.abs(first-.5), probability.std(1),
                            np.abs(probability.mean(1)-first), market[:, [0, 4, 8]]))


def stacked(inner, y, outer):
    choices = (.03, .3, 3.0)
    train = logit(inner.clip(.02, .98))
    test = logit(outer.clip(.02, .98))
    ranked = [
        log_loss(y[-INNER:], logistic_meta(train[:-INNER], y[:-INNER], train[-INNER:], c), labels=[0, 1])
        for c in choices
    ]
    strength = choices[int(np.argmin(ranked))]
    return logistic_meta(train, y, test, strength), strength


def evaluate(kind):
    with np.load(LEDGER, allow_pickle=False) as stored:
        x, y, opens, final = (stored[k] for k in ("x", "y", "opens", "final"))
        observations = []
        baseline = []
        diagnostics = []
        for i, (left, right) in enumerate(splits(len(y))):
            inner, outer = (stored[f"{key}{i}"] for key in ("inner", "outer"))
            truth = y[left-len(inner):left] > 0
            average = outer.mean(1)
            raw = outer[:, 0] if kind == "meta" else average
            baseline.extend(raw)
            if kind == "calibration":
                predicted = calibrated(inner, truth, outer)
            elif kind == "conformal":
                sets = prediction_sets(inner.mean(1), truth, average)
                predicted = np.where(sets.sum(1)==1, sets[:, 1], average >= .5)
                diagnostics.extend(sets)
            elif kind == "meta":
                source = meta_inputs(inner, x[left-len(inner):left])
                labels = (inner[:, 0] >= .5) == truth
                reliability = logistic_meta(source, labels, meta_inputs(outer, x[left:right]), .1)
                flip = reliability < .45
                predicted = (raw >= .5) ^ flip
                diagnostics.extend(flip)
            else:
                predicted, strength = stacked(inner, truth, outer)
                diagnostics.append(strength)
            observations.extend(predicted)
    actual = y[-len(observations):] > 0
    data = (x, y, opens, final)
    score("Daily expert" if kind == "meta" else "Ten-expert equal weights", np.asarray(baseline), data)
    score(kind, np.asarray(observations), data)
    if kind == "calibration":
        for label, forecast in (("equal weights", baseline), ("calibrated", observations)):
            print(f"{label}: Brier={brier_score_loss(actual, forecast):.6f}, "
                  f"log loss={log_loss(actual, forecast):.6f}.")
    elif kind == "conformal":
        sets = np.asarray(diagnostics)
        covered = np.mean(sets[np.arange(len(actual)), actual.astype(int)])
        zero, one, two = np.bincount(sets.sum(1), minlength=3)
        print(f"Empirical set coverage {covered:.2%}; empty {zero}, singleton {one}, double {two}.")
    elif kind == "meta":
        print(f"Meta flips: {np.count_nonzero(diagnostics)}/{len(actual)}.")
    else:
        print(f"Prior inner-block strengths: {diagnostics}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=("build", "calibration", "conformal", "meta", "stack"))
    kind = parser.parse_args().kind
    with threadpool_limits(limits=1):
        build() if kind == "build" else evaluate(kind)
