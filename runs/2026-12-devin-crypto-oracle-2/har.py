import numpy as np

from campaign import dataset, logistic, score, walk_forward
from market import load_bars

HORIZONS = (1, 5, 22)


def har_rows(variance):
    indicators = np.zeros((len(variance), len(HORIZONS)))
    sums = np.r_[0, np.cumsum(variance)]
    for col, window in enumerate(HORIZONS):
        indicators[window - 1:, col] = (sums[window:] - sums[:-window]) / window
    return indicators


def har_fit(x, target, days):
    coefficients = np.linalg.lstsq(np.column_stack((np.ones(len(x)), x)), target, rcond=None)[0]
    return np.column_stack((np.ones(len(days)), days)) @ coefficients


def run():
    hourly = load_bars("BTCUSDT", "1h")
    variance = (np.log(hourly[:, 1] / hourly[:, 0]).reshape(-1, 24)**2).sum(1)
    predictors = har_rows(variance)
    data = dataset(predictors)
    x, returns = data[:2]
    har = x[:, -len(HORIZONS):]
    target = variance[-len(returns):]
    forecasts = walk_forward(har_fit, har, target)
    count = len(forecasts)
    rmse = np.sqrt(np.mean((forecasts - target[-count:])**2))
    reference = np.sqrt(np.mean((har[-count:, 0] - target[-count:])**2))
    print(f"HAR-RV volatility RMSE={rmse:.9f}; persistence RMSE={reference:.9f}; "
          f"relative change={rmse/reference - 1:+.2%}")
    score("HAR-RV+daily direction", walk_forward(logistic, x, returns), data)


if __name__ == "__main__":
    run()
