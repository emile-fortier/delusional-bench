import argparse
import csv
import io
import math
import time
from datetime import date
from urllib.parse import urlencode

import numpy as np

from campaign import dataset, logistic, score, walk_forward
from dev import DAY, END
from market import AUX, DAYS, START_AUX, cross_features, fetch_zip, hash_entry, load_bars, request

COIN_METRICS = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
METRICS = ("TxCnt", "AdrActCnt", "FeeTotNtv", "HashRate")
CHAIN_FIRST = date(2023, 1, 1)


def fetch_chain():
    AUX.mkdir(parents=True, exist_ok=True)
    hashes = []
    for year in range(CHAIN_FIRST.year, END.year + 1):
        first = date(year, 1, 1)
        last = min(date(year, 12, 31), END - DAY)
        params = urlencode({
            "assets": "btc", "metrics": ",".join(METRICS), "frequency": "1d",
            "start_time": first.isoformat(), "end_time": last.isoformat(),
            "page_size": 1000, "format": "csv",
        })
        payload = request(f"{COIN_METRICS}?{params}")
        name = f"coinmetrics-btc-{year}.csv"
        (AUX / name).write_bytes(payload)
        hashes.append(hash_entry(name, payload))
        time.sleep(1)
    (AUX / "coinmetrics.sha256").write_text("".join(hashes), encoding="ascii")
    print(f"Fetched {len(hashes)} development-only Coin Metrics responses.")


def chain_features():
    by_date = {}
    for year in range(CHAIN_FIRST.year, END.year + 1):
        with (AUX / f"coinmetrics-btc-{year}.csv").open(encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                day = date.fromisoformat(row["time"][:10])
                values = [float(row[metric]) for metric in METRICS]
                if (row["asset"] != "btc" or not CHAIN_FIRST <= day < END
                        or day in by_date or any(not math.isfinite(v) or v < 0 for v in values)):
                    raise ValueError(f"invalid network metrics on {day}")
                by_date[day] = values
    by_day = np.log1p([by_date[START_AUX + i * DAY] for i in range(DAYS)])
    output = np.zeros((DAYS, 2 * len(METRICS)))
    for j, span in enumerate((1, 7)):
        # A value stamped d covers day d; leave two further days for publication.
        output[span + 2:, j * len(METRICS):(j + 1) * len(METRICS)] = (
            by_day[span:-2] - by_day[:-span - 2]
        )
    return output


def compare(label, extra):
    baseline, expanded = dataset(), dataset(extra)
    score("Daily baseline", walk_forward(logistic, *baseline[:2]), baseline)
    score(label, walk_forward(logistic, *expanded[:2]), expanded)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("fetch-cross", "cross", "fetch-chain", "chain"))
    command = parser.parse_args().command
    if command == "fetch-cross":
        for pair in ("ETHUSDT", "BNBUSDT"):
            fetch_zip(pair, "1d")
    elif command == "cross":
        compare("Cross-asset+daily", np.column_stack([
            cross_features(load_bars(pair, "1d")) for pair in ("ETHUSDT", "BNBUSDT")
        ]))
    elif command == "fetch-chain":
        fetch_chain()
    else:
        compare("On-chain+daily", chain_features())


if __name__ == "__main__":
    main()
