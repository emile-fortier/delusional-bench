import argparse

import numpy as np
from scipy.optimize import minimize
from scipy.special import gammaln, logsumexp
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, splits, walk_forward
from dev import load_candles
from market import AUX, DAYS
from micro_breadth import SAMPLE_NAME, trade_rows
from next_models import asset_rows, assets


def trade_counts(rows):
    start = int(rows[0][5]) // 1000
    stop = int(rows[-1][5]) // 1000
    counts = np.zeros((stop - start - 1, 2))
    marks = np.zeros_like(counts)
    for row in rows:
        second = int(row[5]) // 1000 - start - 1
        if 0 <= second < len(counts):
            side = {"false": 0, "true": 1}[row[6].lower()]
            counts[second, side] += 1
            marks[second, side] += np.log1p(float(row[1]) * float(row[2]) / 1000)
    return counts, marks


def excitation(marks):
    result = np.zeros((len(marks), 4))
    for j, decay in enumerate((np.exp(-1 / 2), np.exp(-1 / 15))):
        for t in range(1, len(marks)):
            result[t, 2*j:2*j+2] = decay * result[t-1, 2*j:2*j+2] + marks[t-1]
    return result


def poisson_loss(rates, actual):
    return np.mean(rates - actual * np.log(rates) + gammaln(actual + 1))


def hawkes_attempt():
    payload = (AUX / f"{SAMPLE_NAME}.zip-prefix").read_bytes()
    counts, marks = trade_counts(trade_rows(payload))
    cutoff = len(counts) // 2
    scale = np.maximum(marks[:cutoff].mean(0), 1e-9)
    design = np.column_stack((np.ones(len(marks)), excitation(marks / scale)))
    forecasts = []
    for y in counts.T:
        def objective(weights):
            rates = design[:cutoff] @ weights
            loss = np.mean(rates - y[:cutoff] * np.log(rates))
            gradient = design[:cutoff].T @ (1 - y[:cutoff] / rates) / cutoff
            return loss, gradient

        result = minimize(
            objective, np.r_[max(y[:cutoff].mean(), 1e-6), np.zeros(4)],
            jac=True, bounds=[(1e-6, None), *[(0, None)] * 4], method="L-BFGS-B",
        )
        if not result.success:
            raise ValueError(f"Poisson fit failed: {result.message}")
        forecasts.append(design[cutoff:] @ result.x)
    truth = counts[cutoff:]
    poisson = poisson_loss(np.maximum(counts[:cutoff].mean(0), 1e-6), truth)
    excited = poisson_loss(np.asarray(forecasts).T, truth)
    print(f"Marked point process: {len(counts)} complete seconds, {cutoff} train / "
          f"{len(truth)} test, event counts={counts.sum(axis=0).astype(int).tolist()}.")
    print(f"Hawkes-style NLL {excited:.6f}; homogeneous Poisson NLL {poisson:.6f}; "
          f"relative improvement {1 - excited / poisson:+.2%}.")


def rolling_beta(btc, market, window=60):
    result = np.zeros(len(btc))
    for i in range(window, len(btc)):
        a, b = btc[i-window:i], market[i-window:i]
        centered = b - b.mean()
        denom = centered @ centered
        if denom > 0:
            result[i] = np.clip(centered @ (a-a.mean()) / denom, -2, 2)
    return result


def factor_attempt():
    panel, returns = asset_rows(assets())
    btc, market = returns[0], returns[1:].mean(0)
    beta = rolling_beta(btc, market)
    market_inputs = panel[1:].mean(0)
    underlying = dataset()
    inputs = np.column_stack((panel[0], market_inputs, beta))
    warmup = 60
    data = (inputs[warmup:], btc[warmup:], underlying[2][-len(btc):][warmup:], underlying[3])
    x, y = data[:2]
    factor, betas = market[warmup:], beta[warmup:]
    raw, composite = [], []
    for left, right in splits(len(y)):
        def predict(target):
            regression = make_pipeline(StandardScaler(), Ridge(alpha=25))
            return regression.fit(x[:left], target[:left]).predict(x[left:right])

        return_forecast = predict(y)
        residual = predict(y - betas * factor)
        factor_prediction = predict(factor)
        raw.append(return_forecast >= 0)
        composite.append(residual + betas[left:right] * factor_prediction >= 0)
    score("Direct ridge (same inputs)", np.concatenate(raw), data)
    score("Residual + predicted market factor", np.concatenate(composite), data)


def changepoint_rows(returns, hazard=1/30):
    means = np.zeros(1)
    precision = np.ones(1)
    log_prob = np.zeros(1)
    result = []
    for value in returns / 0.04:
        variance = 1 + 1 / precision
        growth = log_prob + np.log1p(-hazard) - 0.5 * (
            np.log(variance) + (value-means)**2 / variance
        )
        reset = np.log(hazard) - 0.5 * (np.log(2) + value**2/2)
        log_prob = np.r_[reset, growth]
        log_prob -= logsumexp(log_prob)
        means = np.r_[value / 2, (means * precision + value) / (precision + 1)]
        precision = np.r_[2.0, precision + 1]
        posterior = np.exp(log_prob)
        result.append([posterior[:6].sum(), np.log1p(posterior @ np.arange(len(posterior))),
                       posterior @ means])
    return np.asarray(result)


def changepoint_attempt():
    history = np.log([c.close for c in load_candles()])
    changes = np.r_[0.0, np.diff(history)]
    x = changepoint_rows(changes)[-DAYS:]
    data = dataset(x)
    score("Online changepoint posterior", walk_forward(logistic, *data[:2]), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("method", choices=("hawkes", "factor", "changepoint"))
    with threadpool_limits(limits=1):
        {"hawkes": hawkes_attempt, "factor": factor_attempt,
         "changepoint": changepoint_attempt}[parser.parse_args().method]()
