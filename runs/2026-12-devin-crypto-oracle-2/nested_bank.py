from itertools import product

import numpy as np
from threadpoolctl import threadpool_limits

from campaign import FEE, score, splits
from engine import ALPHAS, INNER, LAG_SETS, PACKS, TRANSFORMS, engine_data, lagged, transform
from ensemble_audit import execution_returns

TARGETS = ("sign", "return", "signed-root", "tanh-scaled")
DESIGNS = tuple(product(PACKS, LAG_SETS, TRANSFORMS))
NAMES = tuple((*d, alpha, label) for d in DESIGNS for alpha in ALPHAS for label in TARGETS)


def target_columns(actual):
    scale = np.sqrt(np.mean(actual**2, axis=0)).clip(.005)
    return np.stack((np.where(actual > 0, 1., -1.), actual,
                     np.sign(actual)*np.sqrt(abs(actual)), np.tanh(actual/scale)), axis=2)


def ridge_sweep(training, testing, target, alphas):
    n = len(training)
    mean = training.mean(0)
    x = training-mean
    location = target.mean(0)
    eig, basis = np.linalg.eigh(x.T @ x/n)
    projected = (basis.T @ x.T) @ (target-location)/n
    query = (testing-mean) @ basis
    return (query @ (projected[None]/(eig[None, :, None]+np.asarray(alphas)[:, None, None]))
            + location)


def bank_calls(x, returns, left, right):
    start = max(max(lags) for lags in LAG_SETS)
    target = target_columns(returns[start:left]).reshape(left-start, -1)
    offset = left-start
    draws = returns.shape[1]
    calls = np.empty((len(NAMES), right-left, draws), dtype=bool)
    width = len(ALPHAS)*len(TARGETS)
    for j, (name, lags, method) in enumerate(DESIGNS):
        z = lagged(x[:right, PACKS[name]], lags)[start:]
        z = transform(z[:offset], z, method)
        p = ridge_sweep(z[:offset], z[offset:], target, ALPHAS)
        p = p.reshape(len(ALPHAS), right-left, draws, len(TARGETS)).transpose(0, 3, 1, 2)
        calls[j*width:(j+1)*width] = p.reshape(width, right-left, draws) >= 0
    return calls


def pick(inner_hits):
    # Any difference in the smallest fold dominates differences in total.
    return (inner_hits.min(0)*(3*INNER+1)+inner_hits.sum(0)).argmax(0)


def search_replay(x, returns):
    flags = returns > 0
    fixed_hits = np.zeros((len(NAMES), returns.shape[1]), dtype=np.int16)
    selected, observed_names = [], []
    simulations = np.arange(returns.shape[1])
    for left, right in splits(len(returns)):
        inner = []
        for begin in range(left-3*INNER, left, INNER):
            end = begin+INNER
            calls = bank_calls(x, returns, begin, end)
            inner.append(np.count_nonzero(calls == flags[None, begin:end], axis=1))
        del calls
        indices = pick(np.asarray(inner))
        outer = bank_calls(x, returns, left, right)
        fixed_hits += np.count_nonzero(outer == flags[None, left:right], axis=1).astype(np.int16)
        selected.append(outer[indices, :, simulations].T)
        observed_names.append(NAMES[indices[0]])
        del outer
        print(f"Completed outer fold {len(selected)}: selected {observed_names[-1]}.", flush=True)
    return fixed_hits, np.concatenate(selected), observed_names


def cyclic_paths(series, shifts):
    return np.asarray(series)[(np.arange(len(series))[:, None]-np.asarray(shifts)[None, :]) % len(series)]


def replay_null():
    data = engine_data()
    x, y = data[:2]
    if len(y) != len(x):
        raise ValueError("misaligned feature and return rows")
    rng = np.random.default_rng(146)
    shifts = np.r_[0, rng.choice(np.arange(1, len(y)), 199, replace=False)]
    returns = cyclic_paths(y, shifts)
    execution = cyclic_paths(execution_returns(data), shifts)
    fixed, selected, _ = search_replay(x, returns)
    labels, marks = returns[-len(selected):], execution[-len(selected):]
    transitions = np.count_nonzero(np.diff(np.pad(selected, ((1, 1), (0, 0))), axis=0), axis=0)
    results = (fixed.max(0), np.count_nonzero(selected == (labels > 0), axis=0),
               ((selected-1)*marks).sum(0)+transitions*np.log1p(-FEE))
    print(f"{len(NAMES)} candidates, 199 joint circular shifts, three full nested folds.")
    print(f"Retrospective winner: {NAMES[fixed[:, 0].argmax()]}.")
    score("Nested selected directions", selected[:, 0], data)
    for name, values in zip(("Fixed-bank maximum hits", "Nested hits", "Nested relative log wealth"),
                            results, strict=True):
        n = np.count_nonzero(values[1:] >= values[0])
        p = (n+1)/len(values)
        print(f"{name}: observed={values[0]:.6g}; {n}/199 null exceedances; "
              f"p={p:.4f}; family p={min(1, 3*p):.4f}.")


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        replay_null()
