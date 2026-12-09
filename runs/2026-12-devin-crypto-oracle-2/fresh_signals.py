import argparse

import numpy as np
from scipy.special import logit, softmax
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import brier_score_loss
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, splits
from market import intraday_features, load_bars
from new_directions import forecasts, session_ranks
from next_models import assets, restrict
from queue_next import state_rates
from reframes_more import volatility_scaling


def kernel_ranks(returns, log_variance, window=120):
    ranks = np.full(returns.shape, .5)
    for i in range(window, len(returns)):
        history = log_variance[i-window:i]
        a, b = np.quantile(history, [.25, .75], axis=0)
        distance = (history-log_variance[i])/np.maximum(b-a, .05)
        weights = softmax(-.5*distance**2, axis=0)
        sample = returns[i-window:i]
        ranks[i] = np.sum(weights*((sample < returns[i])+.5*(sample == returns[i])), axis=0)
    return ranks


def smooth_sessions():
    bars = load_bars("BTCUSDT", "1h").reshape(-1, 3, 8, 4)
    changes = np.log(bars[:, :, :, 1]/bars[:, :, :, 0])
    returns = np.log(bars[:, :, -1, 1]/bars[:, :, 0, 0])
    log_variance = np.log((changes**2).sum(2).clip(1e-12))
    ranked = (session_ranks(returns, 120), kernel_ranks(returns, log_variance))
    for name, ranks in zip(("Unconditional 120-session ranks", "Kernel-weighted session ranks"), ranked, strict=True):
        data = dataset(np.column_stack((returns, ranks, ranks[:, 2]-ranks[:, 0])))
        forecasts(name, restrict(data, 121-30))


def signed_knots(target):
    a, b, c, d = np.quantile(target, [.1, .25, .75, .9])
    b, c = min(b, -1e-6), max(c, 1e-6)
    return np.array([min(a, b-1e-6), b, 0., c, max(d, c+1e-6)])


def knot_distribution():
    data = dataset()
    x, y = data[:2]
    relative = y[20:]/volatility_scaling(y)
    x, y = x[20:], y[20:]
    direct, bins = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        target = relative[:left]
        labels = np.searchsorted(signed_knots(target), target, side="left")
        model = LogisticRegression(C=.1, max_iter=1000, random_state=42).fit(z[:left], labels)
        bins.extend(model.predict_proba(z[left:])[:, model.classes_ >= 3].sum(1))
        direct.extend(logistic(x[:left], y[:left], x[left:right]))
    truth = y[-len(direct):]>0
    for name, p in (("Matched binary logistic", direct), ("Discrete distribution up probability", bins)):
        score(name, np.asarray(p), data)
        print(f"{name} Brier={brier_score_loss(truth, p):.6f}.")


def recovery(path, clock, trough):
    index = path.argmin() if trough else path.argmax()
    midpoint = (path.min()+path.max())/2
    good = path[index+1:] >= midpoint if trough else path[index+1:] <= midpoint
    hits = np.flatnonzero(good)
    end = index+1+hits[0] if len(hits) else len(path)-1
    return clock[end]-clock[index]


def recovery_inputs(hourly):
    bars = hourly.reshape(-1, 2, 12, 4)
    opened, closed, volume = bars[:, :, :, :3].transpose(3, 0, 1, 2)
    path = np.log(np.concatenate((opened[:, :, :1], closed), axis=2))
    cumulative = np.concatenate((np.zeros_like(volume[:, :, :1]), np.cumsum(volume, axis=2)), axis=2)
    clock = np.linspace(0, 1, 13)
    cumvol = cumulative/cumulative[:, :, -1:]
    base = np.column_stack((path[:, :, -1]-path[:, :, 0], np.ptp(path, axis=2)))
    for mode in (np.broadcast_to(clock, path.shape), cumvol):
        durations = np.array([[recovery(row, grid, trough) for row, grid in zip(day, grids, strict=True)
                               for trough in (True, False)] for day, grids in zip(path, mode, strict=True)])
        yield np.column_stack((base, durations))


def recovery_speed():
    hourly = load_bars("BTCUSDT", "1h")
    for name, extra in zip(("Reversal speed in clock time", "Reversal speed in volume time"),
                           recovery_inputs(hourly), strict=True):
        forecasts(name, dataset(extra))


def pooled_parents(states, outcomes, weights):
    weighted = np.broadcast_to(weights[:, None], states.shape).ravel()
    state = states.ravel()
    wins = outcomes.ravel()*weighted
    prior = (1+wins.sum())/(2+weighted.sum())
    count = np.bincount(state, weights=weighted, minlength=4)
    hit = np.bincount(state, weights=wins, minlength=4)
    return (hit+20*prior)/(count+20)


def asset_relevance():
    closed, volume, buy = assets()[:, :, 1:].transpose(2, 0, 1)
    up = closed[:, 1:]>closed[:, :-1]
    states = 2*up[:, :-1]+(2*buy[:, 1:-1]>volume[:, 1:-1])
    outcomes = up[:, 1:]
    data = dataset()
    data = restrict(data, len(data[1])-states.shape[1])
    equal, relevant = [], []
    n = states.shape[0]-1
    for left, right in splits(states.shape[1]):
        others = outcomes[1:, :left]
        agreement = (others == outcomes[0, :left]).mean(1)
        for out, weights in ((equal, np.ones(n)), (relevant, n*softmax(8*agreement))):
            parents = pooled_parents(states[1:, :left], others, weights)
            out.extend(state_rates(states[0, :left], outcomes[0, :left], states[0, left:right], parents))
        print("Relevance weights:", np.round(softmax(8*agreement), 3))
    score("Uniform transfer prior", np.asarray(equal), data)
    score("Relevance-weighted transfer prior", np.asarray(relevant), data)


def window_sums(series, window):
    total = np.r_[0., np.cumsum(series)]
    return np.r_[np.zeros(window-1), total[window:]-total[:-window]]


def semivariance():
    bars = load_bars("BTCUSDT", "1h").reshape(-1, 24, 4)
    changes = np.log(bars[:, :, 1]/bars[:, :, 0])
    up, down = ((np.maximum(sign*changes, 0)**2).sum(1) for sign in (1, -1))
    total, asym = [], []
    for span in (1, 7, 28):
        a, b = window_sums(up, span), window_sums(down, span)
        total.append(np.log((a+b).clip(1e-9)))
        asym.append(np.log(b.clip(1e-9)/a.clip(1e-9)))
    forecasts("Total realized-variance term structure", dataset(np.column_stack(total)))
    forecasts("Downside-upside semivariance ratios", dataset(np.column_stack(total+asym)))


def corrupted_fit(train, truth, test, corrupt):
    rng = np.random.default_rng(911)
    design = np.concatenate([train] + [train*(rng.random(train.shape) >= .2) if corrupt else train for _ in range(5)])
    model = LogisticRegression(C=.1/6, max_iter=1000, random_state=42)
    model.fit(design, np.tile(truth, 6))
    return model.predict_proba(test)[:, 1]


def corruption():
    data = dataset()
    x, y = data[:2]
    for name, corrupt in (("Exact training replicas", False), ("20% masked training replicas", True)):
        out = []
        for left, right in splits(len(y)):
            z = StandardScaler().fit(x[:left]).transform(x[:right])
            out.extend(corrupted_fit(z[:left], y[:left]>0, z[left:], corrupt))
        score(name, np.asarray(out), data)


def impact_inputs(hourly):
    opened, closed, volume, buy = hourly.reshape(-1, 24, 4).transpose(2, 0, 1)
    flow = 24*(2*buy-volume)/volume.sum(1, keepdims=True)
    change = np.log(closed/opened)
    return np.column_stack([(piece*change).sum(1)/(.25+(piece**2).sum(1))
                            for piece in (flow, np.maximum(flow, 0), np.minimum(flow, 0))])


def sign_impact():
    impacts = impact_inputs(load_bars("BTCUSDT", "1h"))
    forecasts("Daily plus pooled stabilized impact", dataset(impacts[:, :1]))
    forecasts("Daily plus asymmetric stabilized impact", dataset(impacts))


def payoff_balance():
    data = dataset()
    x, y = data[:2]
    plain, tilted = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        truth = y[:left]>0
        p = logistic(x[:left], y[:left], x[left:right])
        sizes = []
        for sign in (False, True):
            take = truth == sign
            size = np.log(abs(y[:left][take]).clip(1e-6))
            lo, hi = np.quantile(size, [.05, .95])
            sizes.append(Ridge(alpha=35).fit(z[:left][take], size.clip(lo, hi)).predict(z[left:]))
        plain.extend(p)
        tilted.extend(logit(p.clip(1e-6, 1-1e-6))+sizes[1]-sizes[0] >= 0)
    score("Unadjusted daily logistic", np.asarray(plain), data)
    score("Magnitude-adjusted directional calls", np.asarray(tilted), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = (smooth_sessions, knot_distribution, recovery_speed, asset_relevance,
               semivariance, corruption, sign_impact, payoff_balance)
    commands = {fn.__name__: fn for fn in methods}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
