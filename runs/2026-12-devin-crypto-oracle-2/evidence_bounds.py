import argparse

import numpy as np
from scipy.stats import betabinom, binom
from threadpoolctl import threadpool_limits

from campaign import FEE, FOLDS, dataset, logistic, score, splits, tail, walk_forward
from dev import DAY, END, WINDOWS
from transport_objectives import adjacency_predictions

N = sum(FOLDS)


def gap_bounds(a, b, positive=None):
    plus = np.count_nonzero(a & ~b)
    minus = np.count_nonzero(~a & b)
    if positive is None:
        return -(plus+minus), plus+minus
    neutral = len(a)-plus-minus

    def upper(first, last):
        return last-first+2*(min(first, positive)-max(0, positive-first-neutral))

    return -upper(minus, plus), upper(plus, minus)


def masked_ranking():
    data = dataset()
    x, y = data[:2]
    labels = y[-N:]>0
    a = adjacency_predictions(data)[1]>=.5
    b = walk_forward(logistic, x, y)>=.5
    partial, counted = [], []
    for left, right in splits(len(y)):
        start = left-(len(y)-N)
        end = start+right-left
        hidden = np.argsort(-x[left:right, len(WINDOWS)], kind="stable")[:int(np.ceil(.1*(right-left)))]
        kept = np.ones(right-left, dtype=bool)
        kept[hidden] = False
        af, bf, yf = a[start:end], b[start:end], labels[start:end]
        known = np.count_nonzero(af[kept]==yf[kept])-np.count_nonzero(bf[kept]==yf[kept])
        partial.append(known+np.array(gap_bounds(af[hidden], bf[hidden])))
        counted.append(known+np.array(gap_bounds(af[hidden], bf[hidden], yf[hidden].sum())))
    observed = np.count_nonzero(a==labels)-np.count_nonzero(b==labels)
    print(f"Adjacency minus logistic: observed {observed:+d} hits; "
          f"unrestricted mask {tuple(map(int, np.sum(partial, axis=0)))}; "
          f"known masked totals {tuple(map(int, np.sum(counted, axis=0)))}.")


def block_distribution(n, p, rho):
    if rho == 0:
        return binom.pmf(np.arange(n+1), n, p)
    strength = 1/rho-1
    pmf = np.ones(1)
    for start in range(0, n, 7):
        size = min(n-start, 7)
        pmf = np.convolve(pmf, betabinom.pmf(np.arange(size+1), size, p*strength, (1-p)*strength))
    return pmf


def power():
    threshold = next(k for k in range(N+1) if 5*k>=3*N and tail(k, N)<.00025)
    print(f"Shot-2 directional threshold: {threshold}/{N}; null tail={tail(threshold, N):.8f}.")
    for p in (.55, .60, .65):
        results = [block_distribution(N, p, rho)[threshold:].sum() for rho in (0., .10)]
        print(f"True hit rate {p:.0%}: independent power={results[0]:.4%}; weekly-block power={results[1]:.4%}.")


def exposure_terms(position, opens, close):
    next_marks = np.r_[opens[1:], close]
    gross = np.log1p(position*(next_marks/opens-1))
    turnover = abs(np.diff(np.r_[0., position, 0.]))
    costs = np.log1p(-FEE*turnover[:-1])
    costs[-1] += np.log1p(-FEE*turnover[-1])
    return gross, costs, turnover.sum()


def confidence_exposure():
    data = dataset()
    prob = walk_forward(logistic, *data[:2])
    binary = (prob>=.5).astype(float)
    fractional = (2*prob-1).clip(0., 1.)
    opens, close = data[2][-N:], data[3]
    g, c, t = exposure_terms(fractional, opens, close)
    bg, bc, bt = exposure_terms(binary, opens, close)
    score("Prompt long/flat logistic", prob, data)
    print(f"Fractional net={np.expm1((g+c).sum()):+.2%}; holding={close/opens[0]-1:+.2%}; "
          f"mean exposure {fractional.mean():.2%} vs {binary.mean():.2%}; turnover {t:.3f} vs {bt:.3f}.")
    print(f"Fractional minus long/flat log wealth: {(g+c-bg-bc).sum():+.6f}; "
          f"gross exposure contribution={(g-bg).sum():+.6f}; turnover contribution={(c-bc).sum():+.6f}.")
    months = np.array([(END-(N-i)*DAY).isoformat()[:7] for i in range(N)])
    for month in np.unique(months):
        rows = months==month
        print(f"{month}: fractional {np.expm1((g+c)[rows].sum()):+.2%}; "
              f"long/flat {np.expm1((bg+bc)[rows].sum()):+.2%}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = {fn.__name__: fn for fn in (masked_ranking, power, confidence_exposure)}
    parser.add_argument("command", choices=methods)
    with threadpool_limits(limits=1):
        methods[parser.parse_args().command]()
