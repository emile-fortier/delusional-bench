import argparse
from itertools import combinations

import numpy as np
from scipy.special import ndtri
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, splits, walk_forward
from ensemble_audit import N, read_ledger
from market import intraday_features, load_bars

MARKOV_DRAWS = 399


def normal_scores(training, query):
    result = np.empty_like(query, dtype=float)
    for j, column in enumerate(training.T):
        ordered = np.sort(column)
        below = np.searchsorted(ordered, query[:, j], side="left")
        through = np.searchsorted(ordered, query[:, j], side="right")
        result[:, j] = ndtri((.5 + (below+through)/2) / (len(column)+1))
    return result


def interaction_features(x):
    return np.column_stack([x] + [x[:, i]*x[:, j] for i, j in combinations(range(x.shape[1]), 2)])


def rank_panels(x):
    for left, right in splits(len(x)):
        ranked = normal_scores(x[:left], x[:right])
        yield left, ranked[:left], ranked[left:], interaction_features(ranked)


def rank_votes(y, panels):
    plain, interactions = [], []
    for left, train, test, combined in panels:
        plain.extend(logistic(train, y[:left], test))
        interactions.extend(logistic(combined[:left], y[:left], combined[left:]))
    return np.asarray((plain, interactions))


def copula():
    data, _ = read_ledger()
    for label, probabilities in zip(("Rank-only logit", "Rank-interaction logit"),
                                    rank_votes(data[1], list(rank_panels(data[0]))), strict=True):
        score(label, probabilities, data)


def path_areas(changes):
    scale = np.linalg.norm(changes, axis=1, keepdims=True)
    unit = changes / np.where(scale == 0, 1, scale)
    earlier = np.cumsum(unit, axis=1) - unit
    return np.column_stack([(earlier[:, :, i]*unit[:, :, j] - earlier[:, :, j]*unit[:, :, i]).sum(1)
                            for i, j in combinations(range(changes.shape[2]), 2)])


def areas():
    hourly = load_bars("BTCUSDT", "1h")
    opened, closed, volume, buy = hourly.reshape(-1, 24, 4).transpose(2, 0, 1)
    log_volume = np.log1p(volume)
    increments = np.stack((np.log(closed/opened), 2*buy-volume,
                           np.diff(log_volume, axis=1, prepend=log_volume[:, :1])), axis=2)
    basic = intraday_features(hourly)
    for label, extra in (("Matched daily+hourly", basic),
                         ("Ordered path area augmentation", np.column_stack((basic, path_areas(increments))))):
        data = dataset(extra)
        score(label, walk_forward(logistic, *data[:2]), data)


def markov_probabilities(signs):
    previous, current = signs[:-1], signs[1:]
    return np.asarray([(1+current[previous == state].sum())/(2+np.count_nonzero(previous == state))
                       for state in (False, True)])


def simulate_signs(initial, probability, draws):
    prior = bool(initial)
    simulated = []
    for value in draws:
        prior = value < probability[int(prior)]
        simulated.append(prior)
    return np.asarray(simulated)


def markov():
    data, _ = read_ledger()
    x, y = data[:2]
    panels = list(rank_panels(x))
    true = y > 0
    prior = true[:-N]
    probability = markov_probabilities(prior)
    rng = np.random.default_rng(626)

    def best(signs):
        return int(((rank_votes(signs, panels) >= .5) == signs[-N:]).sum(1).max())

    observed = best(true)
    count = 0
    for draws in rng.random((MARKOV_DRAWS, N)):
        simulated = simulate_signs(prior[-1], probability, draws)
        count += best(np.r_[prior, simulated]) >= observed
    print(f"Pre-development P(up|down)={probability[0]:.4f}, P(up|up)={probability[1]:.4f}.")
    print(f"Maximum {observed}/{N} across two policies; Markov exceedances {count}/{MARKOV_DRAWS}, "
          f"conditional family p={(count+1)/(MARKOV_DRAWS+1):.4f}.")


def covariate_weights(x, recent=120):
    old = len(x)-recent
    tags = np.arange(len(x)) >= old
    p = logistic(x, tags, x[:old]).clip(.01, .99)
    weights = np.r_[np.clip(p/(1-p)*old/recent, .2, 5), np.ones(recent)]
    return weights / weights.mean()


def shift():
    data, _ = read_ledger()
    x, y = data[:2]
    calls = []
    effective = []
    for left, right in splits(len(y)):
        weights = covariate_weights(x[:left])
        effective.append(f"{weights.sum()**2/(weights@weights):.0f}/{left}")
        scaler = StandardScaler().fit(x[:left], sample_weight=weights)
        model = LogisticRegression(C=.1, max_iter=1000, random_state=42)
        model.fit(scaler.transform(x[:left]), y[:left] > 0, sample_weight=weights)
        calls.extend(model.predict_proba(scaler.transform(x[left:right]))[:, 1])
    score("Unweighted matched logit", walk_forward(logistic, x, y), data)
    score("Density-ratio weighted logit", np.asarray(calls), data)
    print(f"Effective training counts: {', '.join(effective)}.")


def rank_stress():
    data, _ = read_ledger()
    x, y = data[:2]
    for sizes in ((182, 183), (73,)*5):
        boundaries = len(y) - N + np.cumsum((0, *sizes))
        baseline, ranked = [], []
        for left, right in zip(boundaries[:-1], boundaries[1:], strict=True):
            baseline.extend(logistic(x[:left], y[:left], x[left:right]))
            z = normal_scores(x[:left], x[:right])
            ranked.extend(logistic(z[:left], y[:left], z[left:]))
        label = "/".join(map(str, sizes))
        score(f"Standardized daily {label}", np.asarray(baseline), data, 2)
        score(f"Rank-only daily {label}", np.asarray(ranked), data, 2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in (copula, areas, markov, shift, rank_stress)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
