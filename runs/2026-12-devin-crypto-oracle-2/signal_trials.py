import argparse

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, splits, walk_forward
from ensemble_audit import read_ledger
from fresh import normal_scores
from market import load_bars
from rank_audit import PARTITIONS, fold_bounds, lagged_data
from reframes_more import volatility_scaling


def session_features(bars):
    opened, closed, volume, buy = bars.transpose(2, 0, 1)
    total = volume.sum(1)
    flow = np.divide((2*buy-volume).sum(1), total, out=np.zeros_like(total), where=total>0)
    variance = (np.log(closed/opened)**2).sum(1)
    return np.column_stack((np.log(closed[:, -1]/opened[:, 0]), np.sqrt(variance), flow))


def boundaries():
    bars = load_bars("BTCUSDT", "5m").reshape(-1, 288, 4)
    reference = dataset()
    score("Daily-only logistic", walk_forward(logistic, *reference[:2]), reference)
    for label, sample in (("Full prior day", bars), ("Without initial 5m bar", bars[:, 1:]),
                          ("Without final 5m bar", bars[:, :-1])):
        data = dataset(session_features(sample))
        score(label, walk_forward(logistic, *data[:2]), data, 3)


def payoff_weights(y, scale, asymmetric):
    magnitude = np.clip(np.abs(y)/scale, .25, 3)
    if asymmetric:
        low = scale <= np.median(scale)
        favored = ((y > 0) == low)
        magnitude *= np.where(favored, 1.75, 1.)
    return magnitude / magnitude.mean()


def regime_weighted():
    data, _ = read_ledger()
    x, y = data[:2]
    scale = volatility_scaling(y)
    x, y = x[20:], y[20:]
    predictions = [[], []]
    for left, right in splits(len(y)):
        for asymmetric, forecast in enumerate(predictions):
            weights = payoff_weights(y[:left], scale[:left], asymmetric)
            scaler = StandardScaler().fit(x[:left], sample_weight=weights)
            model = LogisticRegression(C=.1, max_iter=1000, random_state=42)
            model.fit(scaler.transform(x[:left]), y[:left]>0, sample_weight=weights)
            forecast.extend(model.predict_proba(scaler.transform(x[left:right]))[:, 1])
    score("Matched unweighted logit", walk_forward(logistic, x, y), data)
    for name, forecast in zip(("Symmetric payoff weights", "Regime-asymmetric payoff weights"),
                              predictions, strict=True):
        score(name, np.asarray(forecast), data, 2)


def clipped_level(y, scale):
    level = innovation = 0.0
    out = []
    for value, sigma in zip(y, scale, strict=True):
        out.append((level/sigma, innovation))
        innovation = (value-level)/sigma
        level += .06*sigma*np.clip(innovation, -1.5, 1.5)
    return np.asarray(out)


def level_data(data):
    x, y = data[:2]
    state = clipped_level(y[20:], volatility_scaling(y))
    return np.column_stack((x[20:], state)), y[20:], data[2][20:], data[3]


def level_votes(all_features, y, folds):
    plain, enhanced = [], []
    for left, right in folds:
        z = normal_scores(all_features[:left], all_features[:right])
        plain.extend(logistic(z[:left, :10], y[:left], z[left:, :10]))
        enhanced.extend(logistic(z[:left], y[:left], z[left:]))
    return np.asarray(plain), np.asarray(enhanced)


def robust_level():
    data, _ = read_ledger()
    prepared = level_data(data)
    plain, enhanced = level_votes(*prepared[:2], splits(len(prepared[1])))
    score("Matched rank-only logistic", plain, prepared)
    score("Robust level and prior innovation", enhanced, prepared)


def level_audit():
    data, _ = read_ledger()
    prepared = level_data(data)
    for partition in PARTITIONS:
        label = "/".join(map(str, partition))
        base, state = level_votes(*prepared[:2], fold_bounds(len(prepared[1]), partition))
        score(f"Matched rank-only {label}", base, prepared, 3)
        score(f"Robust level {label}", state, prepared, 3)
    delayed = lagged_data(prepared, 1)
    base, state = level_votes(*delayed[:2], splits(len(delayed[1])))
    score("Matched rank-only 1d stale", base, delayed, 3)
    score("Robust level 1d stale", state, delayed, 3)


def magnitude_classes(returns):
    return 2*(returns>0) + (np.abs(returns)>np.median(np.abs(returns)))


def multiclass():
    data, _ = read_ledger()
    x, y = data[:2]
    forecasts = []
    for left, right in splits(len(y)):
        scaler = StandardScaler().fit(x[:left])
        model = LogisticRegression(C=.1, max_iter=1000, random_state=42)
        model.fit(scaler.transform(x[:left]), magnitude_classes(y[:left]))
        forecasts.extend(model.predict_proba(scaler.transform(x[left:right]))[:, model.classes_ >= 2].sum(1))
    score("Binary matched logistic", walk_forward(logistic, x, y), data)
    score("Marginalized sign-magnitude logistic", np.asarray(forecasts), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in (boundaries, regime_weighted, robust_level, multiclass, level_audit)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
