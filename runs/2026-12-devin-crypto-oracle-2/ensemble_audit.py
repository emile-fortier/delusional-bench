import argparse

import numpy as np
from threadpoolctl import threadpool_limits

from campaign import FEE, FOLDS, score, splits
from combiner import (EXPERTS, INNER, LEDGER, calibrated, expert_matrix, logistic_meta, meta_inputs,
                      prediction_sets, stacked)
from engine import circular_blocks, engine_data

N = sum(FOLDS)
NULL_DRAWS = 199


def read_ledger():
    with np.load(LEDGER, allow_pickle=False) as store:
        data = tuple(store[k] for k in ("x", "y", "opens", "final"))
        panels = [(left, right, store[f"inner{i}"], store[f"outer{i}"])
                  for i, (left, right) in enumerate(splits(len(data[1])))]
    return data, panels


def fold_calibration(y, panels, columns=slice(None)):
    return np.concatenate([calibrated(inner[:, columns], y[left-len(inner):left] > 0, outer[:, columns])
                           for left, _, inner, outer in panels])


def log_tape(position, execution, fee=FEE):
    position = np.asarray(position, dtype=bool)
    changes = np.diff(np.r_[False, position, False]).astype(int)
    debits = changes[:-1].copy()
    debits[-1] += changes[-1]
    return position * execution + debits * np.log1p(-fee), int(changes.sum())


def execution_returns(data):
    _, _, opens, final = data
    return np.log(np.r_[opens[1:], final] / opens)


def plain(panels):
    return np.concatenate([outer.mean(1) for _, _, _, outer in panels])


def bootstrap():
    data, panels = read_ledger()
    execution = execution_returns(data)[-N:]
    strategy, _ = log_tape(fold_calibration(data[1], panels) >= .5, execution)
    average, _ = log_tape(plain(panels) >= .5, execution)
    for days in (7, 14, 28):
        sample = circular_blocks(N, days, iterations=5000, seed=203)
        for name, reference in (("holding", execution), ("equal weights", average)):
            delta = strategy - reference
            original = delta.sum()
            lo, hi = np.quantile(delta[sample].sum(1), [.025/6, 1-.025/6])
            print(f"{days:2d}d vs {name}: relative wealth {np.expm1(original):+.2%}, "
                  f"family 95% CI [{np.expm1(lo):+.2%}, {np.expm1(hi):+.2%}].")


def alternate_panels(x, y, sizes):
    if sum(sizes) != N:
        raise ValueError("alternate splits must preserve the development targets")
    left = len(y) - sum(sizes)
    for size in sizes:
        start = left - 3*INNER
        inner = np.vstack([expert_matrix(x, y, j, j+INNER, EXPERTS)
                           for j in range(start, left, INNER)])
        yield left, left+size, inner, expert_matrix(x, y, left, left+size, EXPERTS)
        left += size


def partitions():
    data = engine_data()
    for sizes in ((73,)*5, (182, 183)):
        panels = list(alternate_panels(*data[:2], sizes))
        label = "/".join(map(str, sizes))
        score(f"Calibrated folds {label}", fold_calibration(data[1], panels), data, 2)
        score(f"Equal-weight folds {label}", plain(panels), data)


def fees():
    data, panels = read_ledger()
    execution = execution_returns(data)[-N:]
    position = fold_calibration(data[1], panels) >= .5
    equal = plain(panels) >= .5
    before, trades = log_tape(position, execution, 0)
    excess = before.sum() - execution.sum()
    breakeven = -np.expm1(-excess/trades) if trades else np.nan
    _, equal_trades = log_tape(equal, execution)
    print(f"Calibrated long {position.sum()}/{N} days, {trades} position changes; equal weights long "
          f"{equal.sum()}/{N} days, {equal_trades} changes.")
    print(f"Calibrated break-even fee versus holding: {10000*breakeven:.1f} bps per change.")
    for bp in (0, 10, 25, 50, 100, 200):
        a, _ = log_tape(position, execution, bp/10000)
        b, _ = log_tape(equal, execution, bp/10000)
        print(f"{bp:3d} bps: calibrated {np.expm1(a.sum()):+.2%}; "
              f"equal weights {np.expm1(b.sum()):+.2%}; holding {np.expm1(execution.sum()):+.2%}.")
    tape, _ = log_tape(position, execution)
    end = np.cumsum((0, *FOLDS))
    for i, (start, stop) in enumerate(zip(end[:-1], end[1:], strict=True), 1):
        print(f"Fold {i}: calibrated {np.expm1(tape[start:stop].sum()):+.2%}; "
              f"holding {np.expm1(execution[start:stop].sum()):+.2%}.")


def choices(x, labels, panels):
    output = [[] for _ in range(5)]
    for left, right, inner, outer in panels:
        y = labels[left-len(inner):left] > 0
        average = outer.mean(1)
        sets = prediction_sets(inner.mean(1), y, average)
        correctness = (inner[:, 0] >= .5) == y
        reliability = logistic_meta(meta_inputs(inner, x[left-len(inner):left]), correctness,
                                    meta_inputs(outer, x[left:right]), .1)
        proposals = (average >= .5, calibrated(inner, y, outer) >= .5,
                     np.where(sets.sum(1)==1, sets[:, 1], average >= .5),
                     (outer[:, 0] >= .5) ^ (reliability < .45),
                     stacked(inner, y, outer)[0] >= .5)
        for tape, new in zip(output, proposals, strict=True):
            tape.extend(new)
    return np.asarray(output)


def null():
    data, panels = read_ledger()
    x, y = data[:2]
    execution = execution_returns(data)
    rng = np.random.default_rng(2017)
    shifts = rng.choice(np.arange(90, len(y)-89), size=NULL_DRAWS, replace=False)
    results = []
    for shift in np.r_[0, shifts]:
        sign_series = np.roll(y, shift)
        market = np.roll(execution, shift)[-N:]
        calls = choices(x, sign_series, panels)
        max_hits = (calls == (sign_series[-N:] > 0)).sum(1).max()
        max_excess = max(log_tape(tape, market)[0].sum() - market.sum() for tape in calls)
        results.append((max_hits, max_excess))
    hit_column, excess_column = np.asarray(results).T
    print(f"Max of five policies: {int(hit_column[0])}/{N}; "
          f"relative wealth maximum {np.expm1(excess_column[0]):+.2%}.")
    for label, values in (("Accuracy", hit_column), ("Relative wealth", excess_column)):
        exceed = int(np.count_nonzero(values[1:] >= values[0]))
        print(f"{label} null exceedances {exceed}/{NULL_DRAWS}; "
              f"family p={min(1, 2*(1+exceed)/(NULL_DRAWS+1)):.4f}.")


def run_template(position):
    position = np.asarray(position, dtype=bool)
    boundaries = np.r_[0, np.flatnonzero(np.diff(position))+1, len(position)]
    return position[boundaries[:-1]], np.diff(boundaries)


def permuted_runs(template, rng):
    states, original = template
    lengths = original.copy()
    for state in (False, True):
        subset = states == state
        lengths[subset] = rng.permutation(original[subset])
    return np.repeat(states, lengths)


def placebo():
    data, panels = read_ledger()
    execution = execution_returns(data)[-N:]
    position = fold_calibration(data[1], panels) >= .5
    templates = [run_template(block) for block in np.split(position, np.cumsum(FOLDS)[:-1])]
    rng = np.random.default_rng(77139)
    observed = log_tape(position, execution)[0].sum()
    draws = np.asarray([log_tape(np.concatenate([permuted_runs(t, rng) for t in templates]), execution)[0].sum()
                        for _ in range(4999)])
    exceed = np.count_nonzero(draws >= observed)
    lo, median, hi = np.expm1(np.quantile(draws, [.025, .5, .975]))
    print(f"Calibrated net {np.expm1(observed):+.2%}; matched placebo median {median:+.2%}, "
          f"95% range [{lo:+.2%}, {hi:+.2%}].")
    print(f"Matched timing null: {exceed}/4999 exceedances, p={(exceed+1)/5000:.4f}.")


def delay():
    data = engine_data()
    lagged = (data[0][:-1], data[1][1:], data[2][1:], data[3])
    panels = list(alternate_panels(*lagged[:2], FOLDS))
    reference, original_panels = read_ledger()
    if not np.array_equal(lagged[1][-N:], reference[1][-N:]):
        raise ValueError("development labels do not align")
    score("Original timing calibration", fold_calibration(reference[1], original_panels), reference)
    score("One-day stale calibration", fold_calibration(lagged[1], panels), lagged)
    score("One-day stale equal weights", plain(panels), lagged)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in (bootstrap, partitions, fees, null, placebo, delay)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
