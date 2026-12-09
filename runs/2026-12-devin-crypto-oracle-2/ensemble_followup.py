import argparse

import numpy as np
from scipy.special import expit, logit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import logistic, score, splits, walk_forward
from combiner import EXPERTS, INNER, calibrated
from dev import DAY, END, load_candles
from ensemble_audit import N, execution_returns, fold_calibration, log_tape, read_ledger
from history import early_candles, historical_dataset

FAMILIES = {
    "linear": ("daily", "flow"),
    "sequence": ("reservoir", "tcn", "attention"),
    "trees": ("boosting", "forest"),
    "other nonlinear": ("symbolic", "quantiles", "analog"),
}
BANDS = ((.5, .5), (.51, .49), (.53, .47), (.55, .45), (.57, .49))


def ablate():
    data, panels = read_ledger()
    score("Full calibration", fold_calibration(data[1], panels), data)
    for label, omitted in FAMILIES.items():
        selected = [j for j, name in enumerate(EXPERTS) if name not in omitted]
        score(f"Omit {label}", fold_calibration(data[1], panels, selected), data, len(FAMILIES))


def online_probabilities(inner, labels, outer, outcomes):
    train = logit(inner.mean(1).clip(.02, .98)).reshape(-1, 1)
    test = logit(outer.mean(1).clip(.02, .98))
    if np.unique(labels).size < 2:
        intercept = logit((labels.sum()+1)/(len(labels)+2))
        slope = 0.0
    else:
        model = LogisticRegression(C=.5, max_iter=500).fit(train, labels)
        intercept, slope = float(model.intercept_[0]), float(model.coef_[0, 0])
        if slope < 0:
            intercept, slope = logit(labels.mean()), 0.0
    result = []
    for x, y in zip(test, outcomes, strict=True):
        call = expit(intercept + slope*x)
        result.append(call)
        error = call - float(y)
        intercept -= .025*error
        slope = max(0, slope - .025*error*x)
    return np.asarray(result)


def online():
    data, panels = read_ledger()
    truth = data[1] > 0
    frozen = fold_calibration(data[1], panels)
    adaptive = np.concatenate([online_probabilities(inner, truth[left-len(inner):left], outer,
                                                   truth[left:right])
                               for left, right, inner, outer in panels])
    for name, forecast in (("Frozen calibration", frozen), ("Online calibration", adaptive)):
        score(name, forecast, data)
        print(f"{name} Brier score: {brier_score_loss(truth[-N:], forecast):.6f}.")


def era_weights(size, half_life):
    return np.exp2(np.arange(1-size, 1)/half_life)


def recency():
    data = historical_dataset(early_candles()+load_candles())
    x, y = data[:2]
    score("Unweighted long history", walk_forward(logistic, x, y), data)
    for half_life in (180, 540):
        predictions = []
        for left, right in splits(len(y)):
            weights = era_weights(left, half_life)
            weights /= weights.mean()
            scaler = StandardScaler().fit(x[:left], sample_weight=weights)
            model = LogisticRegression(C=.1, max_iter=1000, random_state=42)
            model.fit(scaler.transform(x[:left]), y[:left]>0, sample_weight=weights)
            predictions.extend(model.predict_proba(scaler.transform(x[left:right]))[:, 1])
        score(f"Half-life {half_life}d", np.asarray(predictions), data, 2)


def band_positions(probabilities, entry, exit, initial=False):
    current = initial
    positions = []
    for p in probabilities:
        if p >= entry:
            current = True
        elif p < exit:
            current = False
        positions.append(current)
    return np.asarray(positions)


def select_band(probabilities, execution):
    return max(BANDS, key=lambda band: log_tape(band_positions(probabilities, *band), execution)[0].sum())


def policy():
    data, panels = read_ledger()
    y = data[1]
    execution = execution_returns(data)
    frozen = fold_calibration(y, panels)
    positions = []
    selected = []
    previous = False
    for left, right, inner, _ in panels:
        truth = y[left-len(inner):left] > 0
        # Keep the last inner validation target out of selection: its execution mark is the first outer open.
        validation = calibrated(inner[:-INNER], truth[:-INNER], inner[-INNER:-1])
        band = select_band(validation, execution[left-INNER:left-1])
        selected.append(f"{band[0]:.2f}/{band[1]:.2f}")
        start = len(y) - N
        path = band_positions(frozen[left-start:right-start], *band, initial=previous)
        positions.extend(path)
        previous = path[-1]
    score("Frozen calibration", frozen, data)
    score("Nested fee-aware band", np.asarray(positions), data)
    print(f"Prior-selected entry/exit bands: {', '.join(selected)}; "
          f"{log_tape(positions, execution[-N:])[1]} position changes.")


def sign_rate_tape(targets, weekdays):
    successes = np.zeros(7)
    totals = np.zeros(7)
    forecasts = []
    for target, weekday in zip(targets, weekdays, strict=True):
        global_rate = (1 + successes.sum()) / (2 + totals.sum())
        calendar = (60*global_rate + successes[weekday]) / (60 + totals[weekday])
        forecasts.append((global_rate, calendar))
        successes[weekday] += target
        totals[weekday] += 1
    return np.asarray(forecasts)


def controls():
    data, panels = read_ledger()
    truth = data[1] > 0
    weekdays = [(END - days*DAY).weekday() for days in range(len(truth), 0, -1)]
    global_rate, calendar = sign_rate_tape(truth, weekdays)[-N:].T
    for name, forecast in (("Always long", np.ones(N)), ("Expanding sign rate", global_rate),
                           ("Weekday sign rate", calendar), ("Frozen calibration", fold_calibration(data[1], panels))):
        score(name, forecast, data, 2 if name in ("Expanding sign rate", "Weekday sign rate") else 1)
        print(f"{name}: Brier={brier_score_loss(truth[-N:], forecast):.6f}; "
              f"long {np.count_nonzero(forecast >= .5)}/{N} days.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in (ablate, online, recency, policy, controls)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
