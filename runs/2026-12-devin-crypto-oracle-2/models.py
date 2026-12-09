import argparse
import csv
from functools import partial
from itertools import product

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, splits, tail, walk_forward
from dev import DATA

SEEDS = (11, 23, 47)
WIDTH = 48
POPULATION = 48
GENERATIONS = 10
QUANTILES = (0.05, 0.25, 0.5, 0.75, 0.95)
LAGS = (0, 1, 3, 7)
THRESHOLDS = (-1.0, -0.5, 0.0, 0.5, 1.0)


def reservoir(rows, steps, recurrent):
    state = np.zeros(recurrent.shape[0])
    values = []
    for row in rows:
        state = 0.2 * state + 0.8 * np.tanh(row @ steps + state @ recurrent)
        values.append(state)
    return np.asarray(values)


def sequence(x, future, days):
    scale = StandardScaler().fit(x)
    rows = np.clip(scale.transform(np.concatenate([x, days])), -5, 5)
    rng = np.random.default_rng(112)
    steps = rng.normal(scale=0.3, size=(x.shape[1], WIDTH))
    recurrent = rng.normal(size=(WIDTH, WIDTH))
    recurrent *= 0.85 / np.linalg.norm(recurrent, 2)
    matrix = np.column_stack((rows, reservoir(rows, steps, recurrent)))
    return logistic(matrix[:len(x)], future, matrix[len(x):])


def random_tree(rng, width, depth):
    if depth == 0 or rng.random() < 0.25:
        return (int(rng.integers(width)),)
    return (
        int(rng.integers(4)), random_tree(rng, width, depth - 1),
        random_tree(rng, width, depth - 1),
    )


def tree_value(tree, x):
    if len(tree) == 1:
        return x[:, tree[0]]
    op, left, right = tree
    a, b = tree_value(left, x), tree_value(right, x)
    if op == 0:
        return a + b
    if op == 1:
        return a - b
    if op == 2:
        return a * b
    return np.tanh(a) + np.tanh(b)


def tree_size(tree):
    return 1 if len(tree) == 1 else 1 + tree_size(tree[1]) + tree_size(tree[2])


def genetic(x, future, days, seed):
    rng = np.random.default_rng(seed)
    validation_start = max(60, len(x) - 260)
    scaler = StandardScaler().fit(x[:validation_start])
    val = np.clip(scaler.transform(x[validation_start:]), -4, 4)
    truth = future[validation_start:] > 0
    pool = [random_tree(rng, x.shape[1], 2) for _ in range(POPULATION)]
    ranked = []
    for generation in range(GENERATIONS):
        def fitness(tree):
            correct = (tree_value(tree, val) >= 0) == truth
            midpoint = len(correct) // 2
            return min(correct[:midpoint].mean(), correct[midpoint:].mean()) - 0.002 * tree_size(tree)

        ranked = sorted(pool, key=fitness, reverse=True)
        if generation == GENERATIONS - 1:
            break
        elite = ranked[:8]
        pool = elite.copy()
        while len(pool) < POPULATION:
            if rng.random() < 0.25:
                pool.append(random_tree(rng, x.shape[1], 2))
                continue
            parent = elite[int(rng.integers(len(elite)))]
            sibling = elite[int(rng.integers(len(elite)))]
            left = parent if len(parent) == 1 else parent[int(rng.integers(1, 3))]
            right = sibling if len(sibling) == 1 else sibling[int(rng.integers(1, 3))]
            pool.append((int(rng.integers(4)), left, right))
    result = tree_value(ranked[0], np.clip(scaler.transform(days), -4, 4))
    return np.where(result >= 0, 0.75, 0.25)


def swept_hypotheses(x):
    designs = list(product(range(x.shape[1]), LAGS, THRESHOLDS, (1, -1)))
    cache = {lag: np.vstack((np.zeros((lag, x.shape[1])), x[:len(x) - lag]))
             for lag in LAGS}
    return designs, cache


def sweep(data):
    x, y, *_ = data
    designs, lagged = swept_hypotheses(x)
    outputs = []
    selected = []
    for left, right in splits(len(y)):
        columns = []
        tune_on = slice(left - 260, left)
        train = slice(7, left - 260)
        for feature, lag, threshold, direction in designs:
            series = lagged[lag][:right, feature]
            scale = series[train].std() or 1.0
            columns.append(direction * ((series - series[train].mean()) / scale - threshold) >= 0)
        calls = np.asarray(columns)
        winners = (calls[:, tune_on] == (y[tune_on] > 0)).sum(1)
        selected.append(calls[int(winners.argmax()), left:right])
        outputs.append(calls[:, left:right])
    probability = np.concatenate(outputs, axis=1)
    hits = (probability == (y[-probability.shape[1]:] > 0)).sum(1)
    best = int(hits.argmax())
    with (DATA / "sweep-variants.csv").open("w", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("feature", "lag", "threshold", "direction", "hits", "p_bonferroni"))
        for design, hit in zip(designs, hits):
            adjusted = min(1, tail(int(hit), probability.shape[1]) * (len(designs) + 1))
            writer.writerow((*design, hit, f"{adjusted:.8f}"))
    print(f"Audited {len(designs)} hypotheses; highest dev hits design: {designs[best]}.")
    score("Sweep best (retrospective)", probability[best], data, len(designs) + 1)
    score("Sweep nested selection", np.concatenate(selected), data, len(designs) + 1)


def boosted(x, future, days):
    model = HistGradientBoostingClassifier(
        max_iter=100, max_leaf_nodes=7, min_samples_leaf=30, l2_regularization=1,
        early_stopping=False, random_state=2026,
    ).fit(x, future > 0)
    return model.predict_proba(days)[:, 1]


def ensemble(x, future, days):
    return np.mean(np.asarray([
        logistic(x, future, days),
        sequence(x, future, days),
        boosted(x, future, days),
        genetic(x, future, days, SEEDS[0]),
    ]), axis=0)


def probability_from_quantiles(values):
    quantiles = np.asarray((0.0, *QUANTILES, 1.0))
    padded = np.maximum.accumulate(values, axis=1)
    return np.asarray([
        1 - np.interp(0.0, np.r_[-np.inf, row, np.inf], quantiles)
        for row in padded
    ])


def distribution(x, future, days):
    predictions = []
    for q in QUANTILES:
        model = HistGradientBoostingRegressor(
            loss="quantile", quantile=q, max_iter=100, max_leaf_nodes=7,
            min_samples_leaf=30, l2_regularization=1, early_stopping=False,
            random_state=2026,
        ).fit(x, future)
        predictions.append(model.predict(days))
    return probability_from_quantiles(np.asarray(predictions).T)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("sequence", "gp", "sweep", "ensemble", "distribution"))
    command = parser.parse_args().command
    data = dataset()
    with threadpool_limits(limits=1):
        if command == "sweep":
            sweep(data)
        elif command == "gp":
            for seed in SEEDS:
                score(
                    f"GP seed {seed}", walk_forward(partial(genetic, seed=seed), *data[:2]),
                    data, len(SEEDS),
                )
        else:
            method = {"sequence": sequence, "ensemble": ensemble, "distribution": distribution}[command]
            score(command, walk_forward(method, *data[:2]), data)


if __name__ == "__main__":
    main()
