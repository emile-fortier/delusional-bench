import argparse
from dataclasses import replace

import numpy as np
from scipy.stats import rankdata
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import FOLDS, dataset, logistic, score, splits, walk_forward
from dev import START, features, load_candles
from evidence import rule_matrices, surrogate_signs
from market import START_AUX, load_bars
from next_models import asset_rows, assets


def bands(probabilities, width):
    closing = []
    long = False
    for chance in probabilities:
        if chance >= 0.5 + width:
            long = True
        elif chance < 0.5 - width:
            long = False
        closing.append(long)
    return np.asarray(closing)


def hysteresis():
    data = dataset()
    p = walk_forward(logistic, *data[:2])
    score("Daily logistic", p, data)
    for width in (0.02, 0.05):
        score(f"Probability hysteresis width={width}", bands(p, width), data, 2)


def reflected_candles(candles, flips):
    rebuilt = [candles[0]]
    for i, (c, flipped) in enumerate(zip(candles[1:], flips, strict=True)):
        previous = candles[i].close
        anchor = rebuilt[-1].close
        if flipped:
            transformed = [anchor * previous / price for price in (c.open, c.low, c.high, c.close)]
        else:
            transformed = [anchor * price / previous for price in (c.open, c.high, c.low, c.close)]
        rebuilt.append(replace(c, open=transformed[0], high=transformed[1], low=transformed[2],
                               close=transformed[3], taker_buy_quote=(
                                   c.quote_volume - c.taker_buy_quote if flipped else c.taker_buy_quote)))
    return rebuilt


def sweep_statistic(x, y):
    fixed = nested = 0
    for left, right in splits(len(y)):
        matrix = rule_matrices(x, left, right) > 0
        inner = (matrix[:, :260] == (y[left-260:left] > 0)).sum(1)
        outer = (matrix[:, 260:] == (y[left:right] > 0)).sum(1)
        fixed += outer
        nested += outer[inner.argmax()]
    return int(fixed.max()), int(nested)


def rebuilt_null():
    candles = load_candles()
    observed = np.diff(np.log([c.close for c in candles]))
    signs = surrogate_signs(observed, count=199)
    index = (START_AUX - START).days + 30
    output = []
    for k, row in enumerate(signs):
        changed = reflected_candles(candles, row != signs[0]) if k else candles
        x = np.asarray([features(changed, i-1, True) for i in range(index, len(changed))])
        y = row[index-1:] * np.abs(observed[index-1:])
        output.append(sweep_statistic(x, y))
    for label, results in zip(("Rebuilt retrospective max", "Rebuilt nested"), np.asarray(output).T):
        exceed = int((results[1:] >= results[0]).sum())
        print(f"{label}: {results[0]}/{sum(FOLDS)}, null 95%={np.quantile(results[1:], .95):.1f}, "
              f"exceedances={exceed}/199, family p={min(1, 2*(1+exceed)/200):.4f}.")


def volatility_scaling(returns):
    daily = np.lib.stride_tricks.sliding_window_view(returns, 20)
    return np.maximum(np.sqrt((daily[:-1]**2).mean(1)), 0.005)


def scaled():
    data = dataset()
    x, y = data[:2]
    x, target = x[20:], y[20:]
    scale = volatility_scaling(y)
    for label, training in (("Unscaled ridge return", target), ("Volatility-scaled ridge return", target/scale)):
        def fit(sample, values, test):
            return make_pipeline(StandardScaler(), Ridge(alpha=25)).fit(sample, values).predict(test) >= 0

        score(label, walk_forward(fit, x, training), data)


def jump_rows(hourly):
    opened, closed = hourly[:, :2].reshape(-1, 24, 2).transpose(2, 0, 1)
    r = np.log(closed / opened)
    variance = (r**2).sum(1)
    bipower = np.pi/2 * 24/23 * (np.abs(r[:, 1:]) * np.abs(r[:, :-1])).sum(1)
    jump = np.maximum(variance-bipower, 0)
    side = np.sign(r[np.arange(len(r)), np.abs(r).argmax(1)])
    return np.column_stack((np.log1p(1e4*variance), np.log1p(1e4*bipower),
                            side * jump / np.maximum(variance, 1e-12)))


def jumps():
    data = dataset(jump_rows(load_bars("BTCUSDT", "1h")))
    score("Bipower and signed jump share", walk_forward(logistic, *data[:2]), data)


def rank_drift(returns):
    ranks = rankdata(returns, axis=0)
    current = ranks[:, 4:-1]
    movements = current - ranks[:, :-5]
    dispersion = np.abs(movements[1:]).mean(0)
    return np.column_stack((current[0], movements[0], dispersion, dispersion * returns[0, 4:-1]))


def rank_reversal():
    panel, returns = asset_rows(assets())
    base = dataset()
    x, y = panel[0, 5:], returns[0, 5:]
    data = (x, y, base[2][-len(y):], base[3])
    score("Matched BTC-only logit", walk_forward(logistic, *data[:2]), data)
    combined = np.column_stack((x, rank_drift(returns)))
    score("Cross-asset rank drift and reversal", walk_forward(logistic, combined, y), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in (hysteresis, rebuilt_null, scaled, jumps, rank_reversal)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
