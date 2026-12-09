import argparse

import numpy as np
from scipy.special import logit
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss
from threadpoolctl import threadpool_limits

from campaign import FOLDS, score, splits, strategy
from ensemble_audit import N, execution_returns, fold_calibration, log_tape, permuted_runs, read_ledger, run_template
from ensemble_followup import era_weights
from market import load_bars
from paths import spline_votes
from queue_next import state_rates

PLACEBO_DRAWS = 4999


def execution():
    data, _ = read_ledger()
    x, y, daily, final = data
    plain, spline = spline_votes(x, y, splits(len(y))) >= .5
    bars = load_bars("BTCUSDT", "5m").reshape(-1, 288, 4)[-N:]
    for label, marks in (("00:00", daily[-N:]), ("00:15", bars[:, 3, 0]),
                         ("01:00", bars[:, 12, 0]), ("04:00", bars[:, 48, 0])):
        print(f"{label} UTC: spline {strategy(spline, marks, final):+.2%}; "
              f"rank-only {strategy(plain, marks, final):+.2%}; holding {final/marks[0]-1:+.2%}.")


def timing_placebo():
    data, _ = read_ledger()
    x, y = data[:2]
    plain, spline = spline_votes(x, y, splits(len(y))) >= .5
    marks = execution_returns(data)[-N:]
    market_delta = (spline.astype(int)-plain) @ marks
    fee_delta = ((log_tape(spline, marks)[0]-log_tape(plain, marks)[0]).sum() - market_delta)
    print(f"Spline relative to rank-only: gross wealth factor {np.exp(market_delta):.4f}, "
          f"fee-savings factor {np.exp(fee_delta):.4f}, product {np.exp(market_delta+fee_delta):.4f}.")
    for label, position in (("Rank-only", plain), ("Rank-spline", spline)):
        templates = [run_template(group) for group in np.split(position, np.cumsum(FOLDS)[:-1])]
        rng = np.random.default_rng(826)
        observed = log_tape(position, marks)[0].sum()
        draws = np.asarray([log_tape(np.concatenate([permuted_runs(t, rng) for t in templates]), marks)[0].sum()
                            for _ in range(PLACEBO_DRAWS)])
        exceed = np.count_nonzero(draws >= observed)
        print(f"{label}: {position.sum()}/{N} long days; observed {np.expm1(observed):+.2%}; "
              f"matched median {np.expm1(np.median(draws)):+.2%}; {exceed}/{PLACEBO_DRAWS} exceedances; "
              f"adjusted p={min(1, 2*(1+exceed)/(PLACEBO_DRAWS+1)):.4f}.")


def dispersion():
    data, _ = read_ledger()
    x, y = data[:2]
    spread = np.lib.stride_tricks.sliding_window_view(x[:, 0], 7).std(1)
    candle = 2*(x[6:, 6]>0) + (x[6:, 5]>0)
    y = y[6:]
    raw, adjusted = [], []
    for left, right in splits(len(y)):
        truth = y[:left] > 0
        global_rate = (1+truth.sum())/(left+2)
        parents = state_rates(candle[:left], truth, np.arange(4), np.repeat(global_rate, 4))
        state = 2*candle[:right] + (spread[:right] > np.median(spread[:left]))
        raw.extend(parents[candle[left:right]])
        adjusted.extend(state_rates(state[:left], truth, state[left:], np.repeat(parents, 2)))
    score("One-day ordinal parent", np.asarray(raw), data)
    score("Weekly-dispersion ordinal states", np.asarray(adjusted), data)


def flow_design(raw, flow):
    centered = np.where(flow, .2, -.2)
    return np.column_stack((raw, centered, centered*raw))


def pooled():
    data, panels = read_ledger()
    x, y = data[:2]
    single, shared = [], []
    for left, right, inner, outer in panels:
        start = left-len(inner)
        train = logit(inner.mean(1).clip(.02, .98))
        test = logit(outer.mean(1).clip(.02, .98))
        weights = era_weights(len(inner), 90)
        weights /= weights.mean()
        pairs = ((train[:, None], test[:, None]),
                 (flow_design(train, x[start:left, 8]>0), flow_design(test, x[left:right, 8]>0)))
        for forecasts, (a, b) in zip((single, shared), pairs, strict=True):
            model = LogisticRegression(C=.5, max_iter=500).fit(a, y[start:left]>0, sample_weight=weights)
            forecasts.extend(model.predict_proba(b)[:, 1])
    forecasts = (("Frozen calibration", fold_calibration(y, panels)), ("Single decayed logit", single),
                 ("Pooled flow calibration", shared))
    for label, values in forecasts:
        score(label, np.asarray(values), data)
        print(f"{label} Brier={brier_score_loss(y[-N:]>0, values):.6f}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in (execution, timing_placebo, dispersion, pooled)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
