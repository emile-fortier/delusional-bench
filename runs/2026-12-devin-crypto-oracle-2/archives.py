import argparse
import csv
import io
import math
import time
import urllib.error
import urllib.request
import zipfile
from datetime import date

import numpy as np
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, walk_forward
from dev import BASE, DAY, END, EPOCH, load_candles
from futures import BASE_FUTURES, START_FUTURES
from market import AUX, DAYS, START_AUX, hash_entry, load_bars, periods, request
from micro_breadth import SAMPLE_DAY, SAMPLE_NAME, volume_clock
from next_models import restrict

ROOT = "https://data.binance.vision/data/futures/cm"
CARRY_SPAN = (END - START_FUTURES).days


def carry_files():
    for frequency, stamp in periods(START_FUTURES):
        first = date.fromisoformat(stamp + "-01" if frequency == "monthly" else stamp)
        last = (first + 32 * DAY).replace(day=1) - DAY if frequency == "monthly" else first
        for year in (first.year, first.year + 1):
            for month in (3, 6, 9, 12):
                following = date(year + (month == 12), month % 12 + 1, 1)
                end = following - DAY
                expiry = end - (end.weekday() - 4) % 7 * DAY
                if (expiry - last).days > 185 or (expiry - first).days < 7:
                    continue
                pair = f"BTCUSD_{expiry:%y%m%d}"
                stem = f"{pair}-1d-{stamp}"
                yield expiry, f"{ROOT}/{frequency}/klines/{pair}/1d/{stem}.zip", stem


def metric_files():
    for delta in range(0, CARRY_SPAN, 7):
        day = START_FUTURES + delta * DAY
        stem = f"BTCUSDT-metrics-{day}"
        yield day, f"{BASE_FUTURES}/daily/metrics/BTCUSDT/{stem}.zip", stem


def download_small(files, manifest):
    hashes = []
    for _, url, stem in files:
        name = stem + ".zip"
        if not (AUX / name).exists():
            try:
                payload = request(url)
            except urllib.error.HTTPError as error:
                if error.code != 404:
                    raise
                time.sleep(0.5)
                continue
            (AUX / name).write_bytes(payload)
            time.sleep(0.5)
        hashes.append(hash_entry(name, (AUX / name).read_bytes()))
    (AUX / manifest).write_text("".join(hashes), encoding="ascii")
    print(f"Manifest: {len(hashes)} archives.")


def daily_curve(quotes, spot, day):
    valid = sorted((expiry, close) for expiry, close in quotes.items()
                   if (expiry - day).days >= 7)
    basis = [365 * math.log(close / spot) / (expiry - day).days
             for expiry, close in valid[:2]]
    return [basis[0] if basis else 0.0,
            basis[1] - basis[0] if len(basis) == 2 else 0.0,
            float(bool(basis)), float(len(basis) == 2)]


def compare(label, inputs):
    padded = np.zeros((DAYS, inputs.shape[1]))
    padded[-len(inputs)+1:] = inputs[:-1]
    offset = DAYS - len(inputs) + 8 - 30
    baseline = restrict(dataset(), offset)
    alternative = restrict(dataset(padded), offset)
    score("Matched daily reference", walk_forward(logistic, *baseline[:2]), baseline)
    score(label, walk_forward(logistic, *alternative[:2]), alternative)


def carry():
    records = [{} for _ in range(CARRY_SPAN)]
    for expiry, _, stem in carry_files():
        path = AUX / f"{stem}.zip"
        if not path.exists():
            continue
        with zipfile.ZipFile(path) as archive, archive.open(stem + ".csv") as file:
            for row in csv.reader(io.TextIOWrapper(file, encoding="ascii")):
                if row[0] == "open_time":
                    continue
                ms = int(row[0])
                day = EPOCH + ms // 86_400_000 * DAY
                value = float(row[4])
                if (not START_FUTURES <= day < END or ms % 86_400_000
                        or not ms <= int(row[6]) < ms + 86_400_000
                        or not 0 < value < math.inf):
                    raise ValueError("invalid dated future")
                if (expiry - day).days >= 7:
                    marks = records[(day - START_FUTURES).days]
                    if expiry in marks:
                        raise ValueError("duplicate dated future")
                    marks[expiry] = value
    candles = load_candles()[-CARRY_SPAN:]
    inputs = np.asarray([daily_curve(record, candle.close, START_FUTURES + i * DAY)
                         for i, (record, candle) in enumerate(zip(records, candles, strict=True))])
    print(f"Carry coverage: near {int(inputs[:, 2].sum())}/{len(inputs)}, "
          f"two contracts {int(inputs[:, 3].sum())}/{len(inputs)}.")
    if inputs[:, 2].mean() < 0.8:
        raise ValueError("insufficient dated futures coverage")
    compare("Dated-futures carry curve", inputs)


def positioning():
    weekly = {}
    for day, _, stem in metric_files():
        path = AUX / f"{stem}.zip"
        if not path.exists():
            continue
        with zipfile.ZipFile(path) as archive, archive.open(stem + ".csv") as file:
            reader = csv.DictReader(io.TextIOWrapper(file, encoding="ascii"))
            fields = ("sum_open_interest", "sum_taker_long_short_vol_ratio")
            usable = [(row["create_time"], [float(row[k]) for k in fields])
                      for row in reader
                      if row["create_time"][:10] == day.isoformat()
                      and all(row[k] not in ("", None) for k in fields)]
        if usable:
            _, levels = max(usable)
            if not all(0 < v < math.inf for v in levels):
                raise ValueError("invalid metrics levels")
            weekly[(day - START_FUTURES).days] = np.log(levels)
    print(f"Positioning coverage: {len(weekly)}/{len(list(metric_files()))} Monday snapshots.")
    if len(weekly) < 75:
        raise ValueError("insufficient positioning coverage")
    features = []
    previous = current = np.zeros(2)
    delta = age = 0.0
    for i in range(CARRY_SPAN):
        if i in weekly:
            current = weekly[i]
            delta = current[0] - previous[0] if i and age else 0
            previous = current
            age = 0
        features.append((delta, current[1], age))
        age += 1
    compare("Open interest and taker positioning", np.asarray(features))


def fetch_trades():
    name = f"{SAMPLE_NAME}.zip"
    with urllib.request.urlopen(f"{BASE}/daily/aggTrades/BTCUSDT/{name}", timeout=45) as res:
        payload = res.read(50_000_001)
    if not 0 < len(payload) <= 50_000_000:
        raise ValueError("trade archive exceeds the preset 50 MB cap")
    (AUX / name).write_bytes(payload)
    (AUX / "full-trades.sha256").write_text(hash_entry(name, payload), encoding="ascii")


def trade_flow(rows, day, budget):
    start = (day - EPOCH).days * 86_400_000
    bins = np.zeros((288, 2))

    def trades():
        last_ms, last_id = start, None
        for row in rows:
            identifier, ms = int(row[0]), int(row[5])
            if not last_ms <= ms < start + 86_400_000 or (
                    last_id is not None and last_id + 1 != identifier):
                raise ValueError("unordered or incomplete aggregate trades")
            last_ms, last_id = ms, identifier
            quote = float(row[1]) * float(row[2])
            sign = {"true": -1, "false": 1}[row[6].lower()]
            if not 0 < quote < math.inf:
                raise ValueError("invalid trade volume")
            slot = (ms - start) // 300_000
            bins[slot, 0] += quote
            bins[slot, 1] += quote if sign == 1 else 0.0
            yield quote, sign * quote

    filled = imbalance = total = 0.0
    buckets = trades_seen = 0
    for quote, net in trades():
        trades_seen += 1
        while quote > 1e-9:
            take = min(quote, budget - filled)
            imbalance += take if net > 0 else -take
            filled += take
            quote -= take
            if filled >= budget - 1e-9:
                total += abs(imbalance) / budget
                buckets += 1
                imbalance = filled = 0.0
    return bins, buckets, total / buckets if buckets else 0.0, trades_seen


def vpin():
    bars = load_bars("BTCUSDT", "5m")
    index = (SAMPLE_DAY - START_AUX).days * 288
    reference = bars[index:index + 288, 2:]
    budget = bars[index - 7 * 288:index, 2].sum() / (7 * 48)
    with zipfile.ZipFile(AUX / f"{SAMPLE_NAME}.zip") as archive:
        with archive.open(f"{SAMPLE_NAME}.csv") as entry:
            bins, n, exact, trades = trade_flow(
                csv.reader(io.TextIOWrapper(entry, encoding="ascii")), SAMPLE_DAY, budget)
    error = np.max(np.abs(bins.sum(0) - reference.sum(0)) / reference.sum(0))
    if error > 0.001 or not n:
        raise ValueError("whole-day trade totals do not reconcile with candles")
    quote, buy = bins.T
    net = 2 * buy - quote
    proxy = np.mean(volume_clock(quote, net, budget))
    clock = np.mean(np.abs(net[quote > 0]) / quote[quote > 0])
    print(f"{trades:,} aggTrades, {n} complete volume buckets, "
          f"max daily reconciliation error {error:.8%}.")
    print(f"Trade-order VPIN {exact:.6f}; five-minute VPIN proxy {proxy:.6f}; "
          f"five-minute time-clock mean imbalance {clock:.6f}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {"fetch-carry": lambda: download_small(carry_files(), "dated.sha256"),
                "fetch-positioning": lambda: download_small(metric_files(), "positioning.sha256"),
                "fetch-trades": fetch_trades, "carry": carry, "positioning": positioning, "vpin": vpin}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
