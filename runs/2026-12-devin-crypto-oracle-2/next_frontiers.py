import argparse

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logsumexp, softmax
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, score, splits
from market import intraday_features, load_bars
from micro_breadth import breadth_inputs
from new_directions import fit_expectile, forecasts, session_ranks
from next_models import assets, breadth_start, restrict
from queue_next import state_rates
from reframes_more import volatility_scaling


def conditional_ranks(returns, variance, window=120):
    out = np.full(returns.shape, .5)
    for i in range(window, len(returns)):
        for j in range(returns.shape[1]):
            past = variance[i-window:i, j]
            cuts = np.quantile(past, [.2, .4, .6, .8])
            stratum = np.searchsorted(cuts, variance[i, j], side="right")
            same = np.searchsorted(cuts, past, side="right") == stratum
            sample = returns[i-window:i, j][same]
            value = returns[i, j]
            out[i, j] = ((sample < value).sum()+.5*(sample == value).sum()+.5)/(len(sample)+1)
    return out


def conditional_sessions():
    bars = load_bars("BTCUSDT", "1h").reshape(-1, 3, 8, 4)
    returns = np.log(bars[:, :, -1, 1]/bars[:, :, 0, 0])
    variance = (np.log(bars[:, :, :, 1]/bars[:, :, :, 0])**2).sum(2)
    for label, ranks in (("Unconditional session ranks", session_ranks(returns, 120)),
                         ("Volatility-quintile session ranks", conditional_ranks(returns, variance))):
        data = dataset(np.column_stack((returns, ranks, ranks[:, 2]-ranks[:, 0])))
        forecasts(label, restrict(data, 121-30))


def partial_flows(bars):
    closes, volumes, buys = bars[:, :, 1:].transpose(2, 1, 0)
    logclose = np.log(closes)
    returns = np.diff(logclose, axis=0, prepend=logclose[:1])
    imbalance = 2*buys/volumes-1
    eye = np.eye(returns.shape[1])
    out = np.zeros((len(returns), 2))
    for i in range(28, len(returns)):
        shrunk = .75*np.corrcoef(returns[i-27:i+1], rowvar=False)+.25*eye
        precision = np.linalg.solve(shrunk, eye)
        edges = -precision[0, 1:]/np.sqrt(precision[0, 0]*np.diagonal(precision)[1:])
        out[i] = (edges.sum(), abs(edges).sum()*imbalance[i, 0]-edges @ imbalance[i, 1:])
    return out


def partial_network():
    bars = assets()
    offset = breadth_start()
    base = breadth_inputs(bars[1:, :, 1].T)
    partial = np.pad(partial_flows(bars), ((offset, 0), (0, 0)))
    forecasts("Daily plus alt breadth", restrict(dataset(base), offset+29-30))
    forecasts("Signed partial-correlation residual flows",
              restrict(dataset(np.column_stack((base, partial))), offset+29-30))


def half_reversals(hourly):
    opened, closed = hourly.reshape(-1, 2, 12, 4)[:, :, :, :2].transpose(3, 0, 1, 2)
    path = np.log(np.concatenate((opened[:, :, :1], closed), axis=2))
    top, bottom = path.max(2), path.min(2)
    peak, trough = path.argmax(2), path.argmin(2)
    midpoint = (top+bottom)/2
    steps = np.arange(13)
    rebounds = ((steps > trough[:, :, None]) & (path > midpoint[:, :, None])).sum(2)/12
    retracements = ((steps > peak[:, :, None]) & (path < midpoint[:, :, None])).sum(2)/12
    drawdown = (np.maximum.accumulate(path, axis=2)-path).max(2)
    runup = (path-np.minimum.accumulate(path, axis=2)).max(2)
    base = np.column_stack((path[:, :, -1]-path[:, :, 0], drawdown, runup))
    return base, np.column_stack((rebounds, retracements))


def reversals():
    base, elapsed = half_reversals(load_bars("BTCUSDT", "1h"))
    forecasts("Half-day path geometry", dataset(base))
    forecasts("Half-day reversal persistence", dataset(np.column_stack((base, elapsed))))


LEVELS = np.array([.2, .5, .8])
BLEND = np.array([.25, .5, .25])


def monotone_values(design, parameters):
    center, lower, upper = (design @ parameters.T).T
    fitted = np.column_stack((center-np.logaddexp(0, lower), center, center+np.logaddexp(0, upper)))
    return fitted, lower, upper


def monotone_loss(flat, design, target):
    params = flat.reshape(3, -1)
    fitted, lower, upper = monotone_values(design, params)
    residual = fitted-target[:, None]
    weights = np.where(residual <= 0, LEVELS, 1-LEVELS)
    loss = (weights*residual**2).sum()+25*(params[:, 1:]**2).sum()
    dz = 2*weights*residual
    grad = np.vstack((dz.sum(1), -dz[:, 0]*expit(lower), dz[:, 2]*expit(upper))) @ design
    grad[:, 1:] += 50*params[:, 1:]
    return loss/len(design), grad.ravel()/len(design)


def expectile_surface():
    data = dataset()
    x, y = data[:2]
    target = y[20:]/volatility_scaling(y)
    x = x[20:]
    independent, monotone, crossing = [], [], 0
    for left, right in splits(len(x)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        raw = np.column_stack([fit_expectile(z[:left], target[:left], a, z[left:]) for a in LEVELS])
        design = np.column_stack((np.ones(right), z))
        result = minimize(monotone_loss, np.zeros(3*design.shape[1]), args=(design[:left], target[:left]),
                          jac=True, method="L-BFGS-B")
        if not result.success:
            raise ValueError(result.message)
        joint = monotone_values(design[left:], result.x.reshape(3, -1))[0]
        crossing += np.count_nonzero((np.diff(joint, axis=1) < 0).any(1))
        independent.extend(raw @ BLEND >= 0)
        monotone.extend(joint @ BLEND >= 0)
    score("Independent expectile blend", np.asarray(independent), data)
    score("Monotone expectile blend", np.asarray(monotone), data)
    print(f"Joint expectile crossings: {crossing}/{len(monotone)}.")


def group_loss(beta, design, truth, groups):
    eta = design @ beta
    term = np.logaddexp(0, eta)-truth*eta
    grad = design*(expit(eta)-truth)[:, None]
    risks = np.asarray([term[mask].mean() for mask in groups])
    derivatives = np.asarray([grad[mask].mean(0) for mask in groups])
    temperature = .02
    penalty = 5/len(design)
    value = temperature*(logsumexp(risks/temperature)-np.log(len(groups)))+penalty*(beta[1:]**2).sum()
    jacobian = softmax(risks/temperature) @ derivatives
    jacobian[1:] += 2*penalty*beta[1:]
    return value, jacobian


def worst_group():
    data = dataset()
    x, y = data[:2]
    ref, robust = [], []
    for left, right in splits(len(y)):
        train = x[:left]
        state = 2*(train[:, 4]>np.median(train[:, 4]))+(train[:, 7]>np.median(train[:, 7]))
        groups = [state == k for k in np.unique(state)]
        z = StandardScaler().fit(train).transform(x[:right])
        design = np.column_stack((np.ones(len(z)), z))
        result = minimize(group_loss, np.zeros(design.shape[1]), args=(design[:left], y[:left]>0, groups),
                          jac=True, method="L-BFGS-B")
        if not result.success:
            raise ValueError(result.message)
        ref.extend(logistic(train, y[:left], x[left:right]))
        robust.extend(expit(design[left:] @ result.x))
    score("Standard daily logistic", np.asarray(ref), data)
    score("Smooth worst-group daily logistic", np.asarray(robust), data)


def spectral_target(scaled):
    t = np.pi*np.clip(scaled, -4, 4)/8
    odd = np.arange(1, 10, 2)
    return (4/np.pi)*np.sin(t[:, None]*odd) @ ((1-odd/10)/odd)


def spectral_response():
    data = dataset()
    x, y = data[:2]
    scaled = y[20:]/volatility_scaling(y)
    x, y = x[20:], y[20:]
    for label, target in (("Direct ridge sign", np.sign(y)),
                          ("Fejer-smoothed spectral sign proxy", spectral_target(scaled))):
        forecasts_ = []
        for left, right in splits(len(y)):
            z = StandardScaler().fit(x[:left]).transform(x[:right])
            fit = Ridge(alpha=25).fit(z[:left], target[:left])
            forecasts_.extend(fit.predict(z[left:]) >= 0)
        score(label, np.asarray(forecasts_), data)


def concentration_inputs(hourly):
    opened, closed, volume, buy = hourly.reshape(-1, 24, 4).transpose(2, 0, 1)
    shares = [v/v.sum(1, keepdims=True).clip(1e-9) for v in (volume, buy, volume-buy)]
    change = np.log(closed/opened)
    alignment = ((shares[0]-1/24)*change).sum(1)
    return np.column_stack((*(np.sum(s**2, axis=1) for s in shares), shares[0].max(1), alignment))


def concentration():
    hourly = load_bars("BTCUSDT", "1h")
    base = intraday_features(hourly)
    forecasts("Daily plus ordinary hourly features", dataset(base))
    forecasts("Daily plus hourly volume concentration",
              dataset(np.column_stack((base, concentration_inputs(hourly)))))


def transferred_states():
    bars = assets()
    closed, volume, buy = bars[:, :, 1:].transpose(2, 0, 1)
    up = closed[:, 1:]>closed[:, :-1]
    states = 2*up[:, :-1]+(2*buy[:, 1:-1]>volume[:, 1:-1])
    outcomes = up[:, 1:]
    data = dataset()
    data = restrict(data, len(data[1])-states.shape[1])
    own, transfer = [], []
    for left, right in splits(states.shape[1]):
        btc = outcomes[0, :left]
        pooled = outcomes[1:, :left].ravel()
        common = (1+pooled.sum())/(len(pooled)+2)
        parents = state_rates(states[1:, :left].ravel(), pooled, np.arange(4), np.repeat(common, 4))
        test = states[0, left:right]
        own.extend(state_rates(states[0, :left], btc, test, np.repeat((1+btc.sum())/(left+2), 4)))
        transfer.extend(state_rates(states[0, :left], btc, test, parents))
    score("BTC-only flow and sign states", np.asarray(own), data)
    score("Altcoin-shrunk flow and sign states", np.asarray(transfer), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    choices = (conditional_sessions, partial_network, reversals, expectile_surface,
               worst_group, spectral_response, concentration, transferred_states)
    commands = {fn.__name__: fn for fn in choices}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
