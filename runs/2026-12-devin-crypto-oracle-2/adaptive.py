import argparse
import numpy as np
from scipy.special import softmax
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, splits, walk_forward
from dev import load_candles
from engine import engine_data
from market import DAYS
from models import boosted


def adaptive_mix(experts, outcomes, half_life=30):
    memory = np.exp2(-1 / half_life)
    losses = np.zeros(experts.shape[1])
    output = []
    for forecast, truth in zip(experts, outcomes, strict=True):
        output.append(softmax(-0.5 * losses) @ forecast)
        correct_class = forecast if truth else 1 - forecast
        losses = memory * losses - np.log(correct_class.clip(0.03, 0.97))
    return np.asarray(output)


def experts():
    data = engine_data()
    x, y = data[:2]
    daily = x[:, :10]
    predictions = np.column_stack((
        walk_forward(logistic, daily, y),
        walk_forward(logistic, x, y),
        walk_forward(boosted, x, y),
    ))
    score("Equal-weight experts", predictions.mean(1), data)
    score("Discounted-loss experts", adaptive_mix(predictions, y[-len(predictions):] > 0), data)


def fractional_history(prices, order, width=64):
    weights = np.ones(width)
    for k in range(1, width):
        weights[k] = weights[k-1] * (k-1-order) / k
    return np.convolve(prices, weights, mode="full")[:len(prices)]


def fractional():
    logclose = np.log([c.close for c in load_candles()])
    for order in (0.35, 0.65):
        filtered = fractional_history(logclose, order)
        reference = np.lib.stride_tricks.sliding_window_view(filtered, 31)[:, :-1]
        scale = reference.std(1).clip(1e-8)
        normalized = np.clip((filtered[30:] - reference.mean(1)) / scale, -5, 5)
        inputs = np.column_stack((normalized, filtered[30:] - filtered[23:-7]))[-DAYS:]
        data = dataset(inputs)
        score(f"Fractional log close d={order}", walk_forward(logistic, *data[:2]), data, 2)


def robust_policy(x, y, group_size=84):
    candidates = []
    for left, right in splits(len(y)):
        groups = [slice(i, i+group_size) for i in range(left-group_size, -1, -group_size)]
        predictions = np.asarray([
            logistic(x[group], y[group], x[left:right])
            for group in groups if np.unique(y[group] > 0).size == 2
        ])
        candidates.append(np.median(predictions, axis=0) if len(predictions) else
                          logistic(x[:left], y[:left], x[left:right]))
    return np.concatenate(candidates)


def robust():
    data = dataset()
    score("Median of disjoint 84-day training experts", robust_policy(*data[:2]), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("method", choices=("experts", "fractional", "robust"))
    with threadpool_limits(limits=1):
        {"experts": experts, "fractional": fractional, "robust": robust}[parser.parse_args().method]()
