import argparse
from datetime import date
from urllib.error import HTTPError, URLError

import numpy as np
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, walk_forward
from dev import END, load_candles
from market import START_AUX, fetch_zip, load_bars

START_NEW = date(2024, 1, 1)
NEW_PAIRS = ("PAXGUSDT", "USDCUSDT", "BTCUSDC")
FIRST = 9


def change(values, width):
    return np.r_[np.zeros(width), values[width:]-values[:-width]]


def lagged_panel(panel):
    return panel[FIRST-2:-2]


def converted_premium(btc_usdc, usd_conversion, btc_usdt):
    return np.log(btc_usdc)+np.log(usd_conversion)-np.log(btc_usdt)


def compare(panels):
    data = dataset()
    offset = (START_NEW-START_AUX).days+FIRST-30
    x, y = (a[offset:] for a in data[:2])
    for name, panel in [("Matched daily logistic", None), *panels]:
        matrix = x if panel is None else np.column_stack((x, lagged_panel(panel)))
        score(name, walk_forward(logistic, matrix, y), data, comparisons=len(panels))


def gold():
    bars = load_bars("PAXGUSDT", "1d", START_NEW)
    px = np.log(bars[:, 1])
    imbalance = (2*bars[:, 3]-bars[:, 2])/bars[:, 2].clip(1e-8)
    compare([("Tokenized gold spot", np.column_stack((change(px, 1), change(px, 7), imbalance)))])


def peg():
    bars = load_bars("USDCUSDT", "1d", START_NEW)
    p = np.log(bars[:, 1])
    f = (2*bars[:, 3]-bars[:, 2])/bars[:, 2].clip(1e-8)
    compare([("USDC/USDT peg dislocation", np.column_stack((p, abs(p), change(p, 7), f)))])


def triangle():
    alternate, converter = (load_bars(pair, "1d", START_NEW)[:, 1] for pair in ("BTCUSDC", "USDCUSDT"))
    main = np.asarray([c.close for c in load_candles()][-(END-START_NEW).days:])
    raw = np.log(alternate/main)
    converted = converted_premium(alternate, converter, main)
    compare([("Unconverted quote premium", np.column_stack((raw, change(raw, 1), change(raw, 7)))),
             ("Quote-converted triangle premium",
              np.column_stack((converted, change(converted, 1), change(converted, 7))))])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    models = {fn.__name__: fn for fn in (gold, peg, triangle)}
    parser.add_argument("command", choices=(*models, "fetch"))
    parser.add_argument("pair", nargs="?", choices=NEW_PAIRS)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        if args.command == "fetch":
            if args.pair is None:
                parser.error("fetch requires a pair")
            try:
                fetch_zip(args.pair, "1d", START_NEW)
            except (HTTPError, URLError) as err:
                raise SystemExit(f"Archive access stopped for {args.pair}: {err}") from None
        else:
            models[args.command]()
