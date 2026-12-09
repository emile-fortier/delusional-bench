import argparse

import numpy as np
from scipy.optimize import minimize, minimize_scalar
from scipy.special import logsumexp
from scipy.stats import betabinom
from sklearn.linear_model import Ridge
from sklearn.metrics import brier_score_loss
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import FEE, FOLDS, dataset, logistic, score, splits, walk_forward
from market import load_bars
from path_representations import target_paths
from timing_reframes import residual_probability

N = sum(FOLDS)


def restricted_max(contributions, budget):
    k = contributions.shape[1]
    states = np.full((budget+1, k), -np.inf)
    states[0] = contributions[0]
    distinct = ~np.eye(k, dtype=bool)
    for row in contributions[1:]:
        updated = states.copy()
        switching = np.where(distinct, states[:-1, :, None], -np.inf).max(1)
        updated[1:] = np.maximum(updated[1:], switching)
        states = updated+row
    return np.maximum.accumulate(states.max(1))


def latency_frontier():
    data = dataset()
    calls = walk_forward(logistic, *data[:2])>=.5
    grid = load_bars("BTCUSDT", "5m").reshape(-1, 288, 4)[-N:, :12, 0]
    positions = calls.astype(int)
    jumps = np.diff(np.r_[0, positions])
    coeff = -jumps
    offset = (positions[-1]-1)*np.log(data[3])+(np.count_nonzero(jumps)+positions[-1])*np.log1p(-FEE)
    coeff[0] += 1
    contributions = coeff[:, None]*np.log(grid)
    best, worst = restricted_max(contributions, 4), -restricted_max(-contributions, 4)
    for k in (0, 1, 2, 4):
        lo, hi = np.expm1(offset+np.array([worst[k], best[k]]))
        print(f"Latency budget {k}: relative wealth [{lo:+.4%}, {hi:+.4%}].")
    lo = np.expm1(offset+contributions.min(1).sum())
    hi = np.expm1(offset+contributions.max(1).sum())
    print(f"Unrestricted latency: relative wealth [{lo:+.4%}, {hi:+.4%}].")


def ridge_deletions(x, y, query, alpha):
    training = np.column_stack((np.ones(len(x)), x))
    testing = np.column_stack((np.ones(len(query)), query))
    reg = np.diag(np.r_[0., np.full(x.shape[1], alpha)])
    inv_xt = np.linalg.solve(training.T @ training+reg, training.T)
    beta = inv_xt @ y
    residual = y-training @ beta
    h = np.einsum("ij,ji->i", training, inv_xt)
    fitted = testing @ beta
    return fitted, fitted[:, None]-(testing @ inv_xt)*(residual/(1-h))


def deletion():
    data = dataset()
    x, y = data[:2]
    base, fragile, weakest = [], 0, 0
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        fitted, scenarios = ridge_deletions(z[:left], y[:left], z[left:], 30.)
        raw, counterfactual = fitted>=0, scenarios>=0
        base.extend(raw)
        weak = np.count_nonzero(counterfactual == (y[left:right, None]>0), axis=0)
        flips = (raw[:, None] != counterfactual).any(1).sum()
        fragile += flips
        weakest += weak.min()
        print(f"Deletion fold: {flips}/{right-left} flippable; "
              f"worst accuracy={weak.min()}/{right-left} over {left} exclusions.")
    score("Fixed-feature ridge", np.asarray(base), data)
    print(f"Deletion summary: {fragile}/{N} ({fragile/N:.2%}) flippable; "
          f"minimum summed fold hits={weakest}/{N}.")


def segment_mass(residual, step=.001):
    total = np.ones(1)
    start = 0
    centered = residual-residual.mean(0)
    for values in centered.T:
        ticks = np.rint(values/step).astype(int)
        lower = ticks.min()
        part = np.bincount(ticks-lower)/len(ticks)
        total = np.convolve(total, part)
        start += lower
    return total, (np.arange(len(total))+start)*step


def report_probabilities(data, forecasts):
    for label, values in forecasts:
        p = np.asarray(values)
        score(label, p, data)
        print(f"{label}: Brier={brier_score_loss(data[1][-N:]>0, p):.6f}.")


def composed():
    data = dataset()
    x, y = data[:2]
    moves = np.diff(target_paths(len(y))[:, ::6], axis=1)
    np.testing.assert_allclose(moves.sum(1), y, atol=1e-12)
    output, direct = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        model = Ridge(alpha=30).fit(z[:left], moves[:left])
        baseline = Ridge(alpha=30).fit(z[:left], y[:left])
        expected = model.predict(z[left:]).sum(1)
        training = baseline.predict(z[:left])
        pred = baseline.predict(z[left:])
        np.testing.assert_allclose(expected, pred, atol=1e-12)
        direct.extend(residual_probability(training, y[:left], pred))
        mass, points = segment_mass(moves[:left]-model.predict(z[:left]))
        output.extend((mass[None, :]*(points[None, :]+expected[:, None]>0)).sum(1))
    report_probabilities(data, (("Direct ridge residual distribution", direct),
                                ("Composed independent six-hour residuals", output)))


def tilted_distribution(support, log_prior, moments, penalty=.05):
    stats = np.column_stack((support, support**2))

    def objective(theta):
        order = log_prior+stats @ theta
        z = logsumexp(order)
        p = np.exp(order-z)
        val = z-theta @ moments+penalty*(theta @ theta)/2
        return val, p @ stats-moments+penalty*theta

    result = minimize(objective, np.zeros(2), jac=True, method="L-BFGS-B")
    if not result.success:
        raise RuntimeError(result.message)
    log_mass = log_prior+stats @ result.x
    p = np.exp(log_mass-logsumexp(log_mass))
    return p, np.linalg.norm(p @ stats-moments)


def density_tilt():
    data = dataset()
    x, y = data[:2]
    forecasts, errors = [], []
    for left, right in splits(len(y)):
        scale = max(.005, np.std(y[:left]))
        train = y[:left]/scale
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        model = Ridge(alpha=30).fit(z[:left], np.column_stack((train, train**2)))
        bins = [p for side in (np.sort(train[train<=0]), np.sort(train[train>0]))
                for p in np.array_split(side, 12) if len(p)]
        support = np.asarray([p.mean() for p in bins])
        log_prior = np.log(np.asarray([len(p) for p in bins])/left)
        for moment in model.predict(z[left:]):
            w, err = tilted_distribution(support, log_prior, moment)
            forecasts.append(w[support>0].sum())
            errors.append(err)
    report_probabilities(data, (("Daily logistic", walk_forward(logistic, x, y)),
                                ("Moment-tilted histogram", forecasts)))
    print(f"Mean absolute moment-vector mismatch: {np.mean(errors):.6f}.")


def sign_count():
    data = dataset()
    x, y = data[:2]
    increments = np.diff(target_paths(len(y)), axis=1)
    count = (increments>0).sum(1)
    support = np.arange(25)
    bins = np.digitize(support, [4, 8, 12, 16, 20])
    forecasts, concentration = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        model = Ridge(alpha=30).fit(z[:left], count[:left]/24)
        train = model.predict(z[:left]).clip(.02, .98)
        mean = model.predict(z[left:]).clip(.02, .98)

        def deviance(log_strength):
            s = np.exp(log_strength)
            return -betabinom.logpmf(count[:left], 24, train*s, (1-train)*s).sum()

        fit = minimize_scalar(deviance, bounds=(np.log(.5), np.log(500.)), method="bounded")
        if not fit.success:
            raise RuntimeError(fit.message)
        strength = np.exp(fit.x)
        concentration.append(strength)
        membership = bins[count[:left]]
        positive = y[:left]>0
        up = np.bincount(membership, weights=positive, minlength=6)
        total = np.bincount(membership, minlength=6)
        cond = (up+15*positive.mean())/(total+15)
        masses = betabinom.pmf(support, 24, mean[:, None]*strength, (1-mean[:, None])*strength)
        forecasts.extend(masses @ cond[bins])
    print("Count dispersion concentrations: "+", ".join(f"{k:.3f}" for k in concentration)+".")
    report_probabilities(data, (("Daily logistic", walk_forward(logistic, x, y)),
                                ("Beta-binomial hourly sign-count model", forecasts)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = {fn.__name__: fn for fn in (latency_frontier, deletion, composed, density_tilt, sign_count)}
    parser.add_argument("command", choices=methods)
    with threadpool_limits(limits=1):
        methods[parser.parse_args().command]()
