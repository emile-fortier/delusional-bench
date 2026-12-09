import argparse
from itertools import permutations

import numpy as np
from scipy.special import logsumexp
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, walk_forward
from dev import features, load_candles
from market import DAYS
from models import boosted

ORDER_PATTERNS = tuple(permutations(range(3)))


def entropy(window):
    subsequences = np.lib.stride_tricks.sliding_window_view(window, 3)
    order = np.argsort(subsequences, axis=1, kind="stable")
    counts = np.asarray([(order == pattern).all(1).sum() for pattern in ORDER_PATTERNS])
    p = counts[counts > 0] / len(order)
    return -(p * np.log(p)).sum() / np.log(len(ORDER_PATTERNS))


def spectral_inputs(returns):
    result = np.zeros((len(returns), 8))
    window = 32
    for i in range(window - 1, len(returns)):
        trailing = returns[i+1-window:i+1]
        power = np.abs(np.fft.rfft((trailing - trailing.mean()) * np.hanning(window)))**2
        totals = max(float(power[1:].sum()), 1e-15)
        result[i, :4] = [power[1:3].sum() / totals, power[3:7].sum() / totals,
                         power[7:].sum() / totals, entropy(trailing)]
        for j, half in enumerate((1, 2, 4, 8)):
            pieces = trailing.reshape(-1, 2, half).mean(2)
            result[i, 4+j] = np.sqrt(np.mean((pieces[:, 0] - pieces[:, 1])**2))
    return result


def spectral_attempt():
    history = np.log([c.close for c in load_candles()])
    observations = np.r_[0.0, np.diff(history)]
    data = dataset(spectral_inputs(observations)[-DAYS:])
    for label, cols in (("Spectral + permutation entropy", slice(10, 14)),
                        ("Haar wavelet energy", slice(14, 18))):
        subset = np.column_stack((data[0][:, :10], data[0][:, cols]))
        score(label, walk_forward(logistic, subset, data[1]), data, 2)


def emission(observations, mean, var):
    distances = (observations[:, None] - mean[None])**2 / var[None]
    return -0.5 * (distances + np.log(2 * np.pi * var)).sum(2)


def forward(observations, trans, mean, var):
    loglik = emission(observations, mean, var)
    transition = np.log(trans)
    alpha = np.empty_like(loglik)
    initial = np.log(np.r_[0.5, 0.5])
    alpha[0] = initial + loglik[0]
    alpha[0] -= logsumexp(alpha[0])
    for i in range(1, len(alpha)):
        alpha[i] = loglik[i] + logsumexp(alpha[i - 1, :, None] + transition, axis=0)
        alpha[i] -= logsumexp(alpha[i])
    return alpha, loglik


def fit_hmm(x):
    grouped = x[:, 1] >= np.median(x[:, 1])
    mean = np.stack([x[grouped == group].mean(0) for group in (False, True)])
    var = np.stack([x[grouped == group].var(0) + 0.1 for group in (False, True)])
    trans = np.array([[0.94, 0.06], [0.06, 0.94]])
    for _ in range(12):
        alpha, loglik = forward(x, trans, mean, var)
        transition = np.log(trans)
        beta = np.zeros_like(alpha)
        for i in range(len(beta) - 2, -1, -1):
            beta[i] = logsumexp(transition + loglik[i+1] + beta[i+1], axis=1)
            beta[i] -= logsumexp(beta[i])
        weighted = alpha + beta
        probability = np.exp(weighted - logsumexp(weighted, axis=1, keepdims=True))
        pairs = alpha[:-1, :, None] + transition + (loglik[1:] + beta[1:])[:, None, :]
        counts = np.exp(pairs - logsumexp(pairs, axis=(1, 2), keepdims=True)).sum(0) + 0.5
        trans = counts / counts.sum(1, keepdims=True)
        denominator = probability.sum(0)[:, None]
        mean = probability.T @ x / denominator
        var = np.einsum("nk,nkd->kd", probability, (x[:, None] - mean)**2) / denominator
        var = np.maximum(var, 0.08)
    return trans, mean, var


def hmm_direction(x, returns, days):
    all_days = np.concatenate((x, days))
    observations = np.column_stack((all_days[:, 0], np.log(np.maximum(all_days[:, 4], 1e-9))))
    scaled = StandardScaler().fit(observations[:len(x)]).transform(observations)
    state = np.exp(forward(scaled, *fit_hmm(scaled[:len(x)]))[0])
    train = state[:len(x)]
    pooled = np.mean(returns > 0)
    up = (train.T @ (returns > 0) + 20 * pooled) / (train.sum(0) + 20)
    return 0.5 * (state[len(x):] @ up + logistic(x, returns, days))


def reliability_inputs(x, first, second):
    return np.column_stack((x[:, 0], x[:, 4], x[:, 7],
                            np.abs(first - 0.5), np.abs(second - 0.5), first - second))


def routed(x, r, days):
    inner_design, outcome = [], []
    for left in (len(x)-210, len(x)-140, len(x)-70):
        window = x[left:left+70]
        a = logistic(x[:left], r[:left], window)
        b = boosted(x[:left], r[:left], window)
        disagree = (a >= 0.5) != (b >= 0.5)
        inner_design.append(reliability_inputs(window, a, b)[disagree])
        outcome.append(np.where((b[disagree] >= 0.5) == (r[left:left+70][disagree] > 0), 1, -1))
    first, second = logistic(x, r, days), boosted(x, r, days)
    y = np.concatenate(outcome)
    if not len(y) or np.unique(y).size < 2:
        return first
    switch = logistic(np.concatenate(inner_design), y, reliability_inputs(days, first, second)) >= 0.55
    return np.where(switch, second, first)


def analog(x, labels, queries, count):
    history = x[:-7]
    standard = StandardScaler().fit(history)
    train, test = standard.transform(history), standard.transform(queries)
    d2 = ((test[:, None, :] - train)**2).mean(2)
    neighbor = np.argpartition(d2, count - 1, axis=1)[:, :count]
    weight = 1 / np.maximum(np.sqrt(np.take_along_axis(d2, neighbor, axis=1)), 0.1)
    return (weight * (labels[neighbor] > 0)).sum(1) / weight.sum(1)


def analog_attempt():
    candles = load_candles()
    x = np.asarray([features(candles, i-1, True) for i in range(31, len(candles))])
    close = np.asarray([c.close for c in candles])
    y = np.log(close[31:] / close[30:-1])
    data = (x, y, np.asarray([c.open for c in candles[31:]]), close[-1])
    for count in (15, 45, 125):
        calls = walk_forward(lambda a, b, c: analog(a, b, c, count), x, y)
        score(f"Analog k={count}", calls, data, 3)


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("method", choices=("spectral", "hmm", "route", "analog"))
    name = parser.parse_args().method
    with threadpool_limits(limits=1):
        if name in ("spectral", "analog"):
            (spectral_attempt if name == "spectral" else analog_attempt)()
        else:
            data = dataset()
            fit = hmm_direction if name == "hmm" else routed
            score("Filtered HMM mixture" if name == "hmm" else "Predictability router",
                  walk_forward(fit, *data[:2]), data)


if __name__ == "__main__":
    run()
