import argparse

import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import brier_score_loss
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, splits
from dev import load_candles
from market import cross_features, load_bars
from reframes_more import volatility_scaling


def target_paths(length):
    hourly = load_bars("BTCUSDT", "1h").reshape(-1, 24, 4)[-length:]
    closes = np.array([c.close for c in load_candles()][-length-1:])
    return np.log(np.column_stack((closes[:-1], hourly[:, :-1, 1], closes[1:]))/closes[:-1, None])


def paired_multinomial(data, x, y, classes, up_bit, label):
    direct, compound = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        model = LogisticRegression(C=.1, max_iter=1000, random_state=42)
        model.fit(z[:left], classes[:left])
        compound.extend(model.predict_proba(z[left:])[:, (model.classes_ & up_bit) != 0].sum(1))
        direct.extend(logistic(x[:left], y[:left], x[left:right]))
    score("Matched direct logistic", np.asarray(direct), data)
    score(label, np.asarray(compound), data)


def half_day():
    data = dataset()
    x, y = data[:2]
    path = target_paths(len(y))
    classes = 4*(y>0)+2*(path[:, 12]>0)+(path[:, -1]>path[:, 12])
    paired_multinomial(data, x, y, classes, 4, "Half-day path-class marginal sign")


def first_touches(path, scale):
    crossed = abs(path) >= scale[:, None]
    index = crossed.argmax(1)
    value = path[np.arange(len(path)), index]
    return np.where(crossed.any(1), np.where(value > 0, 2, 1), 0)


def passage():
    data = dataset()
    x, y = data[:2]
    touched = first_touches(target_paths(len(y))[20:, 1:], volatility_scaling(y))
    classes = 2*touched+(y[20:]>0)
    paired_multinomial(data, x[20:], y[20:], classes, 1, "First-passage marginal sign")


def markov_distribution(initial, transitions, ticks):
    p = np.eye(4)[initial, :, None]
    start = 0
    for matrix, jumps in zip(transitions, ticks, strict=True):
        nxt = matrix.T @ p
        lower, upper = min(jumps), max(jumps)
        p = np.zeros((4, nxt.shape[1]+upper-lower))
        start += lower
        for state, shift in enumerate(jumps-lower):
            p[state, shift:shift+nxt.shape[1]] = nxt[state]
    return p.sum(0), start


def fit_hourly_states(increments, left):
    training = increments[:left]
    lower, upper = np.quantile(training, [.15, .85])
    cuts = (min(lower, -1e-9), 0., max(upper, 1e-9))
    state = np.searchsorted(cuts, increments, side="left")
    previous = np.column_stack((np.r_[0, state[:-1, -1]], state[:, :-1]))
    matrices, jumps = [], []
    for hour in range(24):
        coded = 4*previous[1:left, hour]+state[1:left, hour]
        count = np.bincount(coded, minlength=16).reshape(4, 4)+1
        matrices.append(count/count.sum(1, keepdims=True))
        medians = []
        for k in range(4):
            local = training[:, hour][state[:left, hour] == k]
            pooled = training[state[:left] == k]
            sample = local if len(local) else pooled
            medians.append(np.median(sample) if len(sample) else 0.)
        jumps.append(np.rint(np.asarray(medians)/.0002).astype(int))
    return state, matrices, jumps


def hourly_markov():
    data = dataset()
    x, y = data[:2]
    increments = np.diff(target_paths(len(y)), axis=1)
    direct, process = [], []
    for left, right in splits(len(y)):
        state, matrices, jumps = fit_hourly_states(increments[:right], left)
        probs = []
        for k in range(4):
            distribution, origin = markov_distribution(k, matrices, jumps)
            probs.append(distribution[np.arange(len(distribution))+origin > 0].sum())
        process.extend(np.asarray(probs)[state[left-1:right-1, -1]])
        direct.extend(logistic(x[:left], y[:left], x[left:right]))
    score("Daily logistic", np.asarray(direct), data)
    score("Hour-conditioned Markov endpoint", np.asarray(process), data)


def trajectory_basis():
    data = dataset()
    x, y = data[:2]
    increments = np.diff(target_paths(len(y))[:, ::4], axis=1)
    np.testing.assert_allclose(increments.sum(1), y, atol=1e-12)
    base, reconstructed = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        observed = increments[:left]
        mean = observed.mean(0)
        _, _, axes = np.linalg.svd(observed-mean, full_matrices=False)
        basis = axes[:3]
        loadings = (observed-mean) @ basis.T
        path = Ridge(alpha=30).fit(z[:left], loadings).predict(z[left:]) @ basis + mean
        baseline = Ridge(alpha=30).fit(z[:left], y[:left]).predict(z[left:])
        base.extend(baseline >= 0)
        reconstructed.extend(path.sum(1) >= 0)
    score("Direct endpoint ridge", np.asarray(base), data)
    score("Reconstructed trajectory sign", np.asarray(reconstructed), data)


def normalized_paths(path):
    increments = np.diff(path, axis=1)
    activity = abs(increments)
    total = activity.sum(1, keepdims=True)
    profile = np.divide(activity, total, out=np.full_like(activity, 1/activity.shape[1]), where=total>0)
    return np.cumsum(profile, axis=1), path[:, 1:]/np.sqrt((increments**2).sum(1, keepdims=True)).clip(1e-8)


def transport():
    data = dataset()
    y = data[1][1:]
    cdf, cumulative = normalized_paths(target_paths(len(y)+1)[:-1])
    euclidean, transport_votes = [], []
    for left, right in splits(len(y)):
        train = y[:left]>0
        for i in range(left, right):
            a = ((cumulative[:left]-cumulative[i])**2).mean(1)
            b = abs(cdf[:left]-cdf[i]).mean(1)+.1*abs(cumulative[:left, -1]-cumulative[i, -1])
            for output, distance in ((euclidean, a), (transport_votes, b)):
                top = np.argsort(distance, kind="stable")[:40]
                output.append((train[top].sum()+1)/42)
    score("Euclidean trajectory neighbors", np.asarray(euclidean), data)
    score("Transport path-activity neighbors", np.asarray(transport_votes), data)


def pooled_thresholds():
    data = dataset()
    x, y = data[:2]
    relative = y[20:]/volatility_scaling(y)
    x, y = x[20:], y[20:]
    direct, pooled = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        cuts = np.r_[0., np.quantile(relative[:left], [.1, .3, .7, .9])]
        design = np.column_stack((np.repeat(z[:left], len(cuts), axis=0), np.tile(cuts, left)))
        answer = (relative[:left, None] > cuts).ravel()
        model = LogisticRegression(C=.1/len(cuts), max_iter=1000, random_state=42).fit(design, answer)
        query = np.column_stack((z[left:], np.zeros(right-left)))
        pooled.extend(model.predict_proba(query)[:, 1])
        direct.extend(logistic(x[:left], y[:left], x[left:right]))
    for name, p in (("Matched binary logistic", direct), ("Pooled threshold-response logistic", pooled)):
        score(name, np.asarray(p), data)
        print(f"{name} Brier={brier_score_loss(y[-len(p):]>0, p):.6f}.")


def market_relative():
    bars = [load_bars(pair, "1d") for pair in ("ETHUSDT", "BNBUSDT")]
    data = dataset(np.column_stack([cross_features(b) for b in bars]))
    x, y = data[:2]
    market = np.mean([np.diff(np.log(b[:, 1]))[-len(y):] for b in bars], axis=0)
    labels = 2*(y>0)+(y>market)
    paired_multinomial(data, x, y, labels, 2, "Relative-market state marginal sign")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = (half_day, passage, hourly_markov, trajectory_basis, transport,
               pooled_thresholds, market_relative)
    commands = {fn.__name__: fn for fn in methods}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
