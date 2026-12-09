import csv
import hashlib
import io
import math
import time
import urllib.request
import zipfile
from datetime import date

import numpy as np

from dev import BASE, DATA, DAY, END, EPOCH, START

START_AUX = date(2023, 1, 1)
AUX = DATA / "aux"
HOUR = 3600
DAYS = (END - START_AUX).days


def periods(start=START_AUX):
    day = start
    while day < END.replace(day=1):
        yield "monthly", day.strftime("%Y-%m")
        day = (day + 32 * DAY).replace(day=1)
    while day < END:
        yield "daily", day.isoformat()
        day += DAY


def fetch_zip(pair, interval, start=START_AUX):
    AUX.mkdir(parents=True, exist_ok=True)
    manifest = []
    for frequency, period in periods(start):
        name = f"{pair}-{interval}-{period}.zip"
        url = f"{BASE}/{frequency}/klines/{pair}/{interval}/{name}"
        payload = request(url)
        (AUX / name).write_bytes(payload)
        manifest.append(hash_entry(name, payload))
        time.sleep(1)
    (AUX / f"{pair}-{interval}.sha256").write_text("".join(manifest), encoding="ascii")
    print(f"Fetched {len(manifest)} {pair} {interval} archives.")


def request(url):
    with urllib.request.urlopen(url, timeout=20) as res:
        payload = res.read(1_000_001)
    if len(payload) > 1_000_000:
        raise ValueError("payload exceeds 1 MB")
    return payload


def hash_entry(name, payload):
    return f"{hashlib.sha256(payload).hexdigest()}  data/development/aux/{name}\n"


def parse_bar(row, seconds, micros, start=START_AUX):
    units = 1_000_000 if micros else 1_000
    tick, offset = divmod(int(row[0]), units * seconds)
    if offset or not int(row[0]) <= int(row[6]) < (tick + 1) * units * seconds:
        raise ValueError("bar does not align on UTC grid")
    first = (start - EPOCH).days * 86400 // seconds
    last = (END - EPOCH).days * 86400 // seconds
    if not first <= tick < last:
        raise ValueError("bar lies outside the development window")
    opened, closed, volume, buy = (float(row[i]) for i in (1, 4, 7, 10))
    if not (0 < opened < math.inf and 0 < closed < math.inf and
            0 <= buy <= volume < math.inf):
        raise ValueError("bad bar prices or volume")
    return tick - first, (opened, closed, volume, buy)


def load_bars(pair, interval, start=START_AUX):
    seconds = {"1d": 86400, "1h": HOUR, "5m": 300}[interval]
    count = (END - start).days * 86400 // seconds
    result = {}
    for _, period in periods(start):
        name = f"{pair}-{interval}-{period}"
        with zipfile.ZipFile(AUX / f"{name}.zip") as archive:
            with archive.open(f"{name}.csv") as entry:
                for row in csv.reader(io.TextIOWrapper(entry, encoding="ascii")):
                    tick, bar = parse_bar(row, seconds, period[:4] >= "2025", start)
                    if tick in result:
                        raise ValueError("duplicate bar")
                    result[tick] = bar
    return complete_bars(result, count, seconds)


def complete_bars(result, count, seconds):
    missing = count - len(result)
    if missing and (seconds not in (300, HOUR) or 0 not in result):
        raise ValueError(f"expected {count} bars, got {len(result)}")
    ordered = []
    for tick in range(count):
        if tick in result:
            ordered.append(result[tick])
        else:
            previous_close = ordered[-1][1]
            ordered.append((previous_close, previous_close, 0, 0))
    if missing:
        unit = "hour(s)" if seconds == HOUR else "five-minute bar(s)"
        print(f"Filled {missing} missing UTC {unit} with previous close and zero volume.")
    return np.asarray(ordered)


def intraday_features(hourly):
    opened, closed, volume, buy = hourly.reshape(-1, 24, 4).transpose(2, 0, 1)
    changes = np.log(closed / opened)
    balance = 2 * buy - volume
    return np.column_stack((
        changes[:, :8].sum(1), changes[:, 8:16].sum(1), changes[:, 16:].sum(1),
        np.sqrt((changes ** 2).sum(1)),
        balance.sum(1) / volume.sum(1),
        balance[:, :8].sum(1) / volume[:, :8].sum(1),
        balance[:, -8:].sum(1) / volume[:, -8:].sum(1),
        volume[:, -8:].sum(1) / volume.sum(1),
        np.abs(balance.reshape(-1, 6, 4).sum(2)).sum(1) / volume.sum(1),
    ))


def cross_features(bars):
    # Both assets trade around the clock; only a finished prior candle is used.
    output = np.zeros((len(bars), 4))
    for j, span in enumerate((1, 3, 7)):
        output[span:, j] = np.log(bars[span:, 1] / bars[:-span, 1])
    output[:, -1] = np.log(bars[:, 1] / bars[:, 0])
    return output
