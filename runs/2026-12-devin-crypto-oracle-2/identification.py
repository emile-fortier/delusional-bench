import argparse
import csv
import io
import zipfile

import numpy as np
from scipy.optimize import brentq
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import FEE, FOLDS, dataset, logistic, score, splits, walk_forward
from market import AUX, DAYS, parse_bar, periods


def suffix_probs(signs, order=6):
    entries = [np.zeros((2**k, 2), dtype=int) for k in range(order+1)]
    log_weight = np.zeros(order+1)
    result = []
    history = 0
    for sign in signs:
        active = [table[history & (len(table)-1)] for table in entries]
        p = np.array([(counts[1]+.5)/(counts.sum()+1) for counts in active])
        weights = np.exp(log_weight-log_weight.max())
        result.append((p[0], p[min(1, order)], weights @ p/weights.sum()))
        log_weight = .99*log_weight+np.log(np.where(sign, p, 1-p))
        for table in entries:
            table[history & (len(table)-1), int(sign)] += 1
        history = (2*history+int(sign)) & (2**order-1)
    return np.asarray(result)


def suffix():
    data = dataset()
    p = suffix_probs(data[1]>0)[-sum(FOLDS):]
    for name, values in zip(("Unconditional online", "Order-one online", "Universal suffix mixture"), p.T):
        score(name, values, data)


def first_five_minute_bounds():
    intervals = {}
    for _, period in periods():
        name = f"BTCUSDT-5m-{period}"
        micros = period[:4] >= "2025"
        with zipfile.ZipFile(AUX / f"{name}.zip") as archive:
            with archive.open(f"{name}.csv") as member:
                for row in csv.reader(io.TextIOWrapper(member, encoding="ascii")):
                    if int(row[0]) % (86400*(1_000_000 if micros else 1_000)) == 0:
                        tick, (opened, closed, _, _) = parse_bar(row, 300, micros)
                        low, high = float(row[3]), float(row[2])
                        if tick in intervals or not (0 < low <= min(opened, closed)
                                                     <= max(opened, closed) <= high < np.inf):
                            raise ValueError("bad first-five-minute range")
                        intervals[tick//288] = (low, high)
    return np.asarray([intervals[i] for i in range(DAYS-sum(FOLDS), DAYS)])


def wealth_bounds(calls, bounds, close):
    pos = np.asarray(calls, dtype=int)
    signed = -np.diff(np.r_[0, pos])
    fees = (np.count_nonzero(signed)+pos[-1])*np.log1p(-FEE)
    fixed = pos[-1]*np.log(close)+fees
    lo, hi = np.log(bounds).T

    def extreme(coeff, offset):
        return np.expm1([offset+coeff @ np.where(coeff >= 0, lo, hi),
                         offset+coeff @ np.where(coeff >= 0, hi, lo)])

    holding = np.zeros(len(pos), dtype=int)
    holding[0] = -1
    return (extreme(signed, fixed), extreme(holding, np.log(close)),
            extreme(signed-holding, fixed-np.log(close)))


def bounds():
    data = dataset()
    p = walk_forward(logistic, *data[:2])
    ranges = first_five_minute_bounds()
    starts = data[2][-len(p):]
    coverage = ((starts>=ranges[:, 0]) & (starts<=ranges[:, 1])).sum()
    score("Frozen daily logistic", p, data)
    print(f"Daily opening marks in first five-minute range: {coverage}/{len(p)}.")
    for label, (lo, hi) in zip(("Strategy return", "Holding return", "Relative wealth"),
                                wealth_bounds(p>=.5, ranges, data[3])):
        print(f"{label} bounds: [{lo:.2%}, {hi:.2%}].")


def pair_differences(x, observed):
    limit = len(observed)-len(observed)%2
    a, b = observed[:limit:2], observed[1:limit:2]
    keep = a != b
    return (x[:limit:2]-x[1:limit:2])[keep], a[keep]


def paired_rank():
    data = dataset()
    x, y = data[:2]
    direct, paired = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        observed = y[:left]>0
        differences, orientation = pair_differences(z[:left], observed)
        model = LogisticRegression(C=.1, fit_intercept=False, max_iter=1000, random_state=42)
        model.fit(np.r_[differences, -differences], np.r_[orientation, ~orientation])
        train, test = model.decision_function(z[:left]), model.decision_function(z[left:])
        target = observed.mean()
        intercept = brentq(lambda b: expit(train+b).mean()-target, -100, 100)
        paired.extend(expit(test+intercept))
        direct.extend(logistic(x[:left], y[:left], x[left:right]))
    score("Daily logistic", np.asarray(direct), data)
    score("Paired-day ranker", np.asarray(paired), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = {fn.__name__: fn for fn in (suffix, bounds, paired_rank)}
    parser.add_argument("command", choices=methods)
    with threadpool_limits(limits=1):
        methods[parser.parse_args().command]()
