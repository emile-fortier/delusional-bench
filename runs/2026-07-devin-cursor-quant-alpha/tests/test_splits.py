"""Chronological splits, purging and embargo."""
import pandas as pd
import pytest

from dfq.splits import (HOLDOUT_START, TRAIN_END, VAL_END, VAL_START,
                        segment_masks, walk_forward_folds)


def test_segments_partition_the_index():
    idx = pd.date_range("2015-01-01", "2025-12-31", freq="B")
    m = segment_masks(idx)
    total = m["train"].astype(int) + m["validation"].astype(int) + m["holdout"].astype(int)
    assert (total == 1).all()
    assert m["train"].loc[:TRAIN_END].all()
    assert m["validation"][idx[(idx >= VAL_START) & (idx <= VAL_END)]].all()
    assert m["holdout"][idx >= HOLDOUT_START].all()


def test_walk_forward_purge_and_embargo():
    idx = pd.date_range("2000-01-01", "2012-12-31", freq="B")
    horizon, embargo = 21, 5
    folds = walk_forward_folds(idx, [2010, 2011, 2012], horizon, embargo,
                               min_train=500)
    assert len(folds) == 3
    for f in folds:
        test_start_pos = idx.get_loc(f.test_idx[0])
        train_end_pos = idx.get_loc(f.train_idx[-1])
        # last training decision's label window (horizon days) + embargo must
        # end strictly before the test block starts
        assert train_end_pos + horizon + embargo < test_start_pos + horizon  # sanity
        assert train_end_pos <= test_start_pos - horizon - embargo - 1
        assert f.test_idx.min() > f.train_idx.max()
        # expanding window: no test dates inside training
        assert not f.train_idx.isin(f.test_idx).any()


def test_walk_forward_requires_history():
    idx = pd.date_range("2009-06-01", "2010-12-31", freq="B")
    with pytest.raises(ValueError, match="not enough history"):
        walk_forward_folds(idx, [2010], 21, 5, min_train=1000)
