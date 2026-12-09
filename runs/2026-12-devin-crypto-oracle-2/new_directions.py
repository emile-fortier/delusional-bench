import argparse

import numpy as np
from scipy.special import expit
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, splits, walk_forward
from market import intraday_features, load_bars
from micro_breadth import breadth_inputs
from next_models import assets, breadth_start, restrict
from reframes_more import volatility_scaling


def forecasts(name, data):
    score(name, walk_forward(logistic, *data[:2]), data)


def excursion_inputs(hourly):
    opened, closed = hourly.reshape(-1, 24, 4)[:, :, :2].transpose(2, 0, 1)
    log_path = np.log(np.column_stack((opened[:, 0], closed)))
    scale = np.sqrt(np.sum(np.log(closed/opened)**2, axis=1)).clip(1e-8)
    drawdown = (np.maximum.accumulate(log_path, axis=1)-log_path).max(1)
    runup = (log_path-np.minimum.accumulate(log_path, axis=1)).max(1)
    peak, trough = log_path.argmax(1), log_path.argmin(1)
    return np.column_stack((drawdown/scale, runup/scale, peak/24, trough/24, (peak-trough)/24))


def excursions():
    hourly = load_bars("BTCUSDT", "1h")
    base = intraday_features(hourly)
    forecasts("Daily and hourly summaries", dataset(base))
    forecasts("Completed path excursions", dataset(np.column_stack((base, excursion_inputs(hourly)))))


def session_ranks(returns, window=28):
    out = np.zeros_like(returns)
    for i in range(window, len(returns)):
        past = returns[i-window:i]
        out[i] = ((past < returns[i]).sum(0)+.5*(past == returns[i]).sum(0)+.5)/(window+1)
    return out


def session_relative():
    bars = load_bars("BTCUSDT", "1h").reshape(-1, 3, 8, 4)
    returns = np.log(bars[:, :, -1, 1]/bars[:, :, 0, 0])
    ranked = session_ranks(returns)
    forecasts("Daily and raw 8h returns", dataset(returns))
    forecasts("Relative ranks of 8h sessions", dataset(np.column_stack((returns, ranked, ranked[:, 2]-ranked[:, 0]))))


def segmented_paths(bars, volume_time, segments=16):
    opened, closed, volume = bars[:, :, :3].transpose(2, 0, 1)
    path = np.log(np.column_stack((opened[:, 0], closed)))
    if volume_time:
        clock = np.column_stack((np.zeros(len(volume)), np.cumsum(volume, axis=1)))
        clock /= clock[:, -1:]
    else:
        clock = np.broadcast_to(np.linspace(0, 1, path.shape[1]), path.shape)
    marks = np.linspace(0, 1, segments+1)
    return np.asarray([np.diff(np.interp(marks, time, prices)) for time, prices in zip(clock, path, strict=True)])


def clocks():
    bars = load_bars("BTCUSDT", "5m").reshape(-1, 288, 4)
    forecasts("Equal clock-time increments", dataset(segmented_paths(bars, False)))
    forecasts("Equal quote-volume increments", dataset(segmented_paths(bars, True)))


def network_inputs(closes):
    returns = np.diff(np.log(closes), axis=0, prepend=np.log(closes[:1]))
    out = np.zeros((len(returns), 3))
    for i in range(28, len(returns)):
        corr = np.corrcoef(returns[i-27:i+1], rowvar=False)
        adjacency = abs(corr)-np.eye(corr.shape[0])
        eigenvalues, eigenvectors = np.linalg.eigh(adjacency)
        neighbors = corr[0, 1:]
        out[i] = (abs(eigenvectors[0, -1]), eigenvalues[-1],
                  neighbors @ returns[i, 1:]/max(1e-8, abs(neighbors).sum()))
    return out


def network():
    closes = assets()[:, :, 1].T
    offset = breadth_start()
    breadth = breadth_inputs(closes[:, 1:])
    for name, extra in (("Daily plus alt breadth", breadth),
                        ("Rolling correlation network", np.column_stack((breadth, network_inputs(closes))))):
        padded = np.pad(extra, ((offset, 0), (0, 0)))
        forecasts(name, restrict(dataset(padded), offset+29-30))


def dynamic_probability(mean, variance, test, labels):
    mean, variance = mean.copy(), variance.copy()
    out = []
    for row, truth in zip(test, labels, strict=True):
        variance += .00002
        location = row @ mean
        spread = row**2 @ variance
        out.append(expit(location/np.sqrt(1+np.pi*spread/8)))
        mode = expit(location)
        curvature = mode*(1-mode)
        link = 1+curvature*spread
        mean += variance*row*(truth-mode)/link
        variance -= curvature*(variance*row)**2/link
    return np.asarray(out)


def bayesian():
    data = dataset()
    x, y = data[:2]
    frozen, dynamic = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        model = LogisticRegression(C=.1, max_iter=1000, random_state=42).fit(z[:left], y[:left]>0)
        p = model.predict_proba(z)[:, 1]
        design = np.column_stack((np.ones(right), z))
        diagonal = (design[:left]**2).T @ (p[:left]*(1-p[:left]))
        variance = 1/(diagonal+np.r_[.01, np.full(z.shape[1], 10.)])
        mean = np.r_[model.intercept_, model.coef_.ravel()]
        frozen.extend(p[left:])
        dynamic.extend(dynamic_probability(mean, variance, design[left:], y[left:right]>0))
    score("Frozen daily logistic", np.asarray(frozen), data)
    score("Online diagonal Gaussian logistic", np.asarray(dynamic), data)


def fit_expectile(x, y, quantile, test):
    model = Ridge(alpha=25)
    weights = np.full(len(y), .5)
    for _ in range(20):
        model.fit(x, y, sample_weight=weights)
        updated = np.where(y >= model.predict(x), quantile, 1-quantile)
        if np.array_equal(weights, updated):
            break
        weights = updated
    return model.predict(test)


def expectiles():
    data = dataset()
    x, y = data[:2]
    target = y[20:]/volatility_scaling(y)
    x = x[20:]
    central, blended = [], []
    for left, right in splits(len(x)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        low, mid, high = [fit_expectile(z[:left], target[:left], a, z[left:]) for a in (.2, .5, .8)]
        central.extend(mid >= 0)
        blended.extend((.25*low+.5*mid+.25*high) >= 0)
    score("Central conditional expectile", np.asarray(central), data)
    score("Three-expectile directional blend", np.asarray(blended), data)


def flow_innovations():
    data = dataset()
    x, y = data[:2]
    flow = x[:, 8:10]
    lagged = np.column_stack((flow[:-3], flow[1:-2], flow[2:-1]))
    x, y, flow = x[3:], y[3:], flow[3:]
    base, enhanced = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(lagged[:left]).transform(lagged[:right])
        forecast = Ridge(alpha=30).fit(z[:left], flow[:left]).predict(z)
        augmented = np.column_stack((x[:right], flow[:right]-forecast))
        base.extend(logistic(x[:left], y[:left], x[left:right]))
        enhanced.extend(logistic(augmented[:left], y[:left], augmented[left:]))
    score("Daily features, matched warm-up", np.asarray(base), data)
    score("Daily plus flow innovations", np.asarray(enhanced), data)


def covariance_score(samples, query, class_fraction):
    priors = np.asarray([len(part) for part in samples], dtype=float)
    covariances = np.asarray([np.cov(part, rowvar=False) for part in samples])
    pooled = np.average(covariances, axis=0, weights=priors-1)
    scores = []
    for sample, within, prior in zip(samples, covariances, priors, strict=True):
        cov = (.75-class_fraction)*pooled+class_fraction*within+.25*np.eye(query.shape[1])
        centered = query-sample.mean(0)
        mahalanobis = (centered*np.linalg.solve(cov, centered.T).T).sum(1)
        scores.append(np.log(prior)-.5*(np.linalg.slogdet(cov)[1]+mahalanobis))
    return scores[1] >= scores[0]


def discriminants():
    data = dataset()
    x, y = data[:2]
    pooled, classwise = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        truth = y[:left]>0
        samples = (z[:left][~truth], z[:left][truth])
        pooled.extend(covariance_score(samples, z[left:], 0.))
        classwise.extend(covariance_score(samples, z[left:], .25))
    score("Pooled shrinkage discriminant", np.asarray(pooled), data)
    score("Classwise shrinkage discriminant", np.asarray(classwise), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in (excursions, session_relative, clocks, network,
                                         bayesian, expectiles, flow_innovations, discriminants)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
