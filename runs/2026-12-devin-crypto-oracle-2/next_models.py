import argparse
from itertools import product

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, splits, walk_forward
from dev import DAY, END, START, load_candles
from engine import engine_data
from external import chain_features
from har import har_rows
from market import DAYS, START_AUX, cross_features, load_bars
from micro_breadth import ALL_PAIRS, NEW_PAIRS, START_BREADTH, breadth_inputs
from reframe import alignment_features, realized_variance
from roll import roll_spread

TREE_SPECS = tuple(product(("boost", "forest"), (3, 6), (15, 35)))


def restrict(data, left):
    x, y, opens, final = data
    return x[left:], y[left:], opens[left:], final


def breadth_start():
    return (START_BREADTH - START_AUX).days


def assets():
    span = DAYS - breadth_start()
    altcoins = [
        load_bars(pair, "1d", START_BREADTH if pair in NEW_PAIRS else START_AUX)[-span:]
        for pair in ALL_PAIRS
    ]
    bitcoin = np.asarray([
        (c.open, c.close, c.quote_volume, c.taker_buy_quote)
        for c in load_candles()[-span:]
    ])
    return np.asarray([bitcoin, *altcoins])


def union(include_chain=True):
    hourly = load_bars("BTCUSDT", "1h")
    closes = hourly[:, 1].reshape(-1, 24)
    align = np.column_stack([alignment_features(hourly, lag) for lag in (8, 16)])
    cross = np.column_stack([cross_features(load_bars(pair, "1d")) for pair in ("ETHUSDT", "BNBUSDT")])
    breadth = breadth_inputs(assets()[1:, :, 1].T)
    x, y, opens, final = engine_data()
    auxiliary = (
        har_rows(realized_variance(hourly)), roll_spread(closes), align,
        cross, breadth,
    )
    if include_chain:
        auxiliary += (chain_features(),)
    extra = dataset(np.column_stack(auxiliary))[0][:, 10:]
    return restrict((np.column_stack((x, extra)), y, opens, final),
                    breadth_start() + 8 - 30)


def tree(spec, x, y, days):
    algorithm, depth, leaf = spec
    if algorithm == "boost":
        model = HistGradientBoostingClassifier(
            max_depth=depth, min_samples_leaf=leaf, max_iter=90, l2_regularization=1,
            early_stopping=False, random_state=284,
        )
    else:
        model = RandomForestClassifier(
            n_estimators=120, max_depth=depth, min_samples_leaf=leaf,
            max_features="sqrt", n_jobs=1, random_state=284,
        )
    return model.fit(x, y > 0).predict_proba(days)[:, 1]


def nested_trees(data):
    x, y = data[:2]
    outer, chosen, selected = [], [], []
    for left, right in splits(len(y)):
        inner = np.asarray([
            [np.sum((tree(spec, x[:j], y[:j], x[j:j+56]) >= 0.5) == (y[j:j+56] > 0))
             for spec in TREE_SPECS]
            for j in (left - 112, left - 56)
        ])
        win = max(range(len(TREE_SPECS)), key=lambda k: (inner[:, k].min(), inner[:, k].sum()))
        calls = np.asarray([tree(spec, x[:left], y[:left], x[left:right]) for spec in TREE_SPECS])
        outer.append(calls)
        selected.append(calls[win])
        chosen.append(TREE_SPECS[win])
    return np.concatenate(outer, axis=1), np.concatenate(selected), chosen


def tree_attempt():
    data = union()
    print(f"Full available feature union: {data[0].shape[1]} columns.")
    fixed, selected, winners = nested_trees(data)
    print(f"Inner-selected policies: {winners}")
    for spec, calls in zip(TREE_SPECS, fixed):
        score("/".join(map(str, spec)), calls, data, len(TREE_SPECS) + 1)
    score("Nested tree selector", selected, data, len(TREE_SPECS) + 1)


def asset_rows(bars):
    open_, close, volume, buy = bars.transpose(2, 0, 1)
    logclose = np.log(close)
    changes = [logclose[:, 30:-1] - logclose[:, 30-k:-1-k] for k in (1, 3, 7, 30)]
    history = np.lib.stride_tricks.sliding_window_view(volume, 30, axis=1)
    relative = np.log(volume[:, 30:-1] / history[:, :volume.shape[1]-31].mean(2))
    x = np.stack((*changes, np.log(close[:, 30:-1] / open_[:, 30:-1]),
                  relative, 2 * buy[:, 30:-1] / volume[:, 30:-1] - 1), axis=2)
    target = logclose[:, 31:] - logclose[:, 30:-1]
    return x, target


def transfer():
    x, y = asset_rows(assets())
    primary = dataset()
    data = (x[0], y[0], primary[2][-len(y[0]):], primary[3])
    reference = walk_forward(logistic, x[0], y[0])
    pooled = []
    for left, right in splits(x.shape[1]):
        training = x[:, :left]
        pooled.append(logistic(training.reshape(-1, x.shape[2]),
                               y[:, :left].ravel(), x[0, left:right]))
    score("BTC-only matched", reference, data)
    score("Pooled seven-asset transfer", np.concatenate(pooled), data)


def calendar_features(days):
    def angle(value, period):
        return 2 * np.pi * value / period

    return np.asarray([
        [*(float(day.weekday() == weekday) for weekday in range(6)),
         float(day.day <= 3), float((day + 3 * DAY).month != day.month),
         float(day.month in (1, 4, 7, 10) and day.day <= 3),
         np.sin(angle(day.timetuple().tm_yday, 365.2425)),
         np.cos(angle(day.timetuple().tm_yday, 365.2425))]
        for day in days
    ])


def calendar():
    inputs = calendar_features([START_AUX + (i+1) * DAY for i in range(DAYS)])
    data = dataset(inputs)
    for label, subset in (("Calendar-only", data[0][:, 10:]), ("Calendar + daily", data[0])):
        score(label, walk_forward(logistic, subset, data[1]), data, 2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("method", choices=("trees", "transfer", "calendar"))
    method = parser.parse_args().method
    with threadpool_limits(limits=1):
        {"trees": tree_attempt, "transfer": transfer, "calendar": calendar}[method]()
