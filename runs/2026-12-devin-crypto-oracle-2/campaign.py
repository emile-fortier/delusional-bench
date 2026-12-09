import argparse
import math

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from dev import DAY, END, START, features, load_candles
from market import DAYS, START_AUX, fetch_zip, intraday_features, load_bars

FOLDS = (122, 122, 121)
FEE = 0.0025


def logistic(x, future, drops):
    model = make_pipeline(
        StandardScaler(), LogisticRegression(C=0.1, max_iter=1000, random_state=42),
    ).fit(x, future > 0)
    return model.predict_proba(drops)[:, 1]


def forecast_features(candles, target, extra=None):
    daily = np.asarray([features(candles, i - 1, True) for i in target])
    if extra is not None:
        daily = np.column_stack((daily, extra[target - 1 - (START_AUX - START).days]))
    return daily


def dataset(extra=None):
    candles = load_candles()
    start = (START_AUX - START).days + 30
    target = np.arange(start, len(candles))
    if extra is not None and (len(extra) != DAYS or not np.isfinite(extra).all()):
        raise ValueError("invalid auxiliary features")
    daily = forecast_features(candles, target, extra)
    opens = np.asarray([c.open for c in candles])[target]
    closes = np.asarray([c.close for c in candles])
    future = np.log(closes[target] / closes[target - 1])
    return daily, future, opens, closes[-1]


def splits(length):
    start = length - sum(FOLDS)
    for count in FOLDS:
        yield start, start + count
        start += count


def walk_forward(fit, x, y):
    return np.concatenate([fit(x[:left], y[:left], x[left:right])
                           for left, right in splits(len(y))])


def tail(hits, n):
    return sum(math.comb(n, k) for k in range(hits, n + 1)) / 2**n


def strategy(predicted, opens, close):
    position = np.asarray(predicted, dtype=bool)
    trades = np.count_nonzero(np.diff(np.r_[False, position, False]))
    marks = np.r_[opens[1:], close]
    return np.prod(np.where(position, marks / opens, 1.0)) * (1 - FEE)**trades - 1


def score(name, probability, data, comparisons=1):
    _, target, opens, close = data
    count = sum(FOLDS)
    hits = (probability >= 0.5) == (target[-count:] > 0)
    total = int(hits.sum())
    p = tail(total, count)
    adjusted = min(1, p * comparisons)
    net = strategy(probability >= 0.5, opens[-count:], close)
    hold = close / opens[-count] - 1
    print(f"{name}: {total}/{count} ({total/count:.2%}), p={p:.8f}, "
          f"family p={adjusted:.8f}, net={net:.2%}, hold={hold:.2%}")
    return total, p, net, hold


def run_orderflow():
    baseline = dataset()
    inputs = dataset(intraday_features(load_bars("BTCUSDT", "1h")))
    score("Daily baseline", walk_forward(logistic, *baseline[:2]), baseline)
    score("Intraday+daily", walk_forward(logistic, *inputs[:2]), inputs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("fetch-hourly", "orderflow"))
    args = parser.parse_args()
    if args.command == "fetch-hourly":
        fetch_zip("BTCUSDT", "1h")
    elif args.command == "orderflow":
        run_orderflow()


if __name__ == "__main__":
    main()
