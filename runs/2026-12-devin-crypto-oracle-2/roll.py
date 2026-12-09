import numpy as np

from campaign import dataset, logistic, score, walk_forward
from market import load_bars


def roll_spread(hourly_closes):
    change = np.diff(hourly_closes, axis=1)
    first, following = change[:, :-1], change[:, 1:]
    cov = ((first - first.mean(1, keepdims=True))
           * (following - following.mean(1, keepdims=True))).sum(1) / (first.shape[1] - 1)
    # Positive covariance has no real-valued Roll estimate.
    spread = 2 * np.sqrt(np.maximum(-cov, 0)) / hourly_closes[:, -1]
    trailing = np.zeros_like(spread)
    sums = np.r_[0, np.cumsum(spread)]
    trailing[6:] = (sums[7:] - sums[:-7]) / 7
    return np.column_stack((spread, trailing, cov < 0))


if __name__ == "__main__":
    inputs = roll_spread(load_bars("BTCUSDT", "1h")[:, 1].reshape(-1, 24))
    print(f"Negative covariance (real-valued estimate): {inputs[:, 2].mean():.2%} of dev dates.")
    data = dataset(inputs)
    score("Roll spread + daily", walk_forward(logistic, *data[:2]), data)
