import argparse
import csv
import time
from itertools import product

import numpy as np

from campaign import dataset, logistic, score, splits, tail, walk_forward
from dev import DATA
from market import intraday_features, load_bars
from micro_breadth import micro_inputs
from reframe import alignment_features, horizon_forecasts

PACKS = {
    "returns": slice(0, 4), "daily": slice(0, 10), "candle_flow": slice(4, 10),
    "hourly": slice(10, 19), "micro": slice(19, 22), "daily_hourly": slice(0, 19),
    "all_flow": slice(4, 22), "all": slice(0, 22),
}
LAG_SETS = ((0,), (0, 1), (0, 1, 3), (0, 1, 3, 7))
TRANSFORMS = ("standard", "winsor", "signed_sqrt", "rank")
ALPHAS = (0.002, 0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0)
INNER = 63


def engine_data():
    hourly = load_bars("BTCUSDT", "1h")
    micro = micro_inputs(load_bars("BTCUSDT", "5m"))
    return dataset(np.column_stack((intraday_features(hourly), micro)))


def transform(training, matrix, name):
    if name == "rank":
        ranked = np.empty_like(matrix)
        for col in range(matrix.shape[1]):
            ordered = np.sort(training[:, col])
            lo = np.searchsorted(ordered, matrix[:, col], side="left")
            hi = np.searchsorted(ordered, matrix[:, col], side="right")
            ranked[:, col] = (lo + hi) / len(ordered) - 1
        return ranked
    scale = training.std(0)
    norm = (matrix - training.mean(0)) / np.where(scale > 0, scale, 1)
    if name == "winsor":
        return norm.clip(-2.5, 2.5)
    if name == "signed_sqrt":
        return np.sign(norm) * np.sqrt(np.abs(norm))
    return norm


def lagged(matrix, lags):
    return np.column_stack([
        np.vstack((np.zeros((k, matrix.shape[1])), matrix[:len(matrix) - k])) for k in lags
    ])


def candidates(x, y, left, right):
    for name, lags, method in product(PACKS, LAG_SETS, TRANSFORMS):
        prepared = lagged(x[:right, PACKS[name]], lags)
        mapped = transform(prepared[7:left], prepared[7:], method)
        training = mapped[:left-7]
        mean = training.mean(0)
        training = training - mean
        testing = mapped[left-7:] - mean
        actual = y[7:left]
        target = np.column_stack((np.where(actual > 0, 1, -1), actual))
        offset = target.mean(0)
        rhs = training.T @ (target - offset) / len(training)
        gram = training.T @ training / len(training)
        penalties = np.asarray(ALPHAS)[:, None, None] * np.eye(gram.shape[0])
        weights = np.linalg.solve(gram[None] + penalties, np.broadcast_to(rhs, (len(ALPHAS), *rhs.shape)))
        predictions = testing @ weights + offset
        for alpha, output in zip(ALPHAS, predictions):
            for k, label in enumerate(("sign", "return")):
                yield (name, str(lags), method, alpha, label), output[:, k] >= 0


def call_matrix(x, y, left, right):
    definitions, predictions = zip(*candidates(x, y, left, right))
    return definitions, np.asarray(predictions, dtype=bool)


def nested(data):
    x, y = data[:2]
    outer_calls, chosen, selected = [], [], []
    for left, right in splits(len(y)):
        internal = np.asarray([
            (call_matrix(x, y, i, i + INNER)[1] == (y[i:i + INNER] > 0)).sum(1)
            for i in range(left - 3*INNER, left, INNER)
        ])
        index = max(range(internal.shape[1]), key=lambda j: (internal[:, j].min(), internal[:, j].sum()))
        names, predictions = call_matrix(x, y, left, right)
        outer_calls.append(predictions)
        selected.append(predictions[index])
        chosen.append(names[index])
    return names, np.concatenate(outer_calls, axis=1), np.concatenate(selected), chosen


def search():
    data = engine_data()
    start = time.perf_counter()
    names, calls, selected, chosen = nested(data)
    hits = (calls == (data[1][-calls.shape[1]:] > 0)).sum(1)
    best = hits.argmax()
    size = len(names) + 1
    with (DATA / "engine-variants.csv").open("w", encoding="ascii", newline="") as stream:
        output = csv.writer(stream, lineterminator="\n")
        output.writerow(("pack", "lags", "transform", "ridge", "target", "hits", "p_bonferroni"))
        for name, hit in zip(names, hits):
            output.writerow((*name, hit, f"{min(1, size * tail(int(hit), calls.shape[1])):.8f}"))
    print(f"Audited {len(names):,} configurations in {time.perf_counter() - start:.2f}s; "
          f"best retrospectively: {names[best]}.")
    print(f"Selected by prior folds: {chosen}.")
    score("Engine retrospective best", calls[best], data, size)
    score("Engine nested selector", selected, data, size)


def circular_blocks(n, block, iterations=5000, seed=776):
    rng = np.random.default_rng(seed)
    starts = rng.integers(n, size=(iterations, (n + block - 1) // block, 1))
    return ((starts + np.arange(block)) % n).reshape(iterations, -1)[:, :n]


def paired_audit():
    daily = dataset()
    baseline = walk_forward(logistic, *daily[:2]) >= 0.5
    horizon = horizon_forecasts(daily) >= 0.5
    aligned = dataset(alignment_features(load_bars("BTCUSDT", "1h"), 8))
    alternative = walk_forward(logistic, *aligned[:2]) >= 0.5
    selection = nested(engine_data())[2]
    truth = daily[1][-len(baseline):] > 0
    blocks = circular_blocks(len(truth), 14)
    family = 3
    for label, calls in (("Multi-horizon", horizon), ("16 UTC", alternative), ("Nested engine", selection)):
        delta = (calls == truth).astype(float) - (baseline == truth)
        observed = delta.mean()
        bootstrap = delta[blocks].mean(1)
        lo, hi = np.quantile(bootstrap, [0.025 / family, 1 - 0.025 / family])
        probability = (np.count_nonzero(bootstrap - observed >= observed) + 1) / (len(bootstrap) + 1)
        print(f"{label}: lift={observed:+.2%}, family 95% CI=[{lo:+.2%}, {hi:+.2%}], "
              f"adjusted p={min(1, family * probability):.5f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("method", choices=("search", "audit"))
    (search if parser.parse_args().method == "search" else paired_audit)()
