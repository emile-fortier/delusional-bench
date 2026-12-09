import numpy as np
from threadpoolctl import threadpool_limits

from campaign import FOLDS, START, START_AUX, forecast_features, score, splits
from combiner import EXPERTS, expert_matrix, split_ledgers
from dev import load_candles
from engine import engine_data
from ensemble_audit import execution_returns, fold_calibration, read_ledger
from market import intraday_features, load_bars
from micro_breadth import micro_inputs
from paths import spline_votes
from signal_trials import level_data, level_votes

N = sum(FOLDS)


def check(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=1e-9, atol=1e-11)


def check_raw(data, engine, candles, hourly, minute):
    x, y, opens, close = engine
    offset = (START_AUX-START).days
    first = len(candles)-len(y)
    state = level_data(data)[0]
    for index in range(len(y)-N, len(y)):
        day = first+index
        auxiliary = day-offset
        # Both slices end at the forecast boundary, excluding the target day.
        h = intraday_features(hourly[(auxiliary-1)*24:auxiliary*24])[-1]
        m = micro_inputs(minute[(auxiliary-8)*288:auxiliary*288])[-1]
        daily = forecast_features(candles[:day], np.array([day]))[0]
        check(np.r_[daily, h, m], x[index])
        # The state emits before consuming the target; a dummy outcome cannot
        # change this row even though it is read for the subsequent update.
        prefix = (data[0][:index+1], np.r_[y[:index], 0.], opens[:index+1], close)
        check(level_data(prefix)[0][-1], state[index-20])
        check(y[index], np.log(candles[day].close/candles[day-1].close))
        check(opens[index], candles[day].open)
    marks = [c.open for c in candles[-N:]] + [candles[-1].close]
    check(execution_returns(data)[-N:], np.diff(np.log(marks)))
    check(close, candles[-1].close)
    gaps = np.array([candles[i].open/candles[i-1].close-1
                     for i in range(len(candles)-N, len(candles))])
    print(f"Cutoffs: {N} targets × 22 raw features and 2 local-level features match; "
          f"close-to-close labels and open-to-open marks match their definitions. "
          f"Max prior-close/next-open gap: {max(abs(gaps))*10000:.3f} bps.", flush=True)


def check_votes(fit, data):
    x, y = data[:2]
    for left, right in splits(len(y)):
        full = np.asarray(fit(x, y, [(left, right)]))
        for cut in range(left+1, right+1):
            labels = np.r_[y[:left], np.full(cut-left, 99.)]
            prefix = fit(x[:cut], labels, [(left, cut)])
            check(np.asarray(prefix)[:, -1], full[:, cut-left-1])


def check_experts(engine, cached):
    x, y = engine[:2]
    rebuilt = []
    for ((left, right), (inner, outer)), (_, _, cached_inner, cached_outer) in zip(
            zip(splits(len(y)), split_ledgers(x, y, EXPERTS), strict=True), cached, strict=True):
        check(inner, cached_inner)
        check(outer, cached_outer)
        for cut in (left+1, (left+right)//2):
            prefix = expert_matrix(x[:cut], y[:left], left, cut, EXPERTS)
            check(prefix, outer[:cut-left])
            check(fold_calibration(y[:left], [(left, cut, inner, prefix)]),
                  fold_calibration(y, [(left, right, inner, outer)])[:cut-left])
        rebuilt.append((left, right, inner, outer))
        print(f"Ensemble fold {len(rebuilt)}: all 10 experts match cached inner/outer predictions; "
              "two strict query cutoffs match before and after calibration.", flush=True)
    return rebuilt


def audit():
    data, cached = read_ledger()
    engine = engine_data()
    for old, new in zip(data, (engine[0][:, :10], *engine[1:]), strict=True):
        check(old, new)
    check_raw(data, engine, load_candles(), load_bars("BTCUSDT", "1h"), load_bars("BTCUSDT", "5m"))
    check_votes(spline_votes, data)
    check_votes(level_votes, level_data(data))
    print(f"Rank-only, rank-spline and local-level fold replay: all {N} cutoffs match.", flush=True)
    panels = check_experts(engine, cached)
    score("Rebuilt calibrated ensemble", fold_calibration(engine[1], panels), engine)
    score("Replayed rank-spline", spline_votes(*data[:2], splits(len(data[1])))[1], data)
    level = level_data(data)
    score("Replayed robust local-level", level_votes(*level[:2], splits(len(level[1])))[1], level)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        audit()
