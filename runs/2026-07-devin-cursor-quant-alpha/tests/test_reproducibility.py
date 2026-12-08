"""Determinism of the pipeline and integrity of the frozen data snapshot."""
import hashlib
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _hash_series(s: pd.Series) -> str:
    return hashlib.sha256(s.to_numpy().tobytes()).hexdigest()


def test_backtest_is_deterministic():
    from dfq import strategies as st
    from dfq.backtest import run_backtest

    rng = np.random.default_rng(42)
    cal = pd.date_range("2010-01-01", periods=600, freq="B")
    rets = pd.DataFrame(rng.normal(0.0003, 0.01, size=(600, 8)),
                        columns=[f"a{i}" for i in range(8)], index=cal)
    runs = [run_backtest(rets, st.tsmom_inverse_vol(rets, 60, 5, 20, freq="M"),
                         cost_bps=5.0).pnl for _ in range(2)]
    assert _hash_series(runs[0]) == _hash_series(runs[1])


def test_lightgbm_is_deterministic_with_fixed_seed():
    import lightgbm as lgb

    rng = np.random.default_rng(0)
    x = rng.normal(size=(500, 6))
    y = x @ rng.normal(size=6) + rng.normal(size=500)
    preds = []
    for _ in range(2):
        m = lgb.LGBMRegressor(n_estimators=50, num_leaves=15, random_state=7,
                              deterministic=True, force_row_wise=True,
                              n_jobs=2, verbose=-1)
        m.fit(x, y)
        preds.append(m.predict(x))
    np.testing.assert_array_equal(preds[0], preds[1])


def test_data_manifest_verifies():
    if not (ROOT / "data" / "parquet").exists():
        pytest.skip("parquet layer not built yet (run scripts/ingest.py)")
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "freeze_data.py"), "--verify"],
        capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr
