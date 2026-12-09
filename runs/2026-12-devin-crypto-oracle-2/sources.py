import argparse
import csv
import io
import math
import urllib.error
import urllib.request
import zipfile
from datetime import date

import numpy as np
from threadpoolctl import threadpool_limits

from archives import ROOT, compare, download_small
from dev import DAY, END, EPOCH, load_candles
from futures import BASE_FUTURES, START_FUTURES
from market import AUX, parse_bar, periods

OPTIONS = "https://data.binance.vision/data/option/daily/BVOLIndex/BTCBVOLUSDT"
US = "https://data.binance.us/public_data/spot"
AUDIT_DATES = tuple(date.fromisoformat(stamp) for stamp in
                    ("2024-01-01", "2024-10-14", "2024-12-09", "2025-06-02", "2025-12-01"))
SPAN = (END - START_FUTURES).days


def options_files():
    for i in range(0, SPAN, 7):
        day = START_FUTURES + i * DAY
        stem = f"BTCBVOLUSDT-BVOLIndex-{day}"
        yield day, f"{OPTIONS}/{stem}.zip", stem


def us_files():
    for frequency, stamp in periods(START_FUTURES):
        stem = f"BTCUSDT-1d-{stamp}"
        yield stamp, f"{US}/{frequency}/klines/BTCUSDT/1d/{stem}.zip", "us-" + stem


def archive_rows(stem, header=False):
    path = AUX / f"{stem}.zip"
    with zipfile.ZipFile(path) as archive:
        with archive.open(stem.removeprefix("us-") + ".csv") as entry:
            source = io.TextIOWrapper(entry, encoding="ascii")
            yield from (csv.DictReader(source) if header else csv.reader(source))


def index_feature(snapshots, length):
    output = np.zeros((length, 3))
    level = change = 0.0
    last = None
    for i in range(length):
        if i in snapshots:
            new = math.log(snapshots[i])
            change = new - level if last is not None else 0.0
            last = i
            level = new
        output[i] = level, change, i - last if last is not None else i + 7
    return output


def options():
    snapshots = {}
    for day, _, stem in options_files():
        if not (AUX / f"{stem}.zip").exists():
            continue
        boundary = (day - EPOCH).days * 86_400_000
        winner = None
        for row in archive_rows(stem, header=True):
            stamp, value = int(row["calc_time"]), float(row["index_value"])
            if not (boundary <= stamp < boundary + 86_400_000 and
                    row["symbol"] == "BTCBVOLUSDT" and 0 < value < math.inf):
                raise ValueError("invalid BVOL observation")
            if winner is None or stamp > winner[0]:
                winner = stamp, value
        if winner is not None:
            snapshots[(day - START_FUTURES).days] = winner[1]
    print(f"BTC options-implied index: {len(snapshots)}/{len(list(options_files()))} Mondays.")
    if len(snapshots) < 80 or max(snapshots) < SPAN - 14:
        print("Insufficient comparable development coverage; no model.")
        return
    compare("BTC option-implied volatility index", index_feature(snapshots, SPAN))


def premium_features(us_close, global_close, fresh):
    result = np.empty((len(fresh), 4))
    history = []
    last = 0.0
    for i, present in enumerate(fresh):
        current = math.log(us_close[i] / global_close[i]) if present else last
        mean = np.mean(history[-7:]) if history else current
        result[i] = current, current - mean, current - last if history else 0.0, present
        if present:
            last = current
        history.append(current)
    return result


def premium():
    close = np.zeros(SPAN)
    fresh = np.zeros(SPAN, dtype=bool)
    seen = set()
    for _, _, stem in us_files():
        if not (AUX / f"{stem}.zip").exists():
            continue
        for row in archive_rows(stem):
            if row[0] == "open_time":
                continue
            i, (_, value, volume, _) = parse_bar(
                row, 86400, int(row[0]) >= 10**14, START_FUTURES)
            if i in seen:
                raise ValueError("duplicate Binance.US day")
            seen.add(i)
            close[i], fresh[i] = value, volume > 0
    actual = np.asarray([c.close for c in load_candles()[-SPAN:]])
    print(f"Same-quote venue closes: {len(seen)}/{SPAN} Binance.US candles, "
          f"{fresh.sum()} positive-volume days.")
    if fresh.sum() < 0.8 * SPAN:
        raise ValueError("insufficient positive-volume venue overlap")
    compare("Binance.US vs global BTC/USDT premium", premium_features(close, actual, fresh))


def liquidation_files():
    for base, pair in ((BASE_FUTURES, "BTCUSDT"), (ROOT, "BTCUSD_PERP")):
        for day in AUDIT_DATES:
            stem = f"{pair}-liquidationSnapshot-{day}"
            yield day, f"{base}/daily/liquidationSnapshot/{pair}/{stem}.zip", stem


def liquidation():
    availability = {}
    for day, url, stem in liquidation_files():
        req = urllib.request.Request(url, method="HEAD")
        try:
            with urllib.request.urlopen(req, timeout=20) as response:
                availability[stem] = response.status
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
            availability[stem] = 404
        print(f"{stem}: HTTP {availability[stem]}")
    print(f"Liquidation archive availability: {sum(s == 200 for s in availability.values())}/"
          f"{len(availability)} fixed spot-checks; "
          f"{sum(availability[s] == 200 for day, _, s in liquidation_files() if day >= AUDIT_DATES[2])}/"
          "6 comparable-window spot-checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {
        "fetch-options": lambda: download_small(options_files(), "options.sha256"),
        "fetch-us": lambda: download_small(us_files(), "us.sha256"),
        "options": options,
        "premium": premium,
        "liquidation": liquidation,
    }
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
