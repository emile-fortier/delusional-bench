import argparse

import numpy as np
from scipy.special import logit
from sklearn.linear_model import LogisticRegression, QuantileRegressor
from sklearn.metrics import brier_score_loss
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import logistic, score, splits
from dev import load_candles
from ensemble_audit import N, fold_calibration, read_ledger
from ensemble_followup import era_weights
from history import early_candles, historical_dataset
from ladder import volatility_era
from rank_audit import PARTITIONS, fold_bounds


def trigger_stress():
    data = historical_dataset(early_candles()+load_candles())
    x, y = data[:2]
    for partition in PARTITIONS:
        predictions = [[], [], []]
        counts = []
        for left, right in fold_bounds(len(y), partition):
            triggers = volatility_era(x[:left-179, 4])
            last = int(triggers[-1]) if len(triggers) else 0
            counts.append(left-last)
            for values, start in zip(predictions, (0, max(0, left-260), last), strict=True):
                values.extend(logistic(x[start:left], y[start:left], x[left:right]))
        label = "/".join(map(str, partition))
        for name, values in zip(("Expanding", "Rolling 260d", "Triggered"), predictions, strict=True):
            score(f"{name} {label}", np.asarray(values), data, 2 if name == "Triggered" else 1)
        print(f"Triggered training counts for {label}: {counts}.")


def decayed_calibration(raw, y, weights, test):
    if not len(y):
        raise ValueError("cannot calibrate an empty history")
    if np.unique(y).size < 2:
        return np.full(len(test), (weights@y+1)/(weights.sum()+2))
    model = LogisticRegression(C=.5, max_iter=500).fit(raw[:, None], y, sample_weight=weights)
    if model.coef_[0, 0] < 0:
        return np.full(len(test), np.average(y, weights=weights))
    return model.predict_proba(test[:, None])[:, 1]


def decayed():
    data, panels = read_ledger()
    x, y = data[:2]
    single, split = [], []
    for left, right, inner, outer in panels:
        start = left-len(inner)
        labels = y[start:left] > 0
        weights = era_weights(len(inner), 90)
        weights /= weights.mean()
        raw = logit(inner.mean(1).clip(.02, .98))
        test = logit(outer.mean(1).clip(.02, .98))
        train_flow = x[start:left, 8] > 0
        test_flow = x[left:right, 8] > 0
        one = decayed_calibration(raw, labels, weights, test)
        two = one.copy()
        for flow in (False, True):
            training = train_flow == flow
            out = test_flow == flow
            if training.sum() >= 30 and out.any():
                two[out] = decayed_calibration(raw[training], labels[training], weights[training], test[out])
        single.extend(one)
        split.extend(two)
    names = ("Frozen calibration", "Single decayed calibration", "Flow-split decayed calibration")
    for label, forecast in zip(names, (fold_calibration(y, panels), single, split), strict=True):
        forecast = np.asarray(forecast)
        score(label, forecast, data)
        print(f"{label} Brier={brier_score_loss(y[-N:]>0, forecast):.6f}.")


def interpolated_sign(quantiles):
    ordered = np.sort(quantiles, axis=1)
    return np.asarray([1-np.interp(0, row, [.25, .50, .75]) for row in ordered])


def quantile_auto():
    data, _ = read_ledger()
    x, y = data[:2]
    x = x[:, :4]
    rank, median, probability = [], [], []
    for left, right in splits(len(y)):
        prior = np.sort(x[:left, 0])
        rank.extend(1-(np.searchsorted(prior, x[left:right, 0], side="right")+.5)/(left+1))
        scaler = StandardScaler().fit(x[:left])
        train, test = scaler.transform(x[:left]), scaler.transform(x[left:right])
        predictions = [QuantileRegressor(quantile=q, alpha=.0005, solver="highs")
                       .fit(train, y[:left]).predict(test) for q in (.25, .50, .75)]
        median.extend(predictions[1] > 0)
        probability.extend(interpolated_sign(np.column_stack(predictions)))
    for label, values in zip(("Last-return rank reversal", "Median quantile AR", "Interpolated quantile AR"),
                             (rank, median, probability), strict=True):
        score(label, np.asarray(values), data)


def state_rates(states, outcomes, test, parents):
    count = np.bincount(states, minlength=len(parents))
    hit = np.bincount(states, weights=outcomes, minlength=len(parents))
    return ((hit+20*parents)/(count+20))[test]


def ordinal():
    data, _ = read_ledger()
    x, y = data[:2]
    candle = 2*(x[:, 6]>0) + (x[:, 5]>0)
    one = candle[2:]
    pair = 4*one+candle[:-2]
    y = y[2:]
    constant, single, joint = [], [], []
    for left, right in splits(len(y)):
        truth = y[:left] > 0
        global_rate = (1+truth.sum())/(2+left)
        parents = state_rates(one[:left], truth, np.arange(4), np.repeat(global_rate, 4))
        constant.extend(np.repeat(global_rate, right-left))
        single.extend(parents[one[left:right]])
        joint.extend(state_rates(pair[:left], truth, pair[left:right], np.repeat(parents, 4)))
    for label, values in zip(("Unconditional sign rate", "One-day ordinal state", "Hierarchical ordinal states"),
                             (constant, single, joint), strict=True):
        score(label, np.asarray(values), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in (trigger_stress, decayed, quantile_auto, ordinal)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
