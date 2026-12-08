"""Point-in-time availability of FRED-style series."""
import numpy as np
import pandas as pd

from dfq.features import align_pit


def test_publication_lag_one_business_day():
    days = pd.date_range("2022-03-07", periods=10, freq="B")  # starts a Monday
    series = pd.Series(np.arange(10.0), index=days)
    aligned = align_pit(series, days, pub_lag_bdays=1)
    assert np.isnan(aligned.iloc[0])            # Monday's value not yet out
    assert aligned.iloc[1] == 0.0               # Monday's value visible Tuesday
    assert aligned.iloc[-1] == 8.0              # always one day behind


def test_weekly_series_is_carried_forward_within_limit():
    mondays = pd.date_range("2022-03-07", periods=4, freq="W-MON")
    series = pd.Series([1.0, 2.0, 3.0, 4.0], index=mondays)
    cal = pd.date_range("2022-03-07", "2022-03-25", freq="B")
    aligned = align_pit(series, cal, pub_lag_bdays=1, ffill_limit=10)
    # Friday 2022-03-11 shows the value dated Monday 2022-03-07
    assert aligned[pd.Timestamp("2022-03-11")] == 1.0
    # next Monday still shows the stale value; Tuesday shows the new one
    assert aligned[pd.Timestamp("2022-03-14")] == 1.0
    assert aligned[pd.Timestamp("2022-03-15")] == 2.0


def test_staleness_is_bounded():
    days = pd.date_range("2022-01-03", periods=40, freq="B")
    series = pd.Series(1.0, index=days[:5])  # then the series dies
    aligned = align_pit(series, days, pub_lag_bdays=1, ffill_limit=3)
    assert aligned.iloc[5] == 1.0
    assert np.isnan(aligned.iloc[-1]), "values must not be carried indefinitely"
