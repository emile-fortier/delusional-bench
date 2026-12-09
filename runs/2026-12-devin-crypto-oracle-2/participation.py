import argparse
import csv
import io
import time
import zipfile
from urllib.error import HTTPError, URLError

import numpy as np
from threadpoolctl import threadpool_limits

from dev import DATA, DAY, END, archives, filename
from market import AUX, fetch_zip, hash_entry, parse_bar, periods, request
from new_archives import START_NEW, change, compare

COIN = "https://data.binance.vision/data/futures/cm"
PERP = "BTCUSD_PERP"
SPAN = (END-START_NEW).days


def coin_files():
    for frequency, stamp in periods(START_NEW):
        name = f"{PERP}-1d-{stamp}"
        yield f"{COIN}/{frequency}/klines/{PERP}/1d/{name}.zip", name


def fetch_inverse():
    AUX.mkdir(parents=True, exist_ok=True)
    files = []
    for url, name in coin_files():
        payload = request(url)
        basename = f"cm-{name}.zip"
        (AUX / basename).write_bytes(payload)
        files.append(hash_entry(basename, payload))
        time.sleep(1)
    (AUX / "inverse.sha256").write_text("".join(files), encoding="ascii")
    print(f"Fetched {len(files)} coin-margined daily archives.")


def candle_rows(path, member):
    with zipfile.ZipFile(path) as archive:
        with archive.open(f"{member}.csv") as stream:
            for row in csv.reader(io.TextIOWrapper(stream, encoding="ascii")):
                if row[0] != "open_time":
                    yield row


def read_markets(kind):
    by_day = {}
    if kind == "inverse":
        files = ((AUX / f"cm-{name}.zip", name, False) for _, name in coin_files())
    elif kind == "brl":
        files = ((AUX / f"BTCBRL-1d-{p}.zip", f"BTCBRL-1d-{p}", p[:4] >= "2025")
                 for _, p in periods(START_NEW))
    else:
        files = ((DATA / filename(p), filename(p)[:-4], p[:4] >= "2025")
                 for _, p in archives() if p >= START_NEW.strftime("%Y-%m"))
    for path, name, micros in files:
        for row in candle_rows(path, name):
            day, (_, close, quote, quote_buy) = parse_bar(row, 86400, micros, START_NEW)
            volume = float(row[5])
            buy = float(row[9]) if kind == "inverse" else quote_buy
            total = volume if kind == "inverse" else quote
            if day in by_day or not (0 <= buy <= total and 0 <= volume < np.inf):
                raise ValueError("duplicate bar or invalid participation units")
            by_day[day] = (close, max(total, 1e-8), buy, volume)
    if len(by_day) != SPAN:
        raise ValueError("participation panel is not complete")
    return np.asarray([by_day[d] for d in range(SPAN)])


def activity_surprise(volume):
    log_volume = np.log1p(volume)
    trailing = np.lib.stride_tricks.sliding_window_view(log_volume, 7)[:-1].mean(1)
    return np.r_[np.zeros(7), log_volume[7:]-trailing]


def inverse():
    close, total, buy, _ = read_markets("inverse").T
    side = 2*buy/total-1
    disagrees = side*np.sign(change(np.log(close), 1))
    compare([("Coin-margined participation", np.column_stack((activity_surprise(total), side, disagrees)))])


def brl():
    _, total, buy, base = read_markets("brl").T
    _, _, _, reference = read_markets("usdt").T
    side = 2*buy/total-1
    ratio = base/(base+reference).clip(1e-8)
    weekday = np.asarray([(START_NEW+i*DAY).weekday()<5 for i in range(SPAN)])
    features = np.column_stack((activity_surprise(total), ratio, side, ratio*weekday))
    compare([("BRL fiat-rail participation", features)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = {"fetch-inverse": fetch_inverse, "fetch-brl": lambda: fetch_zip("BTCBRL", "1d", START_NEW),
               "inverse": inverse, "brl": brl}
    parser.add_argument("command", choices=methods)
    with threadpool_limits(limits=1):
        try:
            methods[parser.parse_args().command]()
        except (HTTPError, URLError) as err:
            raise SystemExit(f"Archive access stopped: {err}") from None
