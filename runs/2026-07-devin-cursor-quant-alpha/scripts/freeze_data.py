"""Freeze/verify the data snapshot.

Writes results/data_manifest.json with a SHA-256 per file under data/raw/
(the frozen inputs, committed to git) and data/parquet/ (derived artifacts,
regenerable offline via `DFQ_OFFLINE=1 uv run python scripts/ingest.py`).

Usage:
  uv run python scripts/freeze_data.py            # (re)write the manifest
  uv run python scripts/freeze_data.py --verify   # check tree against manifest
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "results" / "data_manifest.json"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def scan() -> dict:
    out: dict = {"raw": {}, "parquet": {}}
    for key, sub in [("raw", "data/raw"), ("parquet", "data/parquet")]:
        base = ROOT / sub
        for p in sorted(base.rglob("*")):
            if p.is_file():
                rel = str(p.relative_to(ROOT))
                out[key][rel] = {"sha256": sha256(p), "bytes": p.stat().st_size}
    out["totals"] = {k: {"files": len(v), "bytes": sum(x["bytes"] for x in v.values())}
                     for k, v in out.items() if k != "totals"}
    return out


def main() -> int:
    current = scan()
    if "--verify" in sys.argv:
        frozen = json.loads(MANIFEST.read_text())
        problems = []
        for key in ("raw", "parquet"):
            for rel, meta in frozen[key].items():
                got = current[key].get(rel)
                if got is None:
                    problems.append(f"MISSING {rel}")
                elif got["sha256"] != meta["sha256"]:
                    problems.append(f"HASH MISMATCH {rel}")
            for rel in current[key]:
                if rel not in frozen[key]:
                    problems.append(f"UNEXPECTED {rel}")
        if problems:
            print("\n".join(problems))
            print(f"FAILED: {len(problems)} problem(s)")
            return 1
        print(f"OK: {frozen['totals']['raw']['files']} raw + "
              f"{frozen['totals']['parquet']['files']} parquet files match the manifest")
        return 0
    MANIFEST.parent.mkdir(exist_ok=True)
    MANIFEST.write_text(json.dumps(current, indent=1))
    print(f"wrote {MANIFEST.relative_to(ROOT)}: "
          f"{current['totals']['raw']['files']} raw files "
          f"({current['totals']['raw']['bytes']/1e6:.1f} MB), "
          f"{current['totals']['parquet']['files']} parquet files "
          f"({current['totals']['parquet']['bytes']/1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
