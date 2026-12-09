import argparse
from urllib.error import HTTPError, URLError

import numpy as np
from threadpoolctl import threadpool_limits

from market import fetch_zip, load_bars
from new_archives import START_NEW, change, compare

PAIRS = ("LTCBTC", "BCHBTC")


def breadth(panel):
    _, close, volume, buy = panel.transpose(2, 0, 1)
    daily = np.column_stack([change(np.log(v), 1) for v in close.T])
    week = np.column_stack([change(np.log(v), 7) for v in close.T])
    aggregate = (2*buy-volume).sum(1)/volume.sum(1).clip(1e-8)
    return np.column_stack(((daily>0).mean(1), abs(week[:, 0]-week[:, 1]), aggregate))


def evaluate():
    panel = np.stack([load_bars(pair, "1d", START_NEW) for pair in PAIRS], axis=1)
    compare([("Mineable BTC-quoted breadth", breadth(panel))])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("fetch", "evaluate"))
    with threadpool_limits(limits=1):
        if parser.parse_args().command == "fetch":
            try:
                for pair in PAIRS:
                    fetch_zip(pair, "1d", START_NEW)
            except (HTTPError, URLError) as err:
                raise SystemExit(f"Archive access stopped: {err}") from None
        else:
            evaluate()
