"""Chronological splits and purged walk-forward folds.

Fixed at plan time (docs/PLAN.md): train <= 2019-12-31, validation
2020-01-01..2022-12-31 (all selection happens here), holdout 2023-01-01..end
of data, touched exactly once by scripts/run_holdout.py.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

TRAIN_END = pd.Timestamp("2019-12-31")
VAL_START = pd.Timestamp("2020-01-01")
VAL_END = pd.Timestamp("2022-12-31")
HOLDOUT_START = pd.Timestamp("2023-01-01")


def segment_masks(index: pd.DatetimeIndex) -> dict[str, pd.Series]:
    return {
        "train": pd.Series(index <= TRAIN_END, index=index),
        "validation": pd.Series((index >= VAL_START) & (index <= VAL_END), index=index),
        "holdout": pd.Series(index >= HOLDOUT_START, index=index),
    }


@dataclass
class Fold:
    train_idx: pd.DatetimeIndex   # sample (decision) dates usable for fitting
    test_idx: pd.DatetimeIndex    # decision dates to predict for


def walk_forward_folds(index: pd.DatetimeIndex, test_years: list[int],
                       label_horizon: int, embargo: int = 5,
                       min_train: int = 1000) -> list[Fold]:
    """Yearly-retrained expanding-window folds with purging.

    A training sample dated d has a label spanning (d, d + label_horizon]
    trading days. To keep every training label strictly inside the past of
    the test block, training dates must satisfy
        position(d) <= position(test_start) - label_horizon - embargo - 1.
    """
    folds = []
    for year in test_years:
        test_mask = index.year == year
        if not test_mask.any():
            continue
        test_idx = index[test_mask]
        start_pos = index.get_loc(test_idx[0])
        cut = start_pos - label_horizon - embargo
        if cut < min_train:
            raise ValueError(f"not enough history to train for test year {year}")
        folds.append(Fold(train_idx=index[:cut], test_idx=test_idx))
    return folds
