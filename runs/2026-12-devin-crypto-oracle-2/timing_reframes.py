import argparse

import numpy as np
from scipy.spatial.distance import cdist
from sklearn.gaussian_process import GaussianProcessClassifier
from sklearn.gaussian_process.kernels import Kernel
from sklearn.linear_model import Ridge
from sklearn.metrics import brier_score_loss
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from campaign import FEE, FOLDS, dataset, logistic, score, splits, strategy, walk_forward
from dev import DAY
from market import AUX, DAYS, START_AUX, load_bars, parse_bar, periods
from micro_breadth import START_BREADTH, micro_inputs
from next_models import assets
from participation import candle_rows

N = sum(FOLDS)


def monthly_members(volume, months, window=30, number=3):
    chosen = np.empty((len(volume)-window, number), dtype=int)
    for i in range(window, len(volume)):
        if i == window or months[i] != months[i-1]:
            liquidity = volume[i-window:i].sum(0)
            order = np.argsort(-liquidity, kind="stable")[:number]
        chosen[i-window] = np.sort(order)
    return chosen


def basket_stats(moves):
    return np.column_stack((moves.mean(1), abs(moves-moves.mean(1, keepdims=True)).mean(1),
                            (moves>0).mean(1)))


def basket():
    bars = assets()[1:].transpose(1, 0, 2)
    volume = bars[:, :, 2]
    p = np.log(bars[:, :, 1])
    months = np.array([(START_BREADTH+i*DAY).month for i in range(len(volume))])
    members = monthly_members(volume, months)
    picks = np.take_along_axis(np.diff(p, axis=0)[29:], members, axis=1)
    initial = 32
    data = dataset()
    left = (START_BREADTH-START_AUX).days+initial-30
    daily, y = (part[left:] for part in data[:2])
    fixed = basket_stats(np.diff(p, axis=0)[29:-2])
    dynamic = basket_stats(picks[:-2])
    entered = ((members[1:, :, None] != members[:-1, None, :]).all(2)).sum()
    print(f"Basket membership: {entered} entries after initialization; {len(np.unique(members))} distinct constituents.")
    for name, features in (("Fixed six-pair basket", fixed), ("Forward monthly liquidity basket", dynamic)):
        score(name, walk_forward(logistic, np.column_stack((daily, features)), y), data)


def mark_revision_certificate(calls, grid, final, fee=FEE):
    p = np.asarray(calls, dtype=int)
    coef = -np.diff(np.r_[0, p])
    offset = (p[-1]-1)*np.log(final)+(np.count_nonzero(coef)+p[-1])*np.log1p(-fee)
    coef[0] += 1
    values = coef[:, None]*np.log(grid)
    base = offset+values[:, 0].sum()
    choices = values.argmax(1)
    gain = values[np.arange(len(p)), choices]-values[:, 0]
    ordered = np.argsort(-gain, kind="stable")
    crossed = np.flatnonzero(base+np.cumsum(gain[ordered])>0)
    if base > 0:
        return base, np.empty(0, dtype=int), choices, base
    if not len(crossed):
        return base, None, choices, base+gain.sum()
    witness = ordered[:crossed[0]+1]
    return base, witness, choices, base+gain[witness].sum()


def mark_revision():
    data = dataset()
    calls = walk_forward(logistic, *data[:2])>=.5
    grid = load_bars("BTCUSDT", "5m").reshape(-1, 288, 4)[-N:, :12, 0]
    base, witness, choices, upper = mark_revision_certificate(calls, grid, data[3])
    print(f"Mark revision: baseline relative wealth={np.expm1(base):+.2%}; "
          f"minimum day revisions={len(witness) if witness is not None else 'impossible'}; "
          f"relative wealth after optimal revisions={np.expm1(upper):+.4%}.")
    if witness is not None:
        changed = grid[:, 0].copy()
        changed[witness] = grid[witness, choices[witness]]
        observed = (1+strategy(calls, changed, data[3]))*changed[0]/data[3]-1
        np.testing.assert_allclose(observed, np.expm1(upper), atol=1e-12)
        print("Witness offsets (scored day, minutes): "
              +", ".join(f"({i+1}, {5*choices[i]})" for i in sorted(witness)))


def residual_probability(fit, truth, predict):
    res = np.sort(truth-fit)
    negative = np.searchsorted(res, -predict, side="right")
    return (len(res)-negative+.5)/(len(res)+1)


def correction():
    data = dataset()
    x, y = data[:2]
    inherited = y[1:-1]+y[:-2]
    x, y = x[2:], y[2:]
    baseline, composite = [], []
    for left, right in splits(len(y)):
        matrix = StandardScaler().fit(x[:left]).transform(x[:right])
        for known, out in ((np.zeros(right), baseline), (inherited[:right], composite)):
            target = y[:left]+known[:left]
            model = Ridge(alpha=30).fit(matrix[:left], target)
            fitted = model.predict(matrix[:left])
            pred = model.predict(matrix[left:])-known[left:]
            out.extend(residual_probability(fitted, target, pred))
    score("Direct daily residual distribution", np.asarray(baseline), data)
    score("Three-day correction probability", np.asarray(composite), data)


def counts():
    seen = set()
    panel = np.zeros((DAYS*288, 3))
    for _, period in periods():
        name = f"BTCUSDT-5m-{period}"
        for row in candle_rows(AUX / f"{name}.zip", name):
            i, (_, _, v, buy) = parse_bar(row, 300, period[:4] >= "2025")
            trades = int(row[8])
            if i in seen or trades<0 or (v>0 and trades==0):
                raise ValueError("invalid trade count")
            seen.add(i)
            panel[i] = (v, buy, trades)
    print(f"Trade-count archive: {len(seen)} observed bars; {len(panel)-len(seen)} missing treated as zero activity.")
    return panel.reshape(-1, 288, 3)


def activity_inputs(bars):
    quote, bought, trades = bars.transpose(2, 0, 1)
    size = quote/trades.clip(1)
    tape = np.log1p(trades.sum(1))
    past = np.lib.stride_tricks.sliding_window_view(tape, 7)[:-1].mean(1)
    shock = np.r_[np.zeros(7), tape[7:]-past]

    def flow_contrast(order):
        rank = np.argsort(order, axis=1, kind="stable")
        outputs = []
        for part in (rank[:, :72], rank[:, -72:]):
            v, b = (np.take_along_axis(x, part, axis=1).sum(1) for x in (quote, bought))
            outputs.append((2*b-v)/v.clip(1e-8))
        return outputs[1]-outputs[0]

    return np.column_stack((shock, flow_contrast(trades), flow_contrast(size)))


def trade_count():
    simple = micro_inputs(load_bars("BTCUSDT", "5m"))
    complex_ = np.column_stack((simple, activity_inputs(counts())))
    for name, panel in (("Ordinary five-minute flow", simple), ("Flow plus trade activity and size", complex_)):
        data = dataset(panel)
        score(name, walk_forward(logistic, *data[:2]), data)


class TimeRBF(Kernel):
    def __init__(self, decay=None):
        self.decay = decay

    def __call__(self, X, Y=None, eval_gradient=False):
        Y = X if Y is None else Y
        distance = cdist(X[:, :-1], Y[:, :-1], metric="sqeuclidean")/(2*(X.shape[1]-1))
        if self.decay is not None:
            distance += abs(X[:, -1, None]-Y[:, -1])/self.decay
        gram = np.exp(-distance)
        return (gram, np.empty((*gram.shape, 0))) if eval_gradient else gram

    def diag(self, X):
        return np.ones(len(X))

    def is_stationary(self):
        return True


def gp():
    data = dataset()
    x, y = data[:2]
    reference, decay = [], []
    for left, right in splits(len(x)):
        start = left-400
        train = x[start:left]
        z = StandardScaler().fit(train).transform(x[start:right])
        z = np.column_stack((z, np.arange(start, right)))
        for kernel, output in ((TimeRBF(), reference), (TimeRBF(180), decay)):
            model = GaussianProcessClassifier(kernel=kernel, optimizer=None, max_iter_predict=50,
                                              random_state=42).fit(z[:400], y[start:left]>0)
            output.extend(model.predict_proba(z[400:])[:, 1])
    for name, p in (("Stationary GP", reference), ("Time-decay GP", decay)):
        score(name, np.asarray(p), data)
        print(f"{name}: Brier={brier_score_loss(y[-N:]>0, p):.6f}.")


def inverse_directions(x, y):
    center = x.mean(0)
    z = x-center
    val, vec = np.linalg.eigh(z.T @ z/len(z))
    whiten = (vec/np.sqrt(val.clip(0)+.05)) @ vec.T
    white = z @ whiten
    order = np.argsort(y, kind="stable")
    slices = np.array_split(order, 6)
    means = np.asarray([white[part].mean(0)*np.sqrt(len(part)/len(z)) for part in slices])
    _, _, axes = np.linalg.svd(means, full_matrices=False)
    return center, whiten @ axes[:2].T


def sir():
    data = dataset()
    x, y = data[:2]
    probabilities = []
    for left, right in splits(len(x)):
        z = StandardScaler().fit(x[:left]).transform(x[:right])
        center, projection = inverse_directions(z[:left], y[:left])
        reduced = (z-center) @ projection
        probabilities.extend(logistic(reduced[:left], y[:left], reduced[left:]))
    score("Direct daily logistic", walk_forward(logistic, x, y), data)
    score("Sliced inverse regression logistic", np.asarray(probabilities), data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    methods = {fn.__name__: fn for fn in (basket, mark_revision, correction, trade_count, gp, sir)}
    parser.add_argument("command", choices=methods)
    with threadpool_limits(limits=1):
        methods[parser.parse_args().command]()
