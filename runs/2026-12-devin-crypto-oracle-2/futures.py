import argparse
import csv
import io
import time
import zipfile
from datetime import date

import numpy as np

from campaign import dataset, logistic, score, walk_forward
from dev import DAY, END, EPOCH, load_candles
from market import AUX, START_AUX, hash_entry, parse_bar, periods, request
from next_models import restrict

BASE_FUTURES = "https://data.binance.vision/data/futures/um"
START_FUTURES = date(2024, 1, 1)
EXPECTED = (END - START_FUTURES).days


def futures_files():
    for frequency, stamp in periods(START_FUTURES):
        yield f"{frequency}/klines/BTCUSDT/1d", f"BTCUSDT-1d-{stamp}"
        if frequency == "monthly":
            yield "monthly/fundingRate/BTCUSDT", f"BTCUSDT-fundingRate-{stamp}"


def fetch():
    AUX.mkdir(parents=True, exist_ok=True)
    manifest = []
    for path, filename in futures_files():
        payload = request(f"{BASE_FUTURES}/{path}/{filename}.zip")
        saved = f"um-{filename}.zip"
        (AUX / saved).write_bytes(payload)
        manifest.append(hash_entry(saved, payload))
        time.sleep(1)
    (AUX / "futures.sha256").write_text("".join(manifest), encoding="ascii")
    print(f"Fetched {len(manifest)} bounded futures archives.")


def forward_marks(observed):
    filled = np.empty_like(observed)
    last = 0.0
    for i, value in enumerate(observed):
        if np.isfinite(value):
            last = value
        filled[i] = last
    return filled


def load_futures():
    by_day = {}
    records = {}
    for path, name in futures_files():
        with zipfile.ZipFile(AUX / f"um-{name}.zip") as archive:
            with archive.open(f"{name}.csv") as file:
                rows = csv.reader(io.TextIOWrapper(file, encoding="ascii"))
                for row in rows:
                    if row[0] in ("open_time", "calc_time"):
                        continue
                    if "klines" in path:
                        i, bar = parse_bar(row, 86400, False, START_FUTURES)
                        if i in by_day:
                            raise ValueError("duplicate futures candle")
                        by_day[i] = bar[1]
                    else:
                        timestamp = int(row[0])
                        day = EPOCH + timestamp // 86_400_000 * DAY
                        rate = float(row[2])
                        if not START_FUTURES <= day < END or not np.isfinite(rate):
                            raise ValueError(f"funding outside the fixed window: {day}")
                        if timestamp in records and rate != records[timestamp]:
                            raise ValueError("inconsistent duplicate funding settlement")
                        records[timestamp] = rate
    if len(by_day) != EXPECTED or not records:
        raise ValueError("unusable futures archive coverage")
    observed = np.full(EXPECTED, np.nan)
    for timestamp, rate in records.items():
        day = EPOCH + timestamp // 86_400_000 * DAY
        i = (day - START_FUTURES).days
        observed[i] = rate + (observed[i] if np.isfinite(observed[i]) else 0.0)
    return np.asarray([by_day[i] for i in range(EXPECTED)]), observed


def evaluate():
    perp, actual_funding = load_futures()
    spot = np.array([c.close for c in load_candles()[-EXPECTED:]])
    basis = np.log(perp / spot)
    funding = forward_marks(actual_funding)
    weekly = np.zeros_like(funding)
    cumulative = np.r_[0, np.cumsum(funding)]
    weekly[6:] = (cumulative[7:] - cumulative[:-7]) / 7
    aligned = np.zeros(((END - START_AUX).days, 5))
    aligned[-EXPECTED:] = np.column_stack((
        basis, np.r_[0.0, np.diff(basis)], funding, weekly, np.isfinite(actual_funding),
    ))
    print(f"Funding present on {np.isfinite(actual_funding).sum()}/{EXPECTED} pre-holdout dates.")
    offset = (START_FUTURES - START_AUX).days + 8 - 30
    data = restrict(dataset(aligned), offset)
    reference = restrict(dataset(), offset)
    score("Daily reference (same history)", walk_forward(logistic, *reference[:2]), reference)
    score("Futures basis + funding", walk_forward(logistic, *data[:2]), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("fetch", "evaluate"))
    (fetch if parser.parse_args().command == "fetch" else evaluate)()
