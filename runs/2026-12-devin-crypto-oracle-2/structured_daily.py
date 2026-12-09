import argparse

import numpy as np
from scipy.special import expit
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, logistic, splits, walk_forward
from decision_geometry import report_probabilities


def design_rows(z, limit):
    inverse = np.eye(z.shape[1])
    available = np.ones(len(z), dtype=bool)
    picked = []
    for _ in range(limit):
        projection = z @ inverse
        strength = np.einsum("ij,ij->i", z, projection)
        i = np.argmax(np.where(available, strength, -np.inf))
        inverse -= np.outer(projection[i], projection[i])/(1+strength[i])
        available[i] = False
        picked.append(i)
    return np.asarray(picked)


def design():
    data = dataset()
    x, y = data[:2]
    optimal, recent = [], []
    for left, right in splits(len(y)):
        z = StandardScaler().fit_transform(x[:left])
        keep = design_rows(np.column_stack((np.ones(left), z)), 160)
        optimal.extend(logistic(x[keep], y[keep], x[left:right]))
        recent.extend(logistic(x[left-160:left], y[left-160:left], x[left:right]))
        print(f"Design fold: selected {np.count_nonzero(keep>=left-160)}/160 recent rows.")
    report_probabilities(data, (("Full daily logistic", walk_forward(logistic, x, y)),
                                ("Latest 160 days", recent), ("D-optimal 160 days", optimal)))


def concordant_columns(x, y):
    associations = []
    for features, target in zip(np.array_split(x, 4), np.array_split(y>0, 4)):
        z = StandardScaler().fit_transform(features)
        associations.append(z.T @ (target-target.mean())/len(z))
    a = np.array(associations)
    strength = np.median(abs(a), axis=0)
    agree = ((a>0).sum(0)>=3) | ((a<0).sum(0)>=3)
    selected = np.argsort(-strength, kind="stable")
    return selected[agree[selected]][:8]


def concordance():
    data = dataset()
    x, y = data[:2]
    pred = []
    for left, right in splits(len(y)):
        cols = concordant_columns(x[:left], y[:left])
        print(f"Concordance fold columns: {cols.tolist()}.")
        if len(cols):
            pred.extend(logistic(x[:left, cols], y[:left], x[left:right, cols]))
        else:
            pred.extend(np.full(right-left, (y[:left]>0).mean()))
    report_probabilities(data, (("Daily logistic", walk_forward(logistic, x, y)),
                                ("Cross-era concordance", pred)))


def subspace():
    data = dataset()
    x, y = data[:2]
    pred = []
    for left, right in splits(len(y)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        errors = []
        for sign in (False, True):
            pca = PCA(n_components=2).fit(z[:left][(y[:left]>0)==sign])
            residual = z-pca.inverse_transform(pca.transform(z))
            errors.append(np.square(residual).sum(1))
        contrast = (np.log1p(errors[0])-np.log1p(errors[1]))[:, None]
        pred.extend(logistic(contrast[:left], y[:left], contrast[left:]))
    report_probabilities(data, (("Daily logistic", walk_forward(logistic, x, y)),
                                ("Class subspace reconstruction", pred)))


def contingency(a, b):
    return np.bincount(3*a+b, minlength=9).reshape(3, 3)+1.


def information(count):
    joint = count/count.sum()
    independent = joint.sum(1)[:, None]*joint.sum(0)
    return np.sum(joint*np.log(joint/independent))


def max_tree(weights):
    parent = np.full(len(weights), -1, dtype=int)
    done = np.zeros(len(weights), dtype=bool)
    done[0] = True
    for _ in parent[1:]:
        allowed = done[:, None] & ~done[None, :]
        i, j = np.unravel_index(np.argmax(np.where(allowed, weights, -np.inf)), weights.shape)
        parent[j] = i
        done[j] = True
    return parent


def categorical_predict(train, labels, query):
    groups = [train[~labels], train[labels]]
    weights = np.zeros((train.shape[1], train.shape[1]))
    for j in range(len(weights)):
        for k in range(j):
            weights[k, j] = weights[j, k] = sum(len(g)*information(contingency(g[:, j], g[:, k]))
                                               for g in groups)/len(train)
    parents = max_tree(weights)
    likelihood = np.zeros((2, 2, len(query)))
    for sign, group in enumerate(groups):
        likelihood[:, sign] = np.log((len(group)+1)/(len(train)+2))
        for j, parent in enumerate(parents):
            count = np.bincount(group[:, j], minlength=3)+1.
            marginal = np.log(count[query[:, j]]/count.sum())
            likelihood[0, sign] += marginal
            if parent < 0:
                likelihood[1, sign] += marginal
            else:
                table = contingency(group[:, parent], group[:, j])
                likelihood[1, sign] += np.log(table[query[:, parent], query[:, j]]/table.sum(1)[query[:, parent]])
    return expit(likelihood[:, 1]-likelihood[:, 0])


def tree():
    data = dataset()
    x, y = data[:2]
    naive, augmented = [], []
    for left, right in splits(len(y)):
        quantiles = np.quantile(x[:left], [1/3, 2/3], axis=0)
        coded = (x[:right]>quantiles[0]).astype(int)+(x[:right]>quantiles[1])
        a, b = categorical_predict(coded[:left], y[:left]>0, coded[left:])
        naive.extend(a)
        augmented.extend(b)
    report_probabilities(data, (("Tertile naive Bayes", naive), ("Conditional mutual-information tree", augmented)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = {fn.__name__: fn for fn in (design, concordance, subspace, tree)}
    parser.add_argument("command", choices=methods)
    with threadpool_limits(limits=1):
        methods[parser.parse_args().command]()
