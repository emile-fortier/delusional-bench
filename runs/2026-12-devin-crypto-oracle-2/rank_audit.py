import argparse

import numpy as np
from threadpoolctl import threadpool_limits

from campaign import FOLDS, dataset, score, splits
from dev import load_candles
from ensemble_audit import N, execution_returns, log_tape, read_ledger
from fresh import rank_panels, rank_votes
from paths import REBUILT_DRAWS, rebuilt_rank_paths, spline_votes

PARTITIONS = ((182, 183), (73,)*5)


def fold_bounds(length, partition):
    if sum(partition) != N:
        raise ValueError("partition must retain all development targets")
    boundary = length-N+np.cumsum((0, *partition))
    return zip(boundary[:-1], boundary[1:], strict=True)


def folds():
    data, _ = read_ledger()
    x, y = data[:2]
    for partition in PARTITIONS:
        group = "/".join(map(str, partition))
        plain, spline = spline_votes(x, y, fold_bounds(len(y), partition))
        score(f"Rank-only {group}", plain, data, 2)
        score(f"Rank-spline {group}", spline, data, 2)


def lagged_data(data, days):
    x, y, opens, close = data
    if days < 1:
        raise ValueError("latency must be positive")
    return x[:-days], y[days:], opens[days:], close


def delays():
    data, _ = read_ledger()
    x, y = data[:2]
    score("Rank-spline unlagged", spline_votes(x, y, splits(len(y)))[1], data)
    for lag in (1, 2):
        delayed = lagged_data(data, lag)
        x, y = delayed[:2]
        plain, spline = spline_votes(x, y, splits(len(y)))
        score(f"Rank-only {lag}d stale", plain, delayed, 2)
        score(f"Rank-spline {lag}d stale", spline, delayed, 2)


def fees():
    data, _ = read_ledger()
    x, y = data[:2]
    plain, spline = spline_votes(x, y, splits(len(y))) >= .5
    marks = execution_returns(data)[-N:]
    hold = marks.sum()
    before, changes = log_tape(spline, marks, 0)
    break_even = -np.expm1((hold-before.sum())/changes) if changes else np.nan
    print(f"Spline long {spline.sum()}/{N} days, {changes} changes; "
          f"rank-only long {plain.sum()}/{N} days, {log_tape(plain, marks)[1]} changes.")
    print(f"Spline break-even fee versus holding: {10000*break_even:.1f} bps per change.")
    for bp in (0, 10, 25, 50, 100, 200):
        a, _ = log_tape(plain, marks, bp/10000)
        b, _ = log_tape(spline, marks, bp/10000)
        print(f"{bp:3d} bps: rank-spline {np.expm1(b.sum()):+.2%}; "
              f"rank-only {np.expm1(a.sum()):+.2%}; holding {np.expm1(hold):+.2%}.")
    tape, _ = log_tape(spline, marks)
    ends = np.cumsum((0, *FOLDS))
    for i, (left, right) in enumerate(zip(ends[:-1], ends[1:], strict=True), 1):
        print(f"Fold {i}: spline {np.expm1(tape[left:right].sum()):+.2%}; "
              f"holding {np.expm1(marks[left:right].sum()):+.2%}.")


def family_statistic(data):
    x, y = data[:2]
    rank = rank_votes(y, list(rank_panels(x)))
    spline = spline_votes(x, y, splits(len(y)))[1]
    positions = np.vstack((rank, spline)) >= .5
    market = execution_returns(data)[-N:]
    hits = (positions == (y[-N:] > 0)).sum(1)
    relative = np.array([log_tape(position, market)[0].sum() - market.sum() for position in positions])
    return int(hits.max()), float(relative.max())


def rebuilt():
    data = dataset()
    paths = rebuilt_rank_paths(data, load_candles())
    next(paths)
    hits, wealth = family_statistic(data)
    null = np.asarray([family_statistic(path) for path in paths])
    print(f"Observed maximum across three policies: {hits}/{N}; relative wealth {np.expm1(wealth):+.2%}.")
    for i, (label, observed) in enumerate((("Hit count", hits), ("Relative wealth", wealth))):
        exceed = np.count_nonzero(null[:, i] >= observed)
        print(f"{label} null exceedances {exceed}/{REBUILT_DRAWS}; "
              f"conditional family p={min(1, 2*(exceed+1)/(REBUILT_DRAWS+1)):.4f}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in (folds, delays, fees, rebuilt)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
