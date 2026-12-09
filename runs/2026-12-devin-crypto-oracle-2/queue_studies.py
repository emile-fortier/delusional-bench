import argparse

import numpy as np
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import brier_score_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from after_cutoff import run_states
from campaign import logistic, score, splits
from combiner import calibrated
from dev import load_candles
from engine import circular_blocks
from ensemble_audit import N, execution_returns, fold_calibration, log_tape, read_ledger
from fresh import normal_scores
from market import load_bars
from paths import spline_votes
from queue_next import state_rates
from signal_trials import level_data, level_votes


def lead_tapes(data, panels):
    rank, spline = spline_votes(*data[:2], splits(len(data[1])))
    level = level_data(data)
    robust = level_votes(*level[:2], splits(len(level[1])))[1]
    return rank, (("Ensemble", fold_calibration(data[1], panels)), ("Rank-spline", spline),
                  ("Robust level", robust))


def stressed_wealth(position, execution, slippage):
    tape, changes = log_tape(position, execution)
    return np.expm1(tape.sum() + changes*np.log1p(-slippage))


def adverse():
    data, panels = read_ledger()
    _, leads = lead_tapes(data, panels)
    marks = load_bars("BTCUSDT", "5m").reshape(-1, 288, 4)[-N:, 1, 0]
    execution = np.diff(np.log(np.r_[marks, data[3]]))
    print(f"05-minute unpenalized holding: {np.expm1(execution.sum()):+.2%}.")
    for name, p in leads:
        for bps in (0, 10, 25, 50):
            value = stressed_wealth(p >= .5, execution, bps/10000)
            print(f"{name}, {bps} bps slippage: {value:+.2%}.")


def hazard():
    data, _ = read_ledger()
    x, y = data[:2]
    age = run_states(x[:, 0]>0)
    plain, with_shock = [], []
    for left, right in splits(len(y)):
        truth = y[:left]>0
        global_rate = (1+truth.sum())/(left+2)
        parents = state_rates(age[:left], truth, np.arange(6), np.repeat(global_rate, 6))
        state = 2*age[:right] + (x[:right, 7] > np.median(x[:left, 7]))
        plain.extend(parents[age[left:right]])
        with_shock.extend(state_rates(state[:left], truth, state[left:], np.repeat(parents, 2)))
    score("Age-only transition", np.asarray(plain), data)
    score("Age and turnover shock", np.asarray(with_shock), data)


def joint_risk():
    data, _ = read_ledger()
    x, y = data[:2]
    candles = load_candles()[-len(y):]
    downside = np.array([np.log(c.open/c.low) for c in candles])
    base, joint = [], []
    for left, right in splits(len(y)):
        ranked = normal_scores(x[:left], x[:right])
        base.extend(logistic(ranked[:left], y[:left], ranked[left:]))
        risk = downside[:left] > np.median(downside[:left])
        label = 2*(y[:left]>0) + risk
        scaler = StandardScaler().fit(ranked[:left])
        model = LogisticRegression(C=.1, max_iter=1000, random_state=42)
        model.fit(scaler.transform(ranked[:left]), label)
        joint.extend(model.predict_proba(scaler.transform(ranked[left:]))[:, model.classes_ >= 2].sum(1))
    score("Rank-only sign", np.asarray(base), data)
    score("Joint downside-risk/sign marginal", np.asarray(joint), data)


def asymmetric_scale(returns):
    variance = .02**2
    scale = []
    for value in returns:
        scale.append(max(np.sqrt(variance), .005))
        variance = .94*variance+.06*value**2*(1.5 if value < 0 else .75)
    return np.asarray(scale)


def residual_probabilities(residuals, expected):
    ordered = np.sort(residuals)
    return 1-np.searchsorted(ordered, -expected, side="right")/len(ordered)


def asym_residual():
    data, _ = read_ledger()
    x, y = data[:2]
    scale = asymmetric_scale(y)[20:]
    x, relative = x[20:], y[20:]/scale
    pooled, states = [], []
    for left, right in splits(len(x)):
        model = make_pipeline(StandardScaler(), Ridge(alpha=100)).fit(x[:left], relative[:left])
        residual = np.clip(relative[:left]-model.predict(x[:left]), -4, 4)
        predicted = model.predict(x[left:right])
        high = scale[:right] > np.median(scale[:left])
        mixed = np.empty(len(predicted))
        for regime in (False, True):
            use = high[left:] == regime
            mixed[use] = residual_probabilities(residual[high[:left] == regime], predicted[use])
        pooled.extend(residual_probabilities(residual, predicted))
        states.extend(mixed)
    score("Pooled asymmetric residual forecast", np.asarray(pooled), data)
    score("Two-state asymmetric residual forecast", np.asarray(states), data)


def paired_blocks():
    data, panels = read_ledger()
    rank, leads = lead_tapes(data, panels)
    execution = execution_returns(data)[-N:]
    truth = data[1][-N:]>0
    baseline = (rank >= .5) == truth
    alpha = .05/12
    for block in (7, 28):
        samples = circular_blocks(N, block, iterations=4999, seed=1281)
        for name, p in leads:
            positions = p >= .5
            diff = (positions == truth).astype(float)-baseline
            excess = log_tape(positions, execution)[0]-execution
            a = np.quantile(diff[samples].mean(1), [alpha/2, 1-alpha/2])*100
            w = np.quantile(excess[samples].sum(1), [alpha/2, 1-alpha/2])
            print(f"{name}, {block}d blocks: accuracy {100*diff.mean():+.2f} pp "
                  f"[{a[0]:+.2f}, {a[1]:+.2f}]; relative log wealth {excess.sum():+.3f} "
                  f"[{w[0]:+.3f}, {w[1]:+.3f}].")


def covariance_weights(probabilities, labels):
    errors = probabilities-labels[:, None]
    cov = np.cov(errors, rowvar=False)
    mean = errors.mean(0)
    equal = np.full(len(mean), 1/len(mean))
    penalty = np.outer(mean, mean)+1.5*cov + .002*np.eye(len(mean))
    result = minimize(lambda w: w @ penalty @ w-.004*(equal @ w), equal,
                      jac=lambda w: 2*penalty @ w-.004*equal,
                      method="SLSQP", bounds=[(0., 1.)]*len(mean),
                      constraints=[{"type": "eq", "fun": lambda w: w.sum()-1}],
                      options={"ftol": 1e-12})
    if not result.success:
        raise ValueError(result.message)
    return result.x


def rotation():
    data, panels = read_ledger()
    y = data[1]
    predicted = []
    for left, _, inner, outer in panels:
        truth = y[left-len(inner):left]>0
        weights = covariance_weights(inner, truth)
        predicted.extend(calibrated((inner @ weights)[:, None], truth, (outer @ weights)[:, None]))
        print("Expert weights:", np.round(weights, 3))
    for name, p in (("Frozen calibrated ensemble", fold_calibration(y, panels)),
                    ("Covariance-weighted calibrated ensemble", np.asarray(predicted))):
        score(name, p, data)
        print(f"{name} Brier={brier_score_loss(y[-N:]>0, p):.6f}.")


def buffered_votes(data, fold_ends):
    x, y = data[:2]
    predictions = []
    start = len(y)-N
    for right in fold_ends:
        left = start-1
        matrix = np.concatenate((x[:left], x[start:right]))
        labels = np.r_[y[:left], y[start:right]]
        predictions.append(level_votes(matrix, labels, [(left, len(labels))]))
        start = right
    return np.concatenate(predictions, axis=1)


def frequent():
    data, _ = read_ledger()
    level = level_data(data)
    length = len(level[1])
    schedules = (("Original 1d training purge", [right for _, right in splits(length)]),
                 ("21d refit with 1d training purge", [*range(length-N+21, length, 21), length]))
    for name, ends in schedules:
        for label, p in zip(("Rank-only", "Robust level"), buffered_votes(level, ends), strict=True):
            score(f"{name}, {label}", p, level, 2)


def fourier():
    data, _ = read_ledger()
    x, y = data[:2]
    rng = np.random.default_rng(842)
    frequencies = rng.normal(size=(x.shape[1], 48))/np.sqrt(x.shape[1])
    phases = rng.uniform(0, 2*np.pi, size=48)
    base, nonlinear = [], []
    for left, right in splits(len(y)):
        ranked = normal_scores(x[:left], x[:right])
        standardized = StandardScaler().fit(ranked[:left]).transform(ranked)
        features = np.cos(standardized @ frequencies+phases)
        features = .5*StandardScaler().fit(features[:left]).transform(features)
        joined = np.column_stack((standardized, features))
        base.extend(logistic(ranked[:left], y[:left], ranked[left:]))
        model = LogisticRegression(C=.1, max_iter=1000, random_state=42)
        model.fit(joined[:left], y[:left]>0)
        nonlinear.extend(model.predict_proba(joined[left:])[:, 1])
    score("Matched rank-only logistic", np.asarray(base), data)
    score("Rank and random Fourier features", np.asarray(nonlinear), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {fn.__name__: fn for fn in
                (adverse, hazard, joint_risk, asym_residual, paired_blocks, rotation, frequent, fourier)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
