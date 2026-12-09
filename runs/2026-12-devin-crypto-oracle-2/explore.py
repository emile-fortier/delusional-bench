import argparse

import numpy as np
from scipy.stats import rankdata
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from threadpoolctl import threadpool_limits

from campaign import FEE, dataset, logistic, score, splits, walk_forward
from dev import load_candles
from engine import engine_data, lagged
from evidence import surrogate_signs
from market import DAYS
from models import random_tree, tree_value
from next_models import asset_rows, assets

TREES = 8192


def tree_bank(width, count=TREES):
    rng = np.random.default_rng(963)
    bank = set()
    while len(bank) < count:
        bank.add(random_tree(rng, width, 3))
    return sorted(bank)


def symbolic_results(x, y, bank, signs):
    retrospective = np.zeros((len(signs), len(bank)))
    selected = np.zeros(len(signs))
    observed = []
    for left, right in splits(len(y)):
        start = left - 180
        scaler = StandardScaler().fit(x[:start])
        z = scaler.transform(x[start:right]).clip(-4, 4)
        directions = np.asarray([np.where(tree_value(tree, z) >= 0, 1.0, -1.0) for tree in bank])
        first = signs[:, start:start+90] @ directions[:, :90].T
        second = signs[:, start+90:left] @ directions[:, 90:180].T
        winner = np.minimum(first, second).argmax(1)
        outer = signs[:, left:right] @ directions[:, 180:].T
        retrospective += outer
        selected += outer[np.arange(len(signs)), winner]
        observed.extend(directions[winner[0], 180:] > 0)
    size = len(observed)
    return np.asarray(observed), (retrospective.max(1)+size)/2, (selected+size)/2


def symbolic():
    base = engine_data()
    x, y = base[:2]
    x = lagged(x, (0, 1, 3))
    bank = tree_bank(x.shape[1])
    signs = surrogate_signs(y, count=499)
    observed, maxima, selected = symbolic_results(x, y, bank, signs)
    score("Nested symbolic policy", observed, base)
    for label, output in (("Retrospective max", maxima), ("Nested selection", selected)):
        exceed = np.count_nonzero(output[1:] >= output[0])
        print(f"{label}: {int(output[0])}/365, null 95%={np.quantile(output[1:], .95):.1f}, "
              f"null exceedances={exceed}/499, family p={min(1, 2*(1+exceed)/500):.4f}.")


def kernel():
    data = engine_data()
    for strength in (0.1, 1.0):
        def fit(x, y, days):
            scaler = StandardScaler().fit(x)
            model = SVC(C=strength, gamma="scale")
            return model.fit(scaler.transform(x), y > 0).predict(scaler.transform(days))

        score(f"RBF margin C={strength}", walk_forward(fit, *data[:2]), data, 2)


def payoff_fit(x, y, days):
    scaler = StandardScaler().fit(x)
    margin = y + 2 * np.log1p(-FEE)
    sample_weights = np.clip(np.abs(margin) / 0.025, 0.1, 4)
    model = LogisticRegression(C=0.1, max_iter=1000)
    return model.fit(scaler.transform(x), margin > 0, sample_weight=sample_weights).predict_proba(
        scaler.transform(days))[:, 1]


def cost():
    data = dataset()
    score("Weighted net-payoff logistic", walk_forward(payoff_fit, *data[:2]), data)


def rank_network(returns, window=90):
    output = np.zeros((returns.shape[1], 3))
    for i in range(window + 1, returns.shape[1]):
        leader = rankdata(returns[1:, i-window-1:i-1], axis=1)
        response = rankdata(returns[0, i-window:i])
        leader -= leader.mean(1, keepdims=True)
        response -= response.mean()
        denom = np.linalg.norm(leader, axis=1) * np.linalg.norm(response)
        rho = np.divide(leader @ response, denom, out=np.zeros(len(leader)), where=denom > 0)
        previous = returns[1:, i-1]
        output[i] = rho @ previous / len(rho), previous.mean(), np.linalg.norm(rho)
    return output


def network():
    panel, returns = asset_rows(assets())
    primary = dataset()
    x, y = panel[0], returns[0]
    info = rank_network(returns)
    skip = 91
    data = (x[skip:], y[skip:], primary[2][-len(y):][skip:], primary[3])
    score("Matched BTC panel logistic", walk_forward(logistic, *data[:2]), data)
    enriched = np.column_stack((data[0], info[skip:]))
    score("Signed rank lead-lag network", walk_forward(logistic, enriched, data[1]), data)


def sign_probabilities(returns, width=4, half_life=90):
    up = returns > 0
    states = [np.zeros((2**k, 2)) for k in range(width + 1)]
    probabilities = np.full(len(up), 0.5)
    discount = np.exp2(-1 / half_life)
    for t, outcome in enumerate(up):
        guess = 0.5
        context = 0
        for k, hist in enumerate(states[:t+1]):
            if k:
                context |= int(up[t-k]) << (k-1)
            hist *= discount
            counts = hist[context]
            guess = (counts[1] + 12 * guess) / (counts.sum() + 12)
            hist[context, int(outcome)] += 1
        probabilities[t] = guess
    return probabilities


def markov():
    prices = np.log([c.close for c in load_candles()])
    direct = sign_probabilities(np.diff(prices))[-DAYS:]
    base = dataset()
    x, y = base[:2]
    p = walk_forward(logistic, x, y)
    score("Sign-context Markov backoff", direct[-len(p):], base, 2)
    score("Sign-context and logistic blend", (direct[-len(p):] + p) / 2, base, 2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = {method.__name__: method for method in (symbolic, kernel, cost, network, markov)}
    parser.add_argument("command", choices=commands)
    with threadpool_limits(limits=1):
        commands[parser.parse_args().command]()
