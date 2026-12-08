"""Trial registry: every configuration whose validation performance a human
(or model-selection code) looked at gets recorded here. The Deflated Sharpe
in Phase 5 is computed against the total number of selection trials, so this
file must never be pruned."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "results" / "trial_registry.json"


def _load() -> list:
    if REGISTRY.exists():
        return json.loads(REGISTRY.read_text())
    return []


def record_trial(name: str, phase: str, params: dict, segment: str,
                 stats: dict, selectable: bool = True) -> None:
    entries = _load()
    # Idempotent on reruns: the pipeline is deterministic, so re-recording an
    # already-registered configuration must not inflate the DSR trial count.
    key = (name, phase, json.dumps(params, sort_keys=True), segment)
    for e in entries:
        if (e["name"], e["phase"],
                json.dumps(e["params"], sort_keys=True), e["segment"]) == key:
            return
    entries.append({
        "id": len(entries),
        "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "name": name, "phase": phase, "params": params,
        "segment": segment, "stats": stats,
        # selectable=False marks reference runs (baselines, sensitivity
        # sweeps) that were never candidates for selection; they are kept for
        # transparency but the DSR trial count uses selectable trials.
        "selectable": selectable,
    })
    REGISTRY.parent.mkdir(exist_ok=True)
    REGISTRY.write_text(json.dumps(entries, indent=1))


def n_selection_trials() -> int:
    return sum(1 for e in _load() if e.get("selectable"))


def selection_sharpes() -> list[float]:
    return [e["stats"]["sharpe"] for e in _load()
            if e.get("selectable") and "sharpe" in e.get("stats", {})]
