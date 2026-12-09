import argparse
from itertools import combinations

import numpy as np
from scipy.special import expit, logit, xlogy
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import FEE, FOLDS, dataset, logistic, score, splits, walk_forward
from ensemble_audit import execution_returns, log_tape
from transport_objectives import adjacency_predictions

N = sum(FOLDS)


def revision_witness(a, b, target, strict):
    a, b, target = map(np.asarray, (a, b, target))
    leading = np.flatnonzero((a != b) & (a == target))
    trailing = np.count_nonzero((a != b) & (b == target))
    lead = len(leading)-trailing
    needed = max(0, (lead+1+int(strict))//2)
    return lead, (leading[:needed] if needed <= len(leading) else None)


def revisions():
    data = dataset()
    outcome = data[1][-N:]>0
    direct = walk_forward(logistic, *data[:2])
    forecasts = tuple(zip(("Daily logistic", "Unweighted neighbors", "Adjacency neighbors"),
                          (direct, *adjacency_predictions(data)), strict=True))
    for (name_a, a), (name_b, b) in combinations(forecasts, 2):
        first, second = a>=.5, b>=.5
        if (first == outcome).sum() < (second == outcome).sum():
            first, second, name_a, name_b = second, first, name_b, name_a
        gap, erase = revision_witness(first, second, outcome, False)
        _, flip = revision_witness(first, second, outcome, True)
        for witness, strict in ((erase, False), (flip, True)):
            if witness is not None:
                revised = outcome.copy()
                revised[witness] ^= True
                new = (first==revised).sum()-(second==revised).sum()
                assert new <= -int(strict)
        print(f"Revision: {name_a} over {name_b}; hit lead={gap}; "
              f"erase with {len(erase)}; reverse with {len(flip) if flip is not None else 'impossible'}.")


def markov_evidence(probability, signs, prior):
    counts = np.zeros((2, 2))
    alt = 0.
    out = []
    for pred, vote in zip(probability, signs, strict=True):
        counts[int(prior), int(vote)] += 1
        alt += np.log(pred if vote else 1-pred)
        rates = counts/np.maximum(1, counts.sum(1, keepdims=True))
        out.append(np.exp(alt-xlogy(counts, rates).sum()))
        prior = vote
    return np.asarray(out)


def persistence():
    data = dataset()
    y = data[1]>0
    p = walk_forward(logistic, *data[:2])
    tape = markov_evidence(p, y[-N:], y[-N-1])
    print(f"Composite Markov evidence: terminal={tape[-1]:.6f}; peak={tape.max():.6f} "
          f"at day {tape.argmax()+1}; crossed 20={bool(np.any(tape>=20))}.")


def prior_transport(history, forecast, base):
    scores = logit(np.clip(history, 1e-6, 1-1e-6))
    p = base
    for _ in range(40):
        p = np.clip(expit(scores-logit(base)+logit(p)).mean(), .1, .9)
    return expit(logit(np.clip(forecast, 1e-6, 1-1e-6))-logit(base)+logit(p))


def prior_shift():
    data = dataset()
    x, y = data[:2]
    direct, adjusted = [], []
    for left, right in splits(len(y)):
        base = (1+(y[:left]>0).sum())/(left+2)
        score_tape = logistic(x[:left], y[:left], x[left-60:right])
        direct.extend(score_tape[60:])
        for i, value in enumerate(score_tape[60:]):
            adjusted.append(prior_transport(score_tape[i:i+60], value, base))
    for name, result in (("Unadjusted probabilities", direct), ("Transported class prior", adjusted)):
        score(name, np.asarray(result), data)
        print(f"{name}: Brier={brier_score_loss(y[-N:]>0, result):.6f}.")


def odd_design(training, query):
    odd, even = (0, 1, 2, 3, 5, 6, 8, 9), (4, 7)
    denom = np.sqrt(np.mean(training[:, odd]**2, axis=0)).clip(1e-8)
    signed = (query[:, odd]/denom).clip(-5, 5)
    regime = ((query[:, even]-training[:, even].mean(0))/
              training[:, even].std(0).clip(1e-8)).clip(-5, 5)
    return np.column_stack((signed, (signed[:, :, None]*regime[:, None]).reshape(len(query), -1)))


def mirror():
    data = dataset()
    x, y = data[:2]
    out = []
    for left, right in splits(len(x)):
        design = odd_design(x[:left], x[:right])
        training = design[:left]
        signs = y[:left]>0
        model = LogisticRegression(C=.05, fit_intercept=False, max_iter=1000, random_state=42)
        model.fit(np.r_[training, -training], np.r_[signs, ~signs])
        out.extend(model.predict_proba(design[left:])[:, 1])
    score("Matched daily logistic", walk_forward(logistic, x, y), data)
    score("Mirror-constrained candle model", np.asarray(out), data)


def shapley_tape(reference, alternate, moves, fee):
    a, b = (np.pad(np.asarray(tape, dtype=int), 1) for tape in (reference, alternate))
    marks = (b[1:-1]-a[1:-1])*moves
    def edge(left, right):
        return abs(left-right)
    base, full = edge(a[:-1], a[1:]), edge(b[:-1], b[1:])
    only_left, only_right = edge(b[:-1], a[1:]), edge(a[:-1], b[1:])
    left = (only_left-base+full-only_right)/2
    right = (only_right-base+full-only_left)/2
    turnover = (left[1:]+right[:-1])*np.log1p(-fee)
    return marks, turnover


def attribution():
    data = dataset()
    a = walk_forward(logistic, *data[:2])>=.5
    b = adjacency_predictions(data)[1]>=.5
    moves = execution_returns(data)[-N:]
    marks, fees = shapley_tape(a, b, moves, FEE)
    relative = log_tape(b, moves)[0].sum()-log_tape(a, moves)[0].sum()
    total = marks+fees
    np.testing.assert_allclose(total.sum(), relative, atol=1e-12)
    top = np.sort(abs(total))[-5:].sum()/abs(total).sum()
    print(f"Shapley attribution: changed days={np.count_nonzero(a != b)}; log wealth difference={relative:+.6f}; "
          f"price moves={marks.sum():+.6f}; turnover={fees.sum():+.6f}.")
    print(f"Shapley concentration: five largest days={top:.2%} of absolute contributions.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = {fn.__name__: fn for fn in (revisions, persistence, prior_shift, mirror, attribution)}
    parser.add_argument("command", choices=methods)
    with threadpool_limits(limits=1):
        methods[parser.parse_args().command]()
