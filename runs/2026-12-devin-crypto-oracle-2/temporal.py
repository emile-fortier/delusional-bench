import argparse

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, softmax
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import dataset, score, walk_forward

WIDTH = 8
LOOKBACK = 12
L2 = 0.04


def windows(rows, size=LOOKBACK):
    padded = np.pad(rows, ((size-1, 0), (0, 0)))
    return np.lib.stride_tricks.sliding_window_view(padded, size, axis=0).swapaxes(1, 2)


def tcn_shape(features):
    return ((3, features, WIDTH), (3, WIDTH, WIDTH), (WIDTH,), (1,))


def transformer_shape(features):
    return ((features+2, 3*WIDTH), (WIDTH, WIDTH), (WIDTH,), (1,))


def tcn(x, p, error=None):
    first, second, head, bias = p
    padded = np.pad(x, ((0, 0), (2, 0), (0, 0)))
    end = x.shape[1]
    lags = np.stack([padded[:, j:j+end] for j in (2, 1, 0)], axis=2)
    hidden = np.tanh(np.einsum("ntkf,kfh->nth", lags, first))
    indices = [-1, -3, -5]
    last = hidden[:, indices]
    summary = np.tanh(np.einsum("nkh,khj->nj", last, second))
    if error is None:
        return summary @ head + bias
    back = error[:, None] * head * (1 - summary**2)
    dsecond = np.einsum("nkh,nj->khj", last, back)
    dhidden = np.zeros_like(hidden)
    dhidden[:, indices] = np.einsum("nj,khj->nkh", back, second) * (1 - last**2)
    dfirst = np.einsum("ntkf,nth->kfh", lags, dhidden)
    return dfirst, dsecond, summary.T @ error, np.array([error.sum()])


def transformer(x, p, error=None):
    projection, feed, head, bias = p
    phase = np.linspace(-np.pi, 0, x.shape[1])
    pos = np.stack((np.sin(phase), np.cos(phase)), axis=1)
    inputs = np.concatenate((x, np.broadcast_to(pos, (*x.shape[:2], 2))), axis=2)
    q, k, v = np.split(inputs @ projection, 3, axis=2)
    denom = np.sqrt(k.shape[2])
    query = q[:, -1]
    alpha = softmax(np.einsum("nth,nh->nt", k, query)/denom, axis=1)
    pooled = np.einsum("nt,nth->nh", alpha, v) + v[:, -1]
    activated = np.tanh(pooled @ feed)
    summary = pooled + activated
    if error is None:
        return summary @ head + bias
    out = error[:, None] * head
    through = out * (1 - activated**2)
    dpool = out + through @ feed.T
    dv = alpha[:, :, None] * dpool[:, None]
    dv[:, -1] += dpool
    da = np.einsum("nth,nh->nt", v, dpool)
    dz = alpha * (da - (alpha * da).sum(1, keepdims=True)) / denom
    dk = dz[:, :, None] * query[:, None]
    dq = np.zeros_like(q)
    dq[:, -1] = np.einsum("nt,nth->nh", dz, k)
    grad = np.einsum("ntf,ntj->fj", inputs, np.concatenate((dq, dk, dv), axis=2))
    return grad, pooled.T @ through, summary.T @ error, np.array([error.sum()])


MODELS = {"tcn": (tcn, tcn_shape), "transformer": (transformer, transformer_shape)}


def objective(vector, method, shapes, x, truth):
    p = unpack(vector, shapes)
    logits = method(x, p)
    cost = np.mean(np.logaddexp(0, logits) - truth * logits) + L2/2 * (vector[:-1] @ vector[:-1])
    error = (expit(logits) - truth) / len(truth)
    gradient = np.concatenate([v.ravel() for v in method(x, p, error)])
    gradient[:-1] += L2 * vector[:-1]
    return cost, gradient


def unpack(vector, shapes):
    return tuple(v.reshape(s) for v, s in zip(
        np.split(vector, np.cumsum([np.prod(s) for s in shapes[:-1]])), shapes, strict=True))


def fit(kind, x, y, days):
    method, shape = MODELS[kind]
    standard = StandardScaler().fit(x)
    xw = windows(standard.transform(np.concatenate((x, days))).clip(-4, 4))
    shapes = shape(x.shape[1])
    rng = np.random.default_rng(562)
    params = rng.normal(scale=0.12, size=sum(np.prod(s) for s in shapes))
    params[-1] = 0
    result = minimize(objective, params, args=(method, shapes, xw[:len(x)], y > 0),
                      method="L-BFGS-B", jac=True, options={"maxiter": 35})
    if not np.isfinite(result.fun) or not np.isfinite(result.x).all():
        raise ValueError("invalid temporal fit")
    return expit(method(xw[len(x):], unpack(result.x, shapes)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=MODELS)
    kind = parser.parse_args().kind
    data = dataset()
    with threadpool_limits(limits=1):
        score(kind, walk_forward(lambda x, y, days: fit(kind, x, y, days), *data[:2]), data)
