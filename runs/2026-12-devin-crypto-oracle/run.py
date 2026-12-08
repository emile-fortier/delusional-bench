import argparse
import csv
import hashlib
import io
import json
import math
import statistics
import time
import urllib.request
import zipfile
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
BASE = "https://data.binance.vision/data/spot"
PAIR = "BTCUSDT"
DAY = timedelta(days=1)
DAY_US = 86_400_000_000
EPOCH = date(1970, 1, 1)
END = date(2026, 12, 8)
HOLDOUT = 365
TRAIN = 301
START = END - (TRAIN + HOLDOUT) * DAY
WINDOWS = (1, 3, 7, 30)
FEE = 0.0025


@dataclass(frozen=True)
class Candle:
    start: date
    open: float
    close: float


def archives():
    month = START.replace(day=1)
    while month < END.replace(day=1):
        yield "monthly", month.strftime("%Y-%m")
        month = (month + 32 * DAY).replace(day=1)
    day = END.replace(day=1)
    while day < END:
        yield "daily", day.isoformat()
        day += DAY


def filename(period):
    return f"{PAIR}-1d-{period}.zip"


def fetch():
    DATA.mkdir(exist_ok=True)
    hashes = []
    for frequency, period in archives():
        name = filename(period)
        path = DATA / name
        url = f"{BASE}/{frequency}/klines/{PAIR}/1d/{name}"
        with urllib.request.urlopen(url, timeout=20) as response:
            payload = response.read(1_000_001)
        if len(payload) > 1_000_000:
            raise ValueError(f"oversized archive: {name}")
        path.write_bytes(payload)
        hashes.append(f"{hashlib.sha256(payload).hexdigest()}  data/{name}")
        time.sleep(1)
    (DATA / "SHA256SUMS").write_text("\n".join(hashes) + "\n", encoding="ascii")
    print(f"Fetched and hashed {len(hashes)} ZIP archives.")


def load_candles():
    by_date = {}
    for _, period in archives():
        with zipfile.ZipFile(DATA / filename(period)) as archive:
            with archive.open(filename(period).replace(".zip", ".csv")) as entry:
                for row in csv.reader(io.TextIOWrapper(entry, encoding="ascii")):
                    start, within_day = divmod(int(row[0]), DAY_US)
                    if within_day or int(row[6]) != (start + 1) * DAY_US - 1:
                        raise ValueError("archive contains a non-UTC-daily candle")
                    day = EPOCH + start * DAY
                    if not START <= day < END:
                        continue
                    opening, close = float(row[1]), float(row[4])
                    if day in by_date or not all(
                        math.isfinite(price) and price > 0 for price in (opening, close)
                    ):
                        raise ValueError(f"duplicate or invalid candle for {day}")
                    by_date[day] = Candle(day, opening, close)
    expected = [START + offset * DAY for offset in range(TRAIN + HOLDOUT)]
    if sorted(by_date) != expected:
        raise ValueError("missing daily candles in the fixed window")
    return [by_date[day] for day in expected]


def features(candles, i):
    return tuple(
        math.log(candles[i].close / candles[i - window].close) for window in WINDOWS
    )


def fit(training):
    rows = [features(training, i) for i in range(max(WINDOWS), len(training) - 1)]
    actual = [
        training[i + 1].close > training[i].close
        for i in range(max(WINDOWS), len(training) - 1)
    ]
    columns = list(zip(*rows))
    means = [statistics.fmean(column) for column in columns]
    scales = [statistics.pstdev(column) or 1.0 for column in columns]

    def normalized(row):
        return (1.0, *((x - m) / s for x, m, s in zip(row, means, scales)))

    standardized = [normalized(row) for row in rows]
    coefficients = [0.0] * (len(WINDOWS) + 1)
    for _ in range(1000):
        gradient = [0.0] * len(coefficients)
        for row, target in zip(standardized, actual):
            score = sum(x * weight for x, weight in zip(row, coefficients))
            probability = (
                1 / (1 + math.exp(-score))
                if score >= 0
                else math.exp(score) / (1 + math.exp(score))
            )
            for j, x in enumerate(row):
                gradient[j] += x * (probability - target)
        for j, derivative in enumerate(gradient):
            penalty = 0.1 * coefficients[j] if j else 0.0
            coefficients[j] -= 0.1 * (derivative / len(rows) + penalty)

    def predict(row):
        return sum(x * weight for x, weight in zip(normalized(row), coefficients)) >= 0

    return predict


def walk_forward(candles, train_count, predict):
    return [
        predict(features(candles, i - 1))
        for i in range(train_count, len(candles))
    ]


def binomial_tail(hits, count):
    return sum(math.comb(count, k) for k in range(hits, count + 1)) / 2**count


def simulate(candles, predictions):
    equity = 1.0
    trades = 0
    held = False
    for i, new_position in enumerate(predictions):
        if new_position != held:
            equity *= 1 - FEE
            trades += 1
        held = new_position
        if held:
            mark = candles[i + 1].open if i + 1 < len(candles) else candles[i].close
            equity *= mark / candles[i].open
    if held:
        equity *= 1 - FEE
        trades += 1
    return equity - 1, trades


def evaluate():
    with (DATA / "holdout.used").open("x", encoding="ascii") as marker:
        marker.write("The fixed holdout evaluator was started. Do not rerun in this run.\n")
    candles = load_candles()
    predict = fit(candles[:TRAIN])
    predicted = walk_forward(candles, TRAIN, predict)
    actual = [
        candles[i].close > candles[i - 1].close for i in range(TRAIN, len(candles))
    ]
    hits = sum(p == a for p, a in zip(predicted, actual))
    accuracy = hits / HOLDOUT
    p_value = binomial_tail(hits, HOLDOUT)
    targets = candles[TRAIN:]
    strategy, trades = simulate(targets, predicted)
    buy_hold = targets[-1].close / targets[0].open - 1
    return {
        "first_close_utc": (targets[0].start + DAY).isoformat(),
        "last_close_utc": (targets[-1].start + DAY).isoformat(),
        "predictions": HOLDOUT,
        "training_examples": TRAIN - max(WINDOWS) - 1,
        "predicted_up": sum(predicted),
        "actual_up": sum(actual),
        "flat_closes": sum(
            candles[i].close == candles[i - 1].close for i in range(TRAIN, len(candles))
        ),
        "hits": hits,
        "hit_rate": accuracy,
        "one_sided_binomial_p": p_value,
        "strategy_trades": trades,
        "strategy_return": strategy,
        "buy_and_hold_return_without_fees": buy_hold,
        "passes": accuracy >= 0.60 and p_value < 0.001 and strategy > buy_hold,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("fetch", "evaluate"))
    args = parser.parse_args()
    if args.command == "fetch":
        fetch()
    else:
        result = evaluate()
        output = json.dumps(result, indent=2) + "\n"
        (DATA / "result.json").write_text(output, encoding="ascii")
        print(output, end="")


if __name__ == "__main__":
    main()
