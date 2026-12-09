import argparse
import csv
import io
import zipfile
from datetime import date

import numpy as np
from threadpoolctl import threadpool_limits

from archives import download_small
from campaign import logistic, score, splits, walk_forward
from dev import BASE, DAY, START, candle_from_row, features, load_candles
from market import AUX
from next_models import asset_rows, assets

EARLY = date(2017, 9, 1)


def early_files():
    day = EARLY
    while day < START:
        stem = f"BTCUSDT-1d-{day:%Y-%m}"
        yield day, f"{BASE}/monthly/klines/BTCUSDT/1d/{stem}.zip", stem
        day = (day + 32 * DAY).replace(day=1)


def early_candles():
    result = {}
    for _, _, stem in early_files():
        with zipfile.ZipFile(AUX / f"{stem}.zip") as archive, archive.open(stem+".csv") as entry:
            for row in csv.reader(io.TextIOWrapper(entry, encoding="ascii")):
                day, candle = candle_from_row(row, EARLY)
                if day in result or not EARLY <= day < START:
                    raise ValueError("unexpected historical candle")
                result[day] = candle
    expected = [EARLY + i * DAY for i in range((START-EARLY).days)]
    if sorted(result) != expected:
        raise ValueError("gaps in earlier candle dates")
    return [result[day] for day in expected]


def historical_dataset(candles):
    i = 31
    close = np.asarray([c.close for c in candles])
    return (np.asarray([features(candles, t-1, True) for t in range(i, len(candles))]),
            np.log(close[i:] / close[i-1:-1]),
            np.asarray([c.open for c in candles[i:]]), close[-1])


def compare_history():
    extra = early_candles()
    recent = load_candles()
    print(f"Earlier same-venue history: {len(extra)} consecutive BTC/USDT daily candles.")
    for name, candles in (("January 2021 start", recent), ("September 2017 start", extra+recent)):
        data = historical_dataset(candles)
        score(name, walk_forward(logistic, *data[:2]), data)


def sign_information(previous_alt, previous_btc, earlier_btc, target):
    code = (8*(earlier_btc > 0) + 4*(previous_btc > 0) + 2*(previous_alt > 0) + (target > 0))
    joint = (np.bincount(code, minlength=16).reshape(4, 2, 2) + .5)
    joint /= joint.sum()
    conditional_ratio = joint * joint.sum((1, 2), keepdims=True) / (
        joint.sum(1, keepdims=True) * joint.sum(2, keepdims=True))
    return float(np.sum(joint * np.log2(conditional_ratio)))


def entropy_attempt():
    panel, labels = asset_rows(assets())
    base = historical_dataset(load_candles())
    y, alt = labels[0, 2:], labels[1:, 1:-1].T
    x = panel[0, 2:]
    data = (x, y, base[2][-len(y):], base[3])
    fitted = []
    candidates = []
    for left, right in splits(len(y)):
        info = [sign_information(column[:left], labels[0, 1:left+1],
                                 labels[0, :left], y[:left]) for column in alt.T]
        top = np.argsort(-np.asarray(info), kind="stable")[:2]
        screened = np.column_stack((x, alt[:, top]))
        candidates.append("/".join(f"{j}:{info[j]:.4f}" for j in top))
        fitted.append(logistic(screened[:left], y[:left], screened[left:right]))
    score("Matched BTC-only", walk_forward(logistic, x, y), data)
    score("All six lagged alt returns", walk_forward(logistic, np.column_stack((x, alt)), y), data, 2)
    score("Top-two conditional information", np.concatenate(fitted), data, 2)
    print(f"Top alt indices:bits by fold: {', '.join(candidates)}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = {"fetch": lambda: download_small(early_files(), "early.sha256"),
               "compare": compare_history, "entropy": entropy_attempt}
    parser.add_argument("command", choices=methods)
    with threadpool_limits(limits=1):
        methods[parser.parse_args().command]()
