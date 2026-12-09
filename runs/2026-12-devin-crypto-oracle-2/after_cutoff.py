import argparse

import numpy as np
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, splits, strategy
from ensemble_audit import N, fold_calibration, read_ledger
from fresh import normal_scores
from market import load_bars
from paths import spline_votes
from queue_next import state_rates
from reframes_more import volatility_scaling
from signal_trials import level_data, level_votes


def delayed():
    data, panels = read_ledger()
    level = level_data(data)
    forecasts = (fold_calibration(data[1], panels), level_votes(*level[:2], splits(len(level[1])))[1])
    bars = load_bars("BTCUSDT", "5m").reshape(-1, 288, 4)[-N:]
    final = data[3]
    for minute in (0, 5, 15, 60):
        marks = data[2][-N:] if minute == 0 else bars[:, minute//5, 0]
        e, l = [strategy(p >= .5, marks, final) for p in forecasts]
        print(f"Delay {minute} min: ensemble {e:+.2%}; robust level {l:+.2%}; holding {final/marks[0]-1:+.2%}.")


def purged():
    data, _ = read_ledger()
    level = level_data(data)
    x, y = level[:2]
    for gap in (1, 7):
        all_calls = [[], [], []]
        for left, right in splits(len(y)):
            a, b = x[:left-gap], x[left:right]
            values = np.r_[y[:left-gap], y[left:right]]
            joined = np.concatenate((a, b))
            boundary = [(len(a), len(joined))]
            forecasts = (*spline_votes(joined[:, :10], values, boundary),
                         level_votes(joined, values, boundary)[1])
            for calls, forecast in zip(all_calls, forecasts, strict=True):
                calls.extend(forecast)
        for name, calls in zip(("Rank-only", "Rank-spline", "Robust level"), all_calls, strict=True):
            score(f"{name}, {gap}d training purge", np.asarray(calls), level, 6)


def run_states(sign):
    current, streak = None, 0
    states = np.empty(len(sign), dtype=int)
    for i, value in enumerate(sign):
        streak = streak+1 if value == current else 1
        current = value
        states[i] = 3*int(value)+min(streak, 3)-1
    return states


def ordinal_age():
    data, _ = read_ledger()
    x, y = data[:2]
    sign = x[:, 0]>0
    state = run_states(sign)
    one, aged = [], []
    for left, right in splits(len(y)):
        truth = y[:left]>0
        base = (1+truth.sum())/(left+2)
        rates = state_rates(sign[:left], truth, np.arange(2), np.repeat(base, 2))
        one.extend(rates[sign[left:right].astype(int)])
        aged.extend(state_rates(state[:left], truth, state[left:right], np.repeat(rates, 3)))
    score("Prior-sign transition", np.asarray(one), data)
    score("Shrunk sign run age", np.asarray(aged), data)


def basis_residual():
    data, _ = read_ledger()
    x, y = data[:2]
    z = x[20:]
    relative = y[20:]/volatility_scaling(y)
    raw, boot = [], []
    for left, right in splits(len(z)):
        ridge = make_pipeline(StandardScaler(), Ridge(alpha=100)).fit(z[:left], relative[:left])
        fitted, predicted = ridge.predict(z[:left]), ridge.predict(z[left:right])
        residuals = np.sort(np.clip(relative[:left]-fitted, -4, 4))
        raw.extend(predicted >= 0)
        boot.extend(1-np.searchsorted(residuals, -predicted, side="right")/len(residuals))
    score("Scaled ridge sign", np.asarray(raw), data)
    score("Empirical residual distribution sign", np.asarray(boot), data)


def decorrelated():
    data, _ = read_ledger()
    x, y = data[:2]
    base, adjusted = [], []
    for left, right in splits(len(y)):
        z = normal_scores(x[:left], x[:right])
        cov = np.cov(z[:left], rowvar=False)
        eig, directions = np.linalg.eigh(.75*cov+.25*np.eye(z.shape[1]))
        white = (z @ directions)/np.sqrt(eig)
        base.extend(logistic(z[:left], y[:left], z[left:]))
        model = LogisticRegression(C=.1, max_iter=1000).fit(white[:left], y[:left]>0)
        adjusted.extend(model.predict_proba(white[left:])[:, 1])
    score("Standardized rank logistic", np.asarray(base), data)
    score("Regularized whitened rank logistic", np.asarray(adjusted), data)


def simplex_weights(probability, labels):
    n = probability.shape[1]
    uniform = np.full(n, 1/n)
    result = minimize(lambda w: np.mean((probability @ w-labels)**2)+.002*np.sum((w-uniform)**2),
                      uniform, method="SLSQP", bounds=[(0., 1.)]*n,
                      constraints=[{"type": "eq", "fun": lambda w: w.sum()-1}],
                      options={"ftol": 1e-12})
    if not result.success:
        raise ValueError(result.message)
    return result.x


def liquidity():
    bars = load_bars("BTCUSDT", "1h").reshape(-1, 3, 8, 4)
    o, c, volume, buy = bars.transpose(3, 0, 1, 2)
    aux = np.stack((np.log(c[:, :, -1]/o[:, :, 0]),
                    (2*buy-volume).sum(2)/volume.sum(2)), axis=2).reshape(-1, 6)
    data = dataset(aux)
    x, y = data[:2]

    def experts(left, right):
        return np.column_stack([logistic(x[:left, cols], y[:left], x[left:right, cols])
                                for cols in (np.r_[0:10, 10+2*j:12+2*j] for j in range(3))])

    equal, learned = [], []
    for left, right in splits(len(y)):
        inner = np.vstack([experts(i, i+60) for i in range(left-180, left, 60)])
        weights = simplex_weights(inner, y[left-180:left]>0)
        outer = experts(left, right)
        learned.extend(outer @ weights)
        equal.extend(outer.mean(1))
        print("Session simplex weights:", np.round(weights, 3))
    score("Equal session mixture", np.asarray(equal), data)
    score("Learned liquidity-session mixture", np.asarray(learned), data)


def serial_state():
    data, _ = read_ledger()
    x, y = data[:2]
    history = np.lib.stride_tricks.sliding_window_view(x[:, 0], 21)
    moment = (history[:, :-1]*history[:, 1:]).mean(1)
    payoff = (history**2).mean(1)
    serial = np.divide(moment, payoff, out=np.zeros_like(moment), where=payoff>0)
    x, y = x[20:], y[20:]
    baseline, enhanced = [], []
    for left, right in splits(len(y)):
        aug = np.column_stack((x, serial, serial*x[:, 0]))
        z = normal_scores(aug[:left], aug[:right])
        baseline.extend(logistic(z[:left, :10], y[:left], z[left:, :10]))
        enhanced.extend(logistic(z[:left], y[:left], z[left:]))
    score("Rank-only same warm-up", np.asarray(baseline), data)
    score("Rank with signed serial persistence", np.asarray(enhanced), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in
                (delayed, purged, ordinal_age, basis_residual, decorrelated, liquidity, serial_state)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
