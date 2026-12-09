import argparse

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.metrics import brier_score_loss
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import logistic, score, splits, walk_forward
from combiner import EXPERTS
from dev import DAY, END, load_candles
from engine import circular_blocks
from ensemble_audit import N, execution_returns, fold_calibration, log_tape, read_ledger
from ensemble_followup import sign_rate_tape
from history import early_candles, historical_dataset

ERA_WINDOWS = (365, 730, None)
SPAN = 8


def weekdays(length):
    return np.asarray([(END - days*DAY).weekday() for days in range(length, 0, -1)])


def calendar():
    data, panels = read_ledger()
    true = data[1] > 0
    reference = fold_calibration(data[1], panels)
    prior = sign_rate_tape(true, weekdays(len(true)))[-N:, 1]
    for label, forecast in (("Frozen ensemble", reference), ("Calendar shrinkage", (reference+prior)/2)):
        score(label, forecast, data)
        print(f"{label} Brier={brier_score_loss(true[-N:], forecast):.6f}.")


def era_fit(x, y, left, right, window):
    start = max(0, left-window) if window is not None else 0
    return logistic(x[start:left], y[start:left], x[left:right])


def choose_era(x, y, left):
    offsets = range(left-270, left, 90)
    truth = y[left-270:left] > 0
    return min(ERA_WINDOWS, key=lambda w: brier_score_loss(
        truth, np.concatenate([era_fit(x, y, j, j+90, w) for j in offsets])))


def eras():
    data = historical_dataset(early_candles()+load_candles())
    x, y = data[:2]
    selected = []
    predictions = []
    for left, right in splits(len(y)):
        window = choose_era(x, y, left)
        selected.append(str(window or "expanding"))
        predictions.extend(era_fit(x, y, left, right, window))
    score("Expanding long history", walk_forward(logistic, x, y), data)
    score("Nested era selector", np.asarray(predictions), data)
    print(f"Prior-selected lengths: {', '.join(selected)} days (or expanding).")


def windows(x, span=SPAN):
    return np.lib.stride_tricks.sliding_window_view(x, span, axis=0).swapaxes(1, 2).reshape(
        len(x)-span+1, -1)


def next_window_pairs(w, span=SPAN):
    return w[:-span], w[span:]


def reconstruction_fit(x, y, left, right):
    scaler = StandardScaler().fit(x[:left])
    all_windows = windows(scaler.transform(x[:right]))
    historical = all_windows[:left-SPAN+1]
    source, future = next_window_pairs(historical)
    model = Ridge(alpha=100).fit(source, future)
    _, _, directions = np.linalg.svd(model.predict(source) - model.intercept_, full_matrices=False)
    latent = (model.predict(all_windows) - model.intercept_) @ directions[:4].T
    boundary = left-SPAN+1
    return logistic(latent[:boundary], y[SPAN-1:left], latent[boundary:])


def reconstruction():
    data, panels = read_ledger()
    x, y = data[:2]
    index = tuple(EXPERTS).index("tcn")
    score("Daily logistic", walk_forward(logistic, x, y), data)
    score("Supervised temporal CNN", np.concatenate([outer[:, index] for _, _, _, outer in panels]), data)
    score("Future-window encoder", np.concatenate([reconstruction_fit(x, y, left, right)
                                                   for left, right in splits(len(y))]), data)


def calendar_payoff():
    data, panels = read_ledger()
    y = data[1]
    days = weekdays(len(y))
    calendar = sign_rate_tape(y > 0, days)[-N:, 1]
    execution = execution_returns(data)[-N:]
    reference, _ = log_tape(calendar >= .5, execution)
    strategy, _ = log_tape(fold_calibration(y, panels) >= .5, execution)
    delta = strategy - reference
    sample = circular_blocks(N, 14, iterations=5000, seed=747)
    names = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "Total")
    for i, name in enumerate(names):
        contribution = delta if i == 7 else delta * (days[-N:] == i)
        draw = np.expm1(contribution[sample].sum(1))
        lo, hi = np.quantile(draw, [.025/8, 1-.025/8])
        print(f"{name}: relative wealth contribution {np.expm1(contribution.sum()):+.2%}, "
              f"family 95% CI [{lo:+.2%}, {hi:+.2%}].")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in (calendar, eras, reconstruction, calendar_payoff)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
