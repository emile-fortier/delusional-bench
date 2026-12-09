import argparse
import csv
import io
import struct
import urllib.request
import zlib
from datetime import date

import numpy as np

from campaign import dataset, logistic, score, walk_forward
from dev import BASE, EPOCH
from market import AUX, DAYS, START_AUX, fetch_zip, hash_entry, load_bars

SAMPLE_DAY = date(2024, 10, 15)
SAMPLE_NAME = f"BTCUSDT-aggTrades-{SAMPLE_DAY}"
PREFIX_LENGTH = 524288
START_BREADTH = date(2024, 1, 1)
NEW_PAIRS = ("ADAUSDT", "DOGEUSDT", "SOLUSDT", "XRPUSDT")
ALL_PAIRS = ("ETHUSDT", "BNBUSDT", *NEW_PAIRS)


def fetch_trade_prefix():
    url = f"{BASE}/daily/aggTrades/BTCUSDT/{SAMPLE_NAME}.zip"
    req = urllib.request.Request(url, headers={"Range": f"bytes=0-{PREFIX_LENGTH - 1}"})
    with urllib.request.urlopen(req, timeout=20) as res:
        if res.status != 206 or not res.headers.get("Content-Range", "").startswith(
            f"bytes 0-{PREFIX_LENGTH - 1}/"
        ):
            raise ValueError("archive did not honor its advertised byte-range support; stopped")
        payload = res.read(PREFIX_LENGTH + 1)
    if len(payload) != PREFIX_LENGTH:
        raise ValueError("wrong archived prefix length")
    name = f"{SAMPLE_NAME}.zip-prefix"
    (AUX / name).write_bytes(payload)
    (AUX / "trade-prefix.sha256").write_text(hash_entry(name, payload), encoding="ascii")
    print(f"Fetched one {PREFIX_LENGTH:,}-byte archive prefix.")


def trade_rows(payload):
    signature, _, flags, method, *rest = struct.unpack_from("<4s5H3I2H", payload)
    filename_size, extra_size = rest[-2:]
    name = payload[30:30 + filename_size]
    if (signature, flags & 1, method, name) != (b"PK\x03\x04", 0, 8, (SAMPLE_NAME + ".csv").encode()):
        raise ValueError("unexpected ZIP local header")
    body = zlib.decompressobj(-15).decompress(payload[30 + filename_size + extra_size:], 8_000_000)
    stream = io.StringIO(body[:body.rfind(b"\n") + 1].decode("ascii"))
    return list(csv.reader(stream))


def verify_trades(bars):
    rows = trade_rows((AUX / f"{SAMPLE_NAME}.zip-prefix").read_bytes())
    day_start = (SAMPLE_DAY - EPOCH).days * 86_400_000
    groups = np.zeros((288, 2))
    last_tick = -1
    for row in rows:
        tick = (int(row[5]) - day_start) // 300_000
        if not max(last_tick, 0) <= tick < len(groups):
            raise ValueError("trade sample is not sequential within the fixed day")
        if row[6].lower() not in ("true", "false"):
            raise ValueError("bad maker side")
        quote = float(row[1]) * float(row[2])
        groups[tick] += quote, quote if row[6].lower() == "false" else 0
        last_tick = tick
    if last_tick < 1:
        raise ValueError("trade prefix does not contain a complete five-minute interval")
    index = (SAMPLE_DAY - START_AUX).days * 288
    recorded = bars[index:index + last_tick, 2:]
    relative = np.abs(groups[:last_tick] - recorded) / np.maximum(recorded, 1)
    print(f"Actual trade audit: {len(rows):,} aggTrades, {last_tick} full 5-min bins, "
          f"max quote/buy-volume discrepancy {relative.max():.6%}.")
    if relative.max() > 0.001:
        raise ValueError("actual aggregate trades disagree with interval volumes")


def volume_clock(volume, signed, size):
    filled = balance = 0.0
    finished = []
    for total, net in zip(volume, signed):
        left = total
        while left > 1e-9:
            piece = min(left, size - filled)
            balance += piece * net / total
            filled += piece
            left -= piece
            if filled >= size - 1e-9:
                finished.append(abs(balance) / size)
                filled = balance = 0.0
    return finished


def micro_inputs(bars):
    opened, closed, volume, buy = bars.reshape(-1, 288, 4).transpose(2, 0, 1)
    net = 2 * buy - volume
    change = np.log(closed / opened)
    scaled = net / 1_000_000
    centered = scaled - scaled.mean(1, keepdims=True)
    kyle = (centered * change).sum(1) / (centered**2).sum(1)
    vpin = np.zeros(len(volume))
    for i in range(7, len(volume)):
        budget = volume[i-7:i].sum() / (7 * 48)
        buckets = volume_clock(volume[i], net[i], budget)
        vpin[i] = np.mean(buckets) if buckets else 0.0
    return np.column_stack((kyle, vpin, net.sum(1) / volume.sum(1)))


def breadth_inputs(closes):
    returns = np.zeros_like(closes)
    returns[1:] = np.diff(np.log(closes), axis=0)
    weekly = np.zeros_like(closes)
    weekly[7:] = np.log(closes[7:] / closes[:-7])
    out = np.column_stack((
        (returns > 0).mean(1), np.median(returns, axis=1), returns.std(1),
        (weekly > 0).mean(1), np.median(weekly, axis=1), weekly.std(1),
    ))
    padded = np.zeros((DAYS, out.shape[1]))
    padded[-len(out):] = out
    return padded


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=("fetch-micro", "micro", "fetch-breadth", "breadth"))
    name = parser.parse_args().name
    if name == "fetch-micro":
        fetch_zip("BTCUSDT", "5m")
        fetch_trade_prefix()
    elif name == "micro":
        bars = load_bars("BTCUSDT", "5m")
        verify_trades(bars)
        data = dataset(micro_inputs(bars))
        score("Microstructure", walk_forward(logistic, *data[:2]), data)
    elif name == "fetch-breadth":
        for pair in NEW_PAIRS:
            fetch_zip(pair, "1d", START_BREADTH)
    else:
        offset = (START_BREADTH - START_AUX).days
        closes = np.column_stack([
            load_bars(pair, "1d", START_BREADTH if pair in NEW_PAIRS else START_AUX)[-(DAYS - offset):, 1]
            for pair in ALL_PAIRS
        ])
        inputs = dataset(breadth_inputs(closes))
        reference = dataset()
        size = offset + 8 - 30
        data = (inputs[0][size:], inputs[1][size:], inputs[2][size:], inputs[3])
        base = (reference[0][size:], reference[1][size:], reference[2][size:], reference[3])
        score("Matched daily reference", walk_forward(logistic, *base[:2]), base)
        score("Cross-sectional breadth", walk_forward(logistic, *data[:2]), data)


if __name__ == "__main__":
    main()
