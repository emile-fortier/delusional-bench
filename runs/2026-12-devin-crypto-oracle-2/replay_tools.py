import argparse
from datetime import timedelta

import numpy as np
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import FEE, FOLDS, dataset, logistic, score, splits, walk_forward
from dev import END
from market import load_bars

N = sum(FOLDS)


def fixed_point(x, digits):
    return np.rint(x*2**digits)/2**digits


def precision():
    data = dataset()
    x, y = data[:2]
    full, *rounded = [[] for _ in range(4)]
    bits = (2, 4, 8)
    for left, right in splits(len(y)):
        standardized = StandardScaler().fit(x[:left]).transform(x[:right])
        model = LogisticRegression(C=.1, max_iter=1000, random_state=42)
        model.fit(standardized[:left], y[:left]>0)
        z = standardized[left:]
        full.extend(model.predict_proba(z)[:, 1])
        for output, digits in zip(rounded, bits, strict=True):
            output.extend(expit(fixed_point(z, digits) @ fixed_point(model.coef_[0], digits)
                                + model.intercept_[0]))
    full = np.asarray(full)
    for label, p in zip(("Float reference", *(f"{k} fractional bits" for k in bits)),
                        (full, *map(np.asarray, rounded)), strict=True):
        score(label, p, data)
        flips = np.count_nonzero((full>=.5) != (p>=.5))
        print(f"{label}: Brier={brier_score_loss(y[-N:]>0, p):.6f}; changed calls={flips}.")


def latency_extremes(calls, grid, final):
    pos = np.asarray(calls, dtype=int)
    coeff = -np.diff(np.r_[0, pos])
    offset = (pos[-1]-1)*np.log(final)+(np.count_nonzero(coeff)+pos[-1])*np.log1p(-FEE)
    coeff[0] += 1
    contribution = coeff[:, None]*np.log(grid)
    shared = contribution.sum(0)
    return (np.expm1(offset+shared),
            np.expm1(offset+np.array([contribution.min(1).sum(), contribution.max(1).sum()])))


def latency():
    data = dataset()
    p = walk_forward(logistic, *data[:2])
    grid = load_bars("BTCUSDT", "5m").reshape(-1, 288, 4)[-N:, :12, 0]
    for label, result in zip(("Common-clock", "Independent-day"), latency_extremes(p>=.5, grid, data[3]), strict=True):
        print(f"{label} relative wealth: [{result.min():.2%}, {result.max():.2%}].")
        if label == "Common-clock":
            print(f"Common-clock extrema at minutes {5*result.argmin()} and {5*result.argmax()}.")


def weighted_cohorts(x, y, cohort, query):
    prediction, weights = [], []
    for group in (False, True):
        fit = cohort == group
        p = logistic(x[fit], y[fit], x[~fit])
        weights.append(max(1e-6, brier_score_loss(y[~fit]>0, p))**-2)
        prediction.append(logistic(x[fit], y[fit], query))
    return np.average(prediction, axis=0, weights=weights)


def cohort_transfer():
    data = dataset()
    x, y = data[:2]
    cohort = np.array([bool((END-timedelta(days=len(y)-i)).month%2) for i in range(len(y))])
    transfer = np.concatenate([weighted_cohorts(x[:left], y[:left], cohort[:left], x[left:right])
                               for left, right in splits(len(y))])
    score("Pooled daily logistic", walk_forward(logistic, x, y), data)
    score("Cross-cohort weighted logistic", transfer, data)


def evidence_tape(prob, correct_side):
    stakes = (2*np.asarray(prob)-1)[:, None]*np.array([.25, .5, 1.])
    outcomes = np.where(correct_side, 1., -1.)[:, None]
    return np.cumprod(1+stakes*outcomes, axis=0).mean(1)


def evidence():
    data = dataset()
    p = walk_forward(logistic, *data[:2])
    tape = evidence_tape(p, data[1][-N:]>0)
    print(f"Conditional fair-sign e-process: terminal e={tape[-1]:.6f}; "
          f"peak e={tape.max():.6f} on day {tape.argmax()+1}; crossed 20={bool(np.any(tape>=20))}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = {fn.__name__: fn for fn in (precision, latency, cohort_transfer, evidence)}
    parser.add_argument("command", choices=methods)
    with threadpool_limits(limits=1):
        methods[parser.parse_args().command]()
