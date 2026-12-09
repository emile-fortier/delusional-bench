import argparse

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import FEE, FOLDS, dataset, logistic, score, splits
from ensemble_audit import execution_returns
from market import load_bars
from path_representations import target_paths


def rolling_design(hourly):
    closes = np.log(hourly[:, 1])
    ticks = np.arange(169, len(hourly)-23)
    row = ticks-1
    returns = [closes[row]-closes[row-gap] for gap in (6, 12, 24, 72, 168)]
    windows = np.lib.stride_tricks.sliding_window_view(hourly[:, 2:], 24, axis=0)[ticks-24]
    volume = windows[:, 0, :].sum(1)
    imbalance = (2*windows[:, 1, :].sum(1)-volume)/volume.clip(1e-8)
    covariates = np.column_stack((*returns, imbalance, np.log1p(volume), (ticks%24)/24))
    return ticks, covariates, closes[ticks+23]-closes[row]


def rolling_transfer():
    data = dataset()
    y = data[1]
    hourly = load_bars("BTCUSDT", "1h")
    ticks, x, moving_target = rolling_design(hourly)
    midnight = np.flatnonzero(ticks%24 == 0)[-len(y):]
    np.testing.assert_allclose(moving_target[midnight], y, atol=1e-12)
    base, transfer = [], []
    for left, right in splits(len(y)):
        train, test = midnight[:left], midnight[left:right]
        boundary = ticks[test[0]]
        multiple = (ticks%6 == 0) & (ticks>=ticks[midnight[0]]) & (ticks+24<=boundary)
        base.extend(logistic(x[train], y[:left], x[test]))
        transfer.extend(logistic(x[multiple], moving_target[multiple], x[test]))
        print(f"Fold training counts: midnight={len(train)}, rolling={multiple.sum()}.")
    score("Midnight-only training", np.asarray(base), data)
    score("Rolling 24-hour training", np.asarray(transfer), data)


def learned_weights(x, gap=28):
    adjacent = (x[1:]-x[:-1])**2
    far = (x[gap:]-x[:-gap])**2
    design = np.r_[adjacent, far]
    labels = np.repeat([0, 1], [len(adjacent), len(far)])
    model = LogisticRegression(C=.1, max_iter=1000, random_state=42).fit(design, labels)
    importance = model.coef_[0].clip(0)
    return .25+.75*importance/importance.mean() if importance.any() else np.ones(x.shape[1])


def adjacency_predictions(data):
    x, y = data[:2]
    reference, self_supervised = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        weights = learned_weights(z[:left])
        flags = y[:left]>0
        for row in z[left:]:
            d = (z[:left]-row)**2
            for output, distance in ((reference, d.sum(1)), (self_supervised, d @ weights)):
                indices = np.argsort(distance, kind="stable")[:40]
                output.append((flags[indices].sum()+1)/42)
    return np.asarray(reference), np.asarray(self_supervised)


def adjacent_metric():
    data = dataset()
    reference, self_supervised = adjacency_predictions(data)
    score("Unweighted daily neighbors", reference, data)
    score("Adjacency-trained diagonal metric", self_supervised, data)


def relabel_probability(probability, proxy_labels, official_labels):
    rates = [((official_labels[proxy_labels == side]).sum()+.5)/((proxy_labels == side).sum()+1)
             for side in (False, True)]
    return rates[0]+(rates[1]-rates[0])*probability


def shifted_supervision():
    data = dataset()
    x, y = data[:2]
    proxy = target_paths(len(y))[:, -2]
    true, raw, corrected = [], [], []
    for left, right in splits(len(y)):
        train, query = x[:left], x[left:right]
        true.extend(logistic(train, y[:left], query))
        approx = logistic(train, proxy[:left], query)
        raw.extend(approx)
        corrected.extend(relabel_probability(approx, proxy[:left]>0, y[:left]>0))
    print(f"Proxy and official labels disagree on {np.count_nonzero((proxy>0)!=(y>0))} "
          f"of {len(y)} eligible rows.")
    for name, p in (("Official label logistic", true), ("Raw shifted label forecast", raw),
                    ("Transition-corrected shifted label", corrected)):
        score(name, np.asarray(p), data)


def fee_frontier(labels, moves, fee):
    cost = np.log1p(-fee)
    table = np.full((2, len(labels)+1), -np.inf)
    table[0, 0] = 0.
    for label, move in zip(labels, moves, strict=True):
        updated = np.full_like(table, -np.inf)
        for position in (0, 1):
            gain = np.maximum(table[position], table[1-position]+cost)+position*move
            if position == int(label):
                updated[position, 1:] = gain[:-1]
            else:
                updated[position] = gain
        table = updated
    return np.maximum(table[0], table[1]+cost)


def frontier():
    data = dataset()
    n = sum(FOLDS)
    moves = execution_returns(data)[-n:]
    flags = data[1][-n:]>0
    best = fee_frontier(flags, moves, FEE)
    floor = (3*n+4)//5
    for title, value in (("Unconstrained oracle", best.max()), ("At least 60% correct", best[floor:].max()),
                         ("All directions correct", best[-1]), ("Buy-and-hold", moves.sum())):
        print(f"{title} return: {np.expm1(value):+.2%}; log wealth={value:.6f}.")
    print(f"Unconstrained optimal hit count: {best.argmax()}/{n}; "
          f"hit count at constrained optimum: {floor+best[floor:].argmax()}/{n}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = {fn.__name__: fn for fn in (rolling_transfer, adjacent_metric, shifted_supervision, frontier)}
    parser.add_argument("command", choices=methods)
    with threadpool_limits(limits=1):
        methods[parser.parse_args().command]()
