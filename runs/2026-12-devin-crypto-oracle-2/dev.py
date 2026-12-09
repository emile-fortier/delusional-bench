import argparse
import csv
import hashlib
import io
import math
import statistics
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "development"
BASE = "https://data.binance.vision/data/spot"
PAIR = "BTCUSDT"
DAY = timedelta(days=1)
EPOCH = date(1970, 1, 1)
START = date(2021, 1, 1)
END = date(2025, 12, 8)
WINDOWS = (1, 3, 7, 30)
FOLD_DAYS = 180
FOLDS = 3


@dataclass(frozen=True)
class Candle:
    open: float
    high: float
    low: float
    close: float
    quote_volume: float
    taker_buy_quote: float

    @property
    def imbalance(self):
        return 2 * self.taker_buy_quote / self.quote_volume - 1


def archives():
    month = START
    partial_month = END.replace(day=1)
    while month < partial_month:
        yield "monthly", month.strftime("%Y-%m")
        month = (month + 32 * DAY).replace(day=1)
    while month < END:
        yield "daily", month.isoformat()
        month += DAY


def filename(period):
    return f"{PAIR}-1d-{period}.zip"


def fetch():
    DATA.mkdir(parents=True, exist_ok=True)
    hashes = []
    for frequency, period in archives():
        name = filename(period)
        url = f"{BASE}/{frequency}/klines/{PAIR}/1d/{name}"
        with urllib.request.urlopen(url, timeout=20) as response:
            content = response.read(1_000_001)
        if len(content) > 1_000_000:
            raise ValueError(f"oversized archive: {name}")
        (DATA / name).write_bytes(content)
        hashes.append(f"{hashlib.sha256(content).hexdigest()}  data/development/{name}")
        time.sleep(1)
    (DATA / "SHA256SUMS").write_text("\n".join(hashes) + "\n", encoding="ascii")
    print(f"Fetched and hashed {len(hashes)} development archives.")


def candle_from_row(row, start=START):
    timestamp, end_timestamp = int(row[0]), int(row[6])
    day_units = 86_400_000_000 if timestamp >= 10**14 else 86_400_000
    offset, within_day = divmod(timestamp, day_units)
    if within_day or end_timestamp != (offset + 1) * day_units - 1:
        raise ValueError("archive contains a non-UTC-daily candle")
    day = EPOCH + offset * DAY
    if not start <= day < END:
        raise ValueError(f"candle outside the development window: {day}")
    candle = Candle(*(float(row[i]) for i in (1, 2, 3, 4, 7, 10)))
    if not (
        0 < candle.low <= min(candle.open, candle.close)
        <= max(candle.open, candle.close) <= candle.high < math.inf
        and 0 < candle.quote_volume < math.inf
        and 0 <= candle.taker_buy_quote <= candle.quote_volume
    ):
        raise ValueError(f"invalid candle on {day}")
    return day, candle


def load_candles():
    by_date = {}
    for _, period in archives():
        name = filename(period)
        with zipfile.ZipFile(DATA / name) as archive:
            with archive.open(name.replace(".zip", ".csv")) as entry:
                for row in csv.reader(io.TextIOWrapper(entry, encoding="ascii")):
                    day, candle = candle_from_row(row)
                    if day in by_date:
                        raise ValueError(f"duplicate candle for {day}")
                    by_date[day] = candle
    expected = [START + i * DAY for i in range((END - START).days)]
    if sorted(by_date) != expected:
        raise ValueError("missing days in the development window")
    return [by_date[day] for day in expected]


def features(candles, i, expanded):
    latest = candles[i]
    returns = tuple(math.log(latest.close / candles[i - k].close) for k in WINDOWS)
    if not expanded:
        return returns
    price_range = latest.high - latest.low
    earlier_volume = statistics.fmean(c.quote_volume for c in candles[i - 30:i])
    return returns + (
        math.log(latest.high / latest.low),
        (latest.close - latest.low) / price_range - 0.5 if price_range else 0.0,
        math.log(latest.close / latest.open),
        math.log(latest.quote_volume / earlier_volume),
        latest.imbalance,
        statistics.fmean(c.imbalance for c in candles[i - 6:i + 1]),
    )


def logistic(rows, targets):
    columns = list(zip(*rows))
    means = tuple(statistics.fmean(col) for col in columns)
    scales = tuple(statistics.pstdev(col) or 1.0 for col in columns)

    def normalize(row):
        return (1.0, *((x - m) / s for x, m, s in zip(row, means, scales)))

    standardized = [normalize(row) for row in rows]
    weights = [0.0] * len(standardized[0])
    for _ in range(1000):
        grad = [0.0] * len(weights)
        for row, target in zip(standardized, targets):
            score = sum(x * weight for x, weight in zip(row, weights))
            probability = (1 + math.tanh(score / 2)) / 2
            for j, x in enumerate(row):
                grad[j] += x * (probability - target)
        for j, derivative in enumerate(grad):
            weights[j] -= 0.1 * (derivative / len(rows) + (0.1 * weights[j] if j else 0.0))

    def predict(row):
        return sum(x * weight for x, weight in zip(normalize(row), weights)) >= 0

    return predict


def validation_windows(length):
    first = length - FOLDS * FOLD_DAYS
    if first <= max(WINDOWS) + 1:
        raise ValueError("insufficient history for walk-forward validation")
    for left in range(first, length, FOLD_DAYS):
        yield left, left + FOLD_DAYS


def evaluate(candles):
    first_target = max(WINDOWS) + 1
    actual = [False] + [b.close > a.close for a, b in zip(candles, candles[1:])]
    totals = [0, 0, 0]
    wins = 0
    for start, end in validation_windows(len(candles)):
        training = actual[first_target:start]
        truth = actual[start:end]
        majority = sum(training) * 2 >= len(training)
        hits = [sum(y == majority for y in truth)]
        for expanded in (False, True):
            rows = [features(candles, i - 1, expanded) for i in range(first_target, start)]
            predict = logistic(rows, training)
            calls = (predict(features(candles, i - 1, expanded)) for i in range(start, end))
            hits.append(sum(y == prediction for y, prediction in zip(truth, calls)))
        totals = [a + b for a, b in zip(totals, hits)]
        wins += hits[2] > hits[1]
        print(
            f"{START + (start + 1) * DAY} to {START + end * DAY}: "
            f"training={len(training)}, up={sum(truth)}, majority={hits[0]}, "
            f"returns={hits[1]}, expanded={hits[2]} / {len(truth)}"
        )
    count = FOLD_DAYS * FOLDS
    lift = (totals[2] - totals[1]) / count
    print(f"Pooled hits (majority, returns, expanded): {tuple(totals)} / {count}")
    print(f"Expanded model gain: {lift:+.2%}; fold wins: {wins}/{FOLDS}")
    print(f"Development progress gate: {'PASS' if lift >= 0.02 and wins >= 2 else 'FAIL'}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("fetch", "evaluate"))
    args = parser.parse_args()
    if args.command == "fetch":
        fetch()
    else:
        evaluate(load_candles())


if __name__ == "__main__":
    main()
