import argparse

import numpy as np
from scipy.optimize import minimize
from scipy.stats import norm, t
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, splits, strategy, walk_forward
from dev import load_candles
from ensemble_audit import N, read_ledger
from history import early_candles, historical_dataset
from market import load_bars
from queued import SPAN, windows
from reframes_more import volatility_scaling


def mask_flow(w):
    visible = np.ones(w.shape[1], dtype=bool)
    columns = w.shape[1] // SPAN
    visible[-columns-2:-columns] = False
    visible[-2:] = False
    return w[:, visible], w[:, ~visible]


def masked():
    data, _ = read_ledger()
    x, y = data[:2]
    results = []
    for left, right in splits(len(y)):
        scaler = StandardScaler().fit(x[:left])
        known, hidden = mask_flow(windows(scaler.transform(x[:right])))
        end = left-SPAN+1
        decoder = Ridge(alpha=100).fit(known[:end], hidden[:end])
        augmented = np.column_stack((x[SPAN-1:right], hidden-decoder.predict(known)))
        results.extend(logistic(augmented[:end], y[SPAN-1:left], augmented[end:]))
    score("Matched daily logistic", walk_forward(logistic, x[SPAN-1:], y[SPAN-1:]), data)
    score("Masked reconstruction residuals", np.asarray(results), data)


def volatility_era(ranges):
    starts = np.lib.stride_tricks.sliding_window_view(ranges, 120)
    earlier, recent = starts[:, :90], starts[:, 90:]
    direction = np.sign(recent.mean(1)-earlier.mean(1))
    large = np.abs(recent.mean(1)-earlier.mean(1)) > earlier.std(1)
    states = direction * large
    persistent = (states[2:] != 0) & (states[:-2] == states[2:]) & (states[1:-1] == states[2:])
    beginnings = persistent & ~np.r_[False, persistent[:-1] & (states[2:-1] == states[3:])]
    return np.flatnonzero(beginnings) + 121


def trigger():
    data = historical_dataset(early_candles()+load_candles())
    x, y = data[:2]
    result, history = [], []
    for left, right in splits(len(y)):
        triggers = volatility_era(x[:left-179, 4])
        start = int(triggers[-1]) if len(triggers) else 0
        history.append(left-start)
        result.extend(logistic(x[start:left], y[start:left], x[left:right]))
    score("Expanding long-history control", walk_forward(logistic, x, y), data)
    score("Volatility-triggered window", np.asarray(result), data)
    print(f"Training rows by fold: {history}.")


def split_t_cdf(z, left, right, degrees=6):
    return np.where(z < 0, 2*left/(left+right)*t.cdf(z/left, degrees),
                    (left-right+2*right*t.cdf(z/right, degrees))/(left+right))


def fit_split_t(residual):
    def objective(log_scales):
        left, right = np.exp(log_scales)
        scale = np.where(residual < 0, left, right)
        return len(residual)*np.log((left+right)/2)-t.logpdf(residual/scale, 6).sum()

    fit = minimize(objective, [0, 0], method="L-BFGS-B", bounds=[(-5, 5)]*2)
    if not fit.success:
        raise ValueError(f"two-piece Student-t fit failed: {fit.message}")
    return np.exp(fit.x)


def distributions():
    data = dataset()
    x, full = data[:2]
    y = full[20:] / volatility_scaling(full)
    x = x[20:]
    forecast = [[], [], []]
    scales = []
    for left, right in splits(len(y)):
        model = make_pipeline(StandardScaler(), Ridge(alpha=25)).fit(x[:left], y[:left])
        residual = y[:left] - model.predict(x[:left])
        threshold = -model.predict(x[left:right])
        low, high = fit_split_t(residual)
        scales.append(f"{low:.3f}/{high:.3f}")
        forecast[0].extend(norm.sf(threshold, scale=residual.std()))
        forecast[1].extend(1-np.searchsorted(np.sort(residual), threshold, side="right")/left)
        forecast[2].extend(1-split_t_cdf(threshold, low, high))
    for i, label in enumerate(("Gaussian residuals", "Empirical residuals", "Two-piece Student-t residuals")):
        score(label, np.asarray(forecast[i]), data, 2 if i else 1)
    print(f"Prior-fitted left/right Student-t scales: {', '.join(scales)}.")


def lag_target():
    data = dataset()
    x, y = data[:2]
    days = load_bars("BTCUSDT", "1h").reshape(-1, 24, 4)[-len(y):]
    entry = days[:, 1, 0]
    delayed = np.log(days[:, -1, 1]/entry)
    for label, target in (("Midnight-trained logistic", y), ("01:00 UTC-trained logistic", delayed)):
        calls = walk_forward(logistic, x, target)
        score(label, calls, data)
        net = strategy(calls >= .5, entry[-N:], data[-1])
        print(f"{label} delayed strategy: net={net:.2%}, hold={data[-1]/entry[-N]-1:.2%}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in (masked, trigger, distributions, lag_target)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
