"""Build the Phase 2 release archive with a checksum-bound attestation.
Packaging tool, not Phase 2B strategy code.

Sequence (order is load-bearing, RESEARCH_PROTOCOL SS9 V4):
  1. Export the Phase 2 tree at HEAD into a clean standalone staging dir
     (git archive of the phase2/ prefix) - the release is built from a
     clean Phase 2 repository image, never nested inside the legacy
     Phase 1 repository, and can contain no untracked or ignored files
     (snapshots live outside the repo entirely).
  2. Build the ZIP from that staging dir.
  3. SHA-256 the finished ZIP.
  4. Scan that exact finished ZIP with the fail-closed scanner.
  5. Write the attestation ADJACENT to the ZIP (never inside it):
     archive filename, SHA-256, exact entry count, scanner version and
     scanner-file SHA-256, UTC timestamp, PASS/FAIL.
  6. Exit non-zero (and keep FAIL in the attestation) if the scan failed.

Usage: uv run python tools/make_release.py <output-dir> <release-name>
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import release_scan

REPO_PREFIX = "phase2"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(out_dir: str, name: str) -> int:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    repo_root = Path(__file__).resolve().parents[2]

    with tempfile.TemporaryDirectory() as tmp:
        # 1. clean standalone export of the Phase 2 tree only
        tar_path = Path(tmp) / "export.tar"
        subprocess.run(["git", "archive", "--format=tar", "-o", str(tar_path),
                        f"HEAD:{REPO_PREFIX}"], cwd=repo_root, check=True)
        stage = Path(tmp) / "stage"
        stage.mkdir()
        with tarfile.open(tar_path) as tf:
            tf.extractall(stage, filter="data")

        # 2. build the ZIP from the clean staging dir
        zip_path = out / f"{name}.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            for p in sorted(stage.rglob("*")):
                if p.is_file():
                    z.write(p, p.relative_to(stage).as_posix())

    # 3. hash the finished ZIP
    digest = sha256_file(zip_path)
    (out / f"{name}.zip.sha256").write_text(f"{digest}  {zip_path.name}\n")

    # 4. scan that exact finished ZIP
    ok, entry_count, problems = release_scan.scan_zip(str(zip_path))

    # 5. attestation adjacent to (never inside) the ZIP
    scanner_path = Path(release_scan.__file__)
    attestation = {
        "archive_filename": zip_path.name,
        "archive_sha256": digest,
        "entry_count": entry_count,
        "scanner_version": release_scan.VERSION,
        "scanner_file_sha256": sha256_file(scanner_path),
        "scanned_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "result": "PASS" if ok else "FAIL",
        "problems": problems,
    }
    att_path = out / f"{name}.attestation.json"
    att_path.write_text(json.dumps(attestation, indent=1) + "\n")

    print(f"archive:     {zip_path}  ({entry_count} entries)")
    print(f"sha256:      {digest}")
    print(f"attestation: {att_path}  result={attestation['result']}")
    for p in problems:
        print(f"  FAIL {p}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
