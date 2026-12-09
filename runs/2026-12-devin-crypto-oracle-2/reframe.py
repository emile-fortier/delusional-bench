import argparse
import numpy as np

from campaign import dataset, logistic, score, splits, walk_forward
from har import har_rows
from market import load_bars


def realized_variance(hourly):
    return (np.log(hourly[:, 1] / hourly[:, 0]).reshape(-1, 24)**2).sum(1)


def regime_model(x, target, days):
    threshold = np.median(x[:, -1])
    high = x[:, -1] >= threshold
    high_days = days[:, -1] >= threshold
    probabilities = logistic(x[:, :-1], target, days[:, :-1])
    for regime in (False, True):
        training = high == regime
        testing = high_days == regime
        if testing.any():
            conditional = logistic(x[training, :-1], target[training], days[testing, :-1])
            probabilities[testing] = (probabilities[testing] + conditional) / 2
    return probabilities


def horizon_training(returns, left, horizon):
    end = left - horizon + 1
    if end <= 0:
        raise ValueError("horizon leaves no complete training targets")
    sums = np.r_[0.0, np.cumsum(returns[:left])]
    return sums[horizon:] - sums[:-horizon]


def horizon_forecasts(data, horizons=(1, 3, 7)):
    x, y = data[:2]
    results = []
    for left, right in splits(len(y)):
        probabilities = []
        for h in horizons:
            target = horizon_training(y, left, h)
            probabilities.append(logistic(x[:len(target)], target, x[left:right]))
        results.append(np.average(probabilities, axis=0, weights=(0.5, 0.3, 0.2)))
    return np.concatenate(results)


def alignment_features(hourly, lag):
    daily = hourly.reshape(-1, 24, 4)
    inputs = np.zeros((len(daily), 5))
    p = 24 - lag
    recent = hourly[len(hourly) - (len(daily) - 1)*24 - lag:-lag]
    shifted = recent.reshape(-1, 24, 4)
    opened, closed, volume, buy = shifted.transpose(2, 0, 1)
    bridge = daily[1:, p:, :]
    inputs[1:] = np.column_stack((
        np.log(closed[:, -1] / opened[:, 0]),
        np.sqrt((np.log(closed / opened)**2).sum(1)),
        (2 * buy.sum(1) - volume.sum(1)) / volume.sum(1),
        np.log(bridge[:, -1, 1] / bridge[:, 0, 0]),
        bridge[:, :, 2].sum(1) / (volume.sum(1) + bridge[:, :, 2].sum(1)),
    ))
    return inputs


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=("regime", "horizons", "alignment"))
    name = parser.parse_args().name
    if name == "horizons":
        data = dataset()
        score("Multi-horizon", horizon_forecasts(data), data)
        return
    hourly = load_bars("BTCUSDT", "1h")
    if name == "regime":
        inputs = har_rows(realized_variance(hourly))[:, 1:2]
        data = dataset(inputs)
        score("Volatility regime", walk_forward(regime_model, *data[:2]), data)
    else:
        for lag in (8, 16):
            data = dataset(alignment_features(hourly, lag))
            score(f"Alignment at {24 - lag:02d} UTC", walk_forward(logistic, *data[:2]), data, 2)


if __name__ == "__main__":
    run()
