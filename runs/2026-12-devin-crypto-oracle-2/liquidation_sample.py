import argparse
import csv
import gzip
import math
import time
from datetime import date

import numpy as np
from threadpoolctl import threadpool_limits

from archives import compare
from dev import DAY, END, EPOCH
from futures import START_FUTURES
from market import AUX, hash_entry, request

ROOT = "https://datasets.tardis.dev/v1/binance-futures/liquidations"
SPAN = (END - START_FUTURES).days


def snapshots():
    day = START_FUTURES
    while day < END:
        yield day, f"tardis-BTCUSDT-liquidations-{day}.csv.gz"
        day = (day + 32 * DAY).replace(day=1)


def fetch():
    hashes = []
    for day, name in snapshots():
        path = AUX / name
        if not path.exists():
            path.write_bytes(request(f"{ROOT}/{day:%Y/%m/%d}/BTCUSDT.csv.gz"))
            time.sleep(0.5)
        hashes.append(hash_entry(name, path.read_bytes()))
    (AUX / "liquidations.sha256").write_text("".join(hashes), encoding="ascii")
    print(f"Fetched {len(hashes)} keyless first-of-month archives.")


def capture(rows, day):
    midnight = (day - EPOCH).days * 86_400_000_000
    finish = midnight + 86_400_000_000
    count = 0
    total = signed = 0.0
    for row in rows:
        if row["exchange"] != "binance-futures" or row["symbol"] != "BTCUSDT":
            raise ValueError("unexpected liquidation product")
        occurred, arrived = int(row["timestamp"]), int(row["local_timestamp"])
        if not (midnight <= occurred < finish and midnight <= arrived < finish):
            continue
        value = float(row["price"]) * float(row["amount"])
        direction = {"buy": 1, "sell": -1, "unknown": 0}[row["side"]]
        if not 0 < value < math.inf:
            raise ValueError("invalid liquidation notional")
        count += 1
        total += value
        signed += direction * value
    return count, math.log1p(total), signed / total if total else 0.0


def evaluate():
    samples = {}
    events = 0
    for day, name in snapshots():
        with gzip.open(AUX / name, "rt", encoding="ascii", newline="") as stream:
            count, level, imbalance = capture(csv.DictReader(stream), day)
        samples[(day-START_FUTURES).days] = level, imbalance
        events += count
    print(f"Liquidation sample: {len(samples)} first-of-month UTC days, {events:,} captured events.")
    if len(samples) < 20 or events == 0:
        raise ValueError("insufficient observed liquidations")
    last = 0
    level = imbalance = 0.0
    data = []
    for i in range(SPAN):
        if i in samples:
            level, imbalance = samples[i]
            last = i
        data.append((level, imbalance, i-last))
    compare("First-of-month liquidation pressure", np.asarray(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = {"fetch": fetch, "evaluate": evaluate}
    parser.add_argument("command", choices=methods)
    with threadpool_limits(limits=1):
        methods[parser.parse_args().command]()
