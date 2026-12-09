import argparse
import time
from urllib.error import HTTPError, URLError

import numpy as np
from threadpoolctl import threadpool_limits

from dev import DAY, END, EPOCH
from futures import BASE_FUTURES
from market import AUX, fetch_zip, hash_entry, load_bars, periods, request
from new_archives import START_NEW, change, compare
from participation import SPAN, activity_surprise, candle_rows, coin_files

FUNDING_PAIRS = ("ETHUSDT", "BNBUSDT")


def rotation():
    _, close, turnover, buy = load_bars("ETHBTC", "1d", START_NEW).T
    imbalance = 2*buy/turnover.clip(1e-8)-1
    panel = np.column_stack((change(np.log(close), 1), change(np.log(close), 7),
                             imbalance, activity_surprise(turnover)))
    compare([("ETH/BTC direct rotation", panel)])


def funding_files():
    for frequency, month in periods(START_NEW):
        if frequency == "monthly":
            for pair in FUNDING_PAIRS:
                name = f"{pair}-fundingRate-{month}"
                yield pair, name, f"{BASE_FUTURES}/monthly/fundingRate/{pair}/{name}.zip"


def fetch_funding():
    AUX.mkdir(parents=True, exist_ok=True)
    hashes = []
    for _, name, url in funding_files():
        payload = request(url)
        basename = f"um-{name}.zip"
        (AUX / basename).write_bytes(payload)
        hashes.append(hash_entry(basename, payload))
        time.sleep(1)
    (AUX / "alt-funding.sha256").write_text("".join(hashes), encoding="ascii")
    print(f"Fetched {len(hashes)} altcoin funding archives.")


def carried_funding(observed):
    carry, age = np.empty(len(observed)), np.empty(len(observed))
    last, elapsed = 0., 365
    for i, rate in enumerate(observed):
        if np.isfinite(rate):
            last, elapsed = rate, 0
        else:
            elapsed += 1
        carry[i], age[i] = last, elapsed
    return carry, age


def alt_funding():
    by_pair = {pair: {} for pair in FUNDING_PAIRS}
    for pair, name, _ in funding_files():
        for row in candle_rows(AUX / f"um-{name}.zip", name):
            if row[0] == "calc_time":
                continue
            timestamp, rate = int(row[0]), float(row[2])
            stamp = EPOCH + (timestamp//86_400_000)*DAY
            if not START_NEW <= stamp < END or not np.isfinite(rate):
                raise ValueError("invalid settlement")
            if timestamp in by_pair[pair] and by_pair[pair][timestamp] != rate:
                raise ValueError("inconsistent duplicate settlement")
            by_pair[pair][timestamp] = rate
    values = []
    for pair in FUNDING_PAIRS:
        observed = np.full(SPAN, np.nan)
        for timestamp, rate in by_pair[pair].items():
            index = (EPOCH-START_NEW).days + timestamp//86_400_000
            observed[index] = rate+(observed[index] if np.isfinite(observed[index]) else 0.)
        print(f"{pair} funding coverage: {np.isfinite(observed).sum()}/{SPAN} days.")
        values.append(carried_funding(observed))
    (eth, age_eth), (bnb, age_bnb) = values
    mean = (eth+bnb)/2
    weekly = np.r_[np.zeros(6), np.lib.stride_tricks.sliding_window_view(mean, 7).mean(1)]
    panel = np.column_stack((mean, abs(eth-bnb), weekly, np.maximum(age_eth, age_bnb)))
    compare([("Altcoin funding spillover", panel)])


def multiplier_bounds(low, high, contracts, base):
    scale = np.asarray(base)/np.asarray(contracts)
    return np.column_stack((low*scale, high*scale))


def unit_audit():
    records = []
    for _, name in coin_files():
        records.extend([float(row[k]) for k in (3, 2, 5, 7, 9, 10)]
                       for row in candle_rows(AUX / f"cm-{name}.zip", name))
    data = np.asarray(records)
    if len(data) != SPAN:
        raise ValueError("incomplete inverse contract panel")
    low, high = data[:, :2].T
    pooled = []
    for name, columns in (("All contracts", [2, 3]), ("Taker-buy contracts", [4, 5])):
        contracts, base = data[:, columns].T
        valid = (contracts>0) & (base>0)
        b = multiplier_bounds(low[valid], high[valid], contracts[valid], base[valid])
        pooled.append(b)
        violations = np.count_nonzero((b[:, 0]>100) | (b[:, 1]<100))
        print(f"{name}: {valid.sum()} nonempty days; {violations} candidate multiplier violations.")
    ranges = np.concatenate(pooled)
    print(f"Feasible common multiplier: [{ranges[:, 0].max():.6f}, {ranges[:, 1].min():.6f}] USD per contract.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = {"fetch-rotation": lambda: fetch_zip("ETHBTC", "1d", START_NEW),
               "fetch-alt-funding": fetch_funding, "rotation": rotation, "alt-funding": alt_funding, "units": unit_audit}
    parser.add_argument("command", choices=methods)
    with threadpool_limits(limits=1):
        try:
            methods[parser.parse_args().command]()
        except (HTTPError, URLError) as err:
            raise SystemExit(f"Archive access stopped: {err}") from None
