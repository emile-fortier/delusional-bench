import argparse

import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import brier_score_loss, log_loss
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, score, splits
from path_representations import fit_hourly_states, markov_distribution, target_paths
from reframes_more import volatility_scaling


def classifier(x, y, query):
    classes = np.unique(y)
    if len(classes) == 1:
        return classes, np.ones((len(query), 1))
    model = LogisticRegression(C=.1, max_iter=1000, random_state=42).fit(x, y)
    return model.classes_, model.predict_proba(query)


def probability(x, y, query):
    classes, p = classifier(x, y, query)
    return p[:, classes == 1].sum(1)


def touch_bins(paths, barriers):
    meets = abs(paths) >= barriers[:, None]
    first = meets.argmax(1)
    upper = paths[np.arange(len(paths)), first] > 0
    return np.where(meets.any(1), 1+2*(first//8)+upper, 0)


def survival():
    data = dataset()
    x, y = data[:2]
    cells = touch_bins(target_paths(len(y))[20:, 1:], volatility_scaling(y))
    x, y = x[20:], y[20:]
    base, integrated = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        train, query = z[:left], z[left:]
        sign = y[:left]>0
        binary = probability(train, sign, query)
        base.extend(binary)
        classes, weights = classifier(train, cells[:left], query)
        parts = []
        for c in classes:
            mask = cells[:left] == c
            n = mask.sum()
            p = probability(train[mask], sign[mask], query)
            parts.append((n*p+40*binary)/(n+40))
        integrated.extend((weights*np.column_stack(parts)).sum(1))
    score("Matched daily logistic", np.asarray(base), data)
    score("First-passage duration mixture", np.asarray(integrated), data)


def weighted_projection(fitted, query, weights, rank):
    _, _, right = np.linalg.svd(fitted @ weights, full_matrices=False)
    axes = right[:rank]
    return (query @ weights @ axes.T @ axes) @ np.linalg.inv(weights)


def reduced_rank():
    data = dataset()
    x, y = data[:2]
    moves = np.diff(target_paths(len(y))[:, ::4], axis=1)
    np.testing.assert_allclose(moves.sum(1), y, atol=1e-12)
    direct, pca, supervised = [], [], []
    weights = np.eye(6)+np.ones((6, 6))/6
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        train, query = z[:left], z[left:]
        center = moves[:left].mean(0)
        axes_target = moves[:left]-center
        model = Ridge(alpha=30).fit(train, axes_target)
        sample, predicted = model.predict(train), model.predict(query)
        for output, forecast in (
            (direct, predicted), (pca, weighted_projection(axes_target, predicted, np.eye(6), 3)),
            (supervised, weighted_projection(sample, predicted, weights, 3)),
        ):
            output.extend((forecast+center).sum(1) >= 0.)
    for name, values in (("Direct endpoint ridge", direct), ("Unconditional trajectory PCA", pca),
                         ("Endpoint-weighted reduced rank", supervised)):
        score(name, np.asarray(values), data)


def convolve_emissions(initial, transitions, ticks):
    p = np.eye(4)[initial, :, None]
    start = 0
    for matrix, jumps in zip(transitions, ticks, strict=True):
        nxt = matrix.T @ p
        lower, upper = jumps.min(), jumps.max()
        p = np.zeros((4, nxt.shape[1]+upper-lower))
        start += lower
        for state, state_jumps in enumerate(jumps-lower):
            for shift in state_jumps:
                p[state, shift:shift+nxt.shape[1]] += nxt[state]/len(state_jumps)
    return p.sum(0), start


def terminal_up(tape, offset):
    return tape[np.arange(len(tape))+offset>0].sum()


def emissions():
    data = dataset()
    y = data[1]
    moves = np.diff(target_paths(len(y)), axis=1)
    reference, distributional = [], []
    for left, right in splits(len(y)):
        states, matrices, medians = fit_hourly_states(moves[:right], left)
        samples = moves[:left]
        fit_states = states[:left]
        ticks = np.empty((24, 4, 3), dtype=int)
        for hour in range(24):
            for k in range(4):
                local = samples[:, hour][fit_states[:, hour] == k]
                sample = local if len(local) else samples[fit_states == k]
                q = np.quantile(sample, [1/6, .5, 5/6]) if len(sample) else np.zeros(3)
                ticks[hour, k] = np.rint(q/.0002).astype(int)
        prior = states[left-1:right-1, -1]
        for output, convolve, jumps in ((reference, markov_distribution, medians),
                                        (distributional, convolve_emissions, ticks)):
            estimates = np.array([terminal_up(*convolve(k, matrices, jumps)) for k in range(4)])
            output.extend(estimates[prior])
    score("Median-emission Markov", np.asarray(reference), data)
    score("Quantile-emission Markov", np.asarray(distributional), data)


def reconcile(p, classes, margins):
    result = p.copy()
    for _ in range(40):
        for bit, target in zip((2, 1), margins, strict=True):
            side = (classes & bit) != 0
            if side.any() and not side.all():
                mass = result[:, side].sum(1)
                result[:, side] *= (target/mass)[:, None]
                result[:, ~side] *= ((1-target)/result[:, ~side].sum(1))[:, None]
    return result


def coherence():
    data = dataset()
    x, y = data[:2]
    paths = target_paths(len(y))
    noon = paths[:, 12]>0
    late = paths[:, -1]>paths[:, 12]
    labels = 4*(y>0)+2*noon+late
    before, after = [], []
    gap_before, gap_after = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        train, query = z[:left], z[left:]
        classes, raw = classifier(train, labels[:left], query)
        margins = [probability(train, label[:left], query) for label in (noon, late)]
        corrected = reconcile(raw, classes, margins)
        for p, output, gaps in ((raw, before, gap_before), (corrected, after, gap_after)):
            output.extend(p[:, (classes & 4) != 0].sum(1))
            gaps.extend(abs(p[:, (classes & bit) != 0].sum(1)-m)
                        for bit, m in zip((2, 1), margins, strict=True))
    labels = y[-len(before):]>0
    for name, output, gaps in (("Uncorrected joint-class sign", before, gap_before),
                               ("Coherent joint-class sign", after, gap_after)):
        score(name, np.asarray(output), data)
        print(f"{name}: Brier={brier_score_loss(labels, output):.6f}; "
              f"mean margin error={np.concatenate(gaps).mean():.6f}.")


def continuation_distribution(hazards):
    survival = np.cumprod(np.column_stack((np.ones(len(hazards)), 1-hazards)), axis=1)
    return np.column_stack((survival[:, :-1]*hazards, survival[:, -1]))


def continuation():
    data = dataset()
    x, y = data[:2]
    relative = y[20:]/volatility_scaling(y)
    x = x[20:]
    nominal, sequential, observed = [], [], []
    for left, right in splits(len(x)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        q = np.quantile(relative[:left], [.15, .85])
        cuts = (min(-1e-9, q[0]), 0., max(1e-9, q[1]/2), max(2e-9, q[1]))
        outcomes = np.searchsorted(cuts, relative[:right], side="left")
        observed.extend(outcomes[left:])
        classes, raw = classifier(z[:left], outcomes[:left], z[left:])
        aligned = np.zeros((right-left, 5))
        aligned[:, classes] = raw
        nominal.extend(aligned)
        hazards = []
        for stage in range(4):
            alive = outcomes[:left]>=stage
            hazards.append(probability(z[:left][alive], outcomes[:left][alive] == stage, z[left:]))
        sequential.extend(continuation_distribution(np.column_stack(hazards)))
    for name, output in (("Nominal return-bin multinomial", nominal), ("Continuation-ratio return bins", sequential)):
        p = np.asarray(output)
        score(name, p[:, 2:].sum(1), data)
        print(f"{name}: multiclass log loss={log_loss(observed, p, labels=np.arange(5)):.6f}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = {fn.__name__: fn for fn in (survival, reduced_rank, emissions, coherence, continuation)}
    parser.add_argument("command", choices=methods)
    with threadpool_limits(limits=1):
        methods[parser.parse_args().command]()
