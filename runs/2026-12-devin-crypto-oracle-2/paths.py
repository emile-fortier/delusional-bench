import argparse

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, splits, walk_forward
from dev import features, load_candles
from ensemble_audit import N, read_ledger
from fresh import normal_scores, rank_panels, rank_votes
from reframes_more import reflected_candles, volatility_scaling

REBUILT_DRAWS = 199


def flow_features(fit, x):
    cover = x[:, [4, 7]]
    controls = np.column_stack((cover, cover**2))
    residual = x[:, 8:10] - fit.predict(controls)
    trend = x[:, [2]]
    return np.column_stack((x[:, :8], residual, residual*np.maximum(trend, 0),
                            residual*np.minimum(trend, 0)))


def orthogonal_flow():
    data, _ = read_ledger()
    x, y = data[:2]
    forecasts = []
    for left, right in splits(len(y)):
        cover = x[:left, [4, 7]]
        controls = np.column_stack((cover, cover**2))
        decoder = make_pipeline(StandardScaler(), Ridge(alpha=25)).fit(controls, x[:left, 8:10])
        z = flow_features(decoder, x[:right])
        forecasts.extend(logistic(z[:left], y[:left], z[left:]))
    score("Raw additive daily logistic", walk_forward(logistic, x, y), data)
    score("Orthogonal flow with signed-trend interactions", np.asarray(forecasts), data)


def transition_table(training, cutoff):
    states = 2*(np.abs(training[:-1]) > cutoff) + (training[:-1] > 0)
    return np.asarray([(1+np.count_nonzero(training[1:][states == s] > 0)) /
                       (2+np.count_nonzero(states == s)) for s in range(4)])


def path_signs(initial, previous_large, probability, draws):
    previous = bool(initial)
    signs = []
    for large, draw in zip(previous_large, draws, strict=True):
        previous = draw < probability[2*int(large)+int(previous)]
        signs.append(previous)
    return np.asarray(signs)


def rebuilt_rank_paths(data, candles):
    x, y = data[:2]
    tail = candles[-N-1:]
    actual = y[-N:] > 0
    prior = y[:-N]
    cutoff = np.median(np.abs(prior))
    table = transition_table(prior, cutoff)
    previous_large = np.abs(y[-N-1:-1]) > cutoff
    rng = np.random.default_rng(4726)

    yield table, cutoff
    for draws in rng.random((REBUILT_DRAWS, N)):
        simulated = path_signs(prior[-1] > 0, previous_large, table, draws)
        path = candles[:-N-1] + reflected_candles(tail, actual != simulated)
        new_x = np.asarray([features(path, j-1, True) for j in range(len(path)-N, len(path))])
        returns = np.r_[prior, np.abs(y[-N:]) * np.where(simulated, 1, -1)]
        yield (np.vstack((x[:-N], new_x)), returns,
               np.r_[data[2][:-N], [c.open for c in path[-N:]]], path[-1].close)


def rebuilt_rank():
    data = dataset()
    paths = rebuilt_rank_paths(data, load_candles())
    table, _ = next(paths)

    def best(z, returns):
        calls = rank_votes(returns, list(rank_panels(z))) >= .5
        return int((calls == (returns[-N:] > 0)).sum(1).max())

    observed = best(*data[:2])
    results = [best(*path[:2]) for path in paths]
    count = np.count_nonzero(np.asarray(results) >= observed)
    print("Pre-development P(up) in low/down, low/up, high/down, high/up states: "
          + ", ".join(f"{p:.4f}" for p in table) + ".")
    print(f"Rebuilt maximum {observed}/{N}, null 95%={np.quantile(results, .95):.1f}; "
          f"{count}/{REBUILT_DRAWS} exceedances, conditional family p={(count+1)/(REBUILT_DRAWS+1):.4f}.")


def drift_states(returns, ratios=(.002, .05)):
    mean = np.zeros(len(ratios))
    uncertainty = np.ones(len(ratios))
    states = []
    for value in returns:
        states.append(mean.copy())
        uncertainty += ratios
        gain = uncertainty / (uncertainty+1)
        mean += gain*(value-mean)
        uncertainty *= 1-gain
    return np.asarray(states)


def kalman():
    data, _ = read_ledger()
    x, y = data[:2]
    states = drift_states(y[20:]/volatility_scaling(y))
    matched = x[20:]
    enhanced = np.column_stack((matched, states))
    score("Matched daily logistic", walk_forward(logistic, matched, y[20:]), data)
    score("Daily logistic with filtered drift", walk_forward(logistic, enhanced, y[20:]), data)


def hinge_features(training, query):
    cuts = np.quantile(training, [.25, .5, .75], axis=0)
    return np.column_stack([query] + [np.maximum(query-cut, 0) for cut in cuts])


def spline_votes(x, y, folds):
    plain, flexible = [], []
    for left, right in folds:
        z = normal_scores(x[:left], x[:right])
        h = hinge_features(z[:left], z)
        plain.extend(logistic(z[:left], y[:left], z[left:]))
        flexible.extend(logistic(h[:left], y[:left], h[left:]))
    return np.asarray((plain, flexible))


def splines():
    data, _ = read_ledger()
    x, y = data[:2]
    plain, flexible = spline_votes(x, y, splits(len(y)))
    score("Rank-only matched logistic", plain, data)
    score("Additive spline rank logistic", flexible, data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in (orthogonal_flow, rebuilt_rank, kalman, splines)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
