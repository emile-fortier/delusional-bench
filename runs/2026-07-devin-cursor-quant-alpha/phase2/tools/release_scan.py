"""Fail-closed release scanner (RESEARCH_PROTOCOL SS9, invariant V4).
Packaging tool, not Phase 2B strategy code.

Policy: DEFAULT DENY, and "no reconstructable series" means ANY repeated
length sufficient to disclose a series - the floor is TWO rows.

  - allowed paths/types only: root *.md; root pyproject.toml, uv.lock,
    .gitignore, .python-version; tools/*.py; probes/*.json.
  - rejected outright: every other path, and every tabular/binary/archive
    format wherever it appears - csv, tsv, parquet, feather, pickle/pkl,
    hdf/h5/hdf5, sqlite/db, xls/xlsx, npy, npz, arrow, gz, zstd/zst, bz2,
    xz, 7z, zip, tar, and any unknown extension.
  - magic-byte sniffing on every entry catches renamed archives/binaries.
  - permitted JSON is rejected if it contains any reconstructable series
    (>= 2 rows): repeated records with >= 2 numeric columns; repeated
    records pairing a timestamp-like value with >= 1 numeric
    (timestamp+price / timestamp+return / timestamp+funding); or >= 2
    parallel sibling numeric arrays of equal length >= 2. No reliance on
    an OHLC-only detector.
  - allowlisted MARKDOWN is scanned too: Markdown tables or fenced
    structured blocks containing >= 2 repeated rows that pair a bare
    date/timestamp cell with a bare numeric cell are rejected. Prose
    tables (dates or numbers embedded in sentences) pass.

Usage:
  uv run python tools/release_scan.py <archive.zip>       exit 0 PASS / 1 FAIL
  uv run python tools/release_scan.py --selftest          exit 0 all self-tests pass
"""
from __future__ import annotations

import io
import json
import re
import sys
import zipfile
from datetime import datetime, timezone

VERSION = "4.0.0"
MIN_ROWS = 2  # two observations already disclose part of a series

ALLOWED = [
    re.compile(r"^[A-Za-z0-9_.-]+\.md$"),
    re.compile(r"^(pyproject\.toml|uv\.lock|\.gitignore|\.python-version)$"),
    re.compile(r"^tools/[A-Za-z0-9_.-]+\.py$"),
    re.compile(r"^probes/[A-Za-z0-9_.-]+\.json$"),
]

MAGIC = [
    (b"PK\x03\x04", "zip"), (b"PK\x05\x06", "zip"), (b"\x1f\x8b", "gzip"),
    (b"\x28\xb5\x2f\xfd", "zstd"), (b"BZh", "bzip2"),
    (b"\xfd7zXZ\x00", "xz"), (b"7z\xbc\xaf\x27\x1c", "7z"),
    (b"SQLite format 3\x00", "sqlite"), (b"PAR1", "parquet"),
    (b"\x89HDF\r\n\x1a\n", "hdf5"), (b"\x93NUMPY", "npy"),
    (b"ARROW1", "arrow"), (b"\x80\x02", "pickle"), (b"\x80\x03", "pickle"),
    (b"\x80\x04", "pickle"), (b"\x80\x05", "pickle"),
]

TS_STR = re.compile(r"^\d{4}-\d{2}-\d{2}([T ].*)?$")
# bare Markdown cells / tokens (allow ** emphasis, $, thousands commas, %)
MD_TS = re.compile(
    r"^\**\d{4}-\d{2}-\d{2}([T ]\d{2}:\d{2}(:\d{2})?( ?UTC)?)?\**$|^\**\d{10}(\d{3})?\**$")
MD_NUM = re.compile(r"^\**[+-]?\$?\d[\d,]*(\.\d+)?([eE][+-]?\d+)?%?\**$")


def _numeric(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _timestampish(x) -> bool:
    if isinstance(x, str) and TS_STR.match(x):
        return True
    return _numeric(x) and 1e8 <= abs(x) <= 1e19


# ------------------------------------------------------------- JSON rules
def _row_hit(row) -> bool:
    """A record that could be one observation of a market series."""
    vals = list(row.values()) if isinstance(row, dict) else \
        list(row) if isinstance(row, (list, tuple)) else [row]
    n_num = sum(_numeric(v) for v in vals)
    n_ts = sum(_timestampish(v) for v in vals)
    return n_num >= 2 or (n_ts >= 1 and n_num >= 1)


def json_series(node) -> str | None:
    """Return a reason string if `node` contains a reconstructable series."""
    if isinstance(node, list):
        hits = sum(_row_hit(r) for r in node
                   if isinstance(r, (list, tuple, dict)))
        if hits >= MIN_ROWS:
            return f"repeated numeric/timestamp record series ({hits} rows)"
        for v in node:
            r = json_series(v)
            if r:
                return r
    if isinstance(node, dict):
        arrays = [v for v in node.values()
                  if isinstance(v, list) and len(v) >= MIN_ROWS
                  and all(_numeric(x) or _timestampish(x) for x in v)]
        lengths = {len(a) for a in arrays}
        if len(arrays) >= 2 and len(lengths) == 1:
            return (f"parallel numeric arrays ({len(arrays)} columns x "
                    f"{lengths.pop()} rows)")
        for v in node.values():
            r = json_series(v)
            if r:
                return r
    return None


# --------------------------------------------------------- Markdown rules
def _md_cell_ts(cell: str) -> bool:
    return bool(MD_TS.match(cell.strip()))


def _md_cell_num(cell: str) -> bool:
    return bool(MD_NUM.match(cell.strip()))


def md_series(text: str) -> str | None:
    """Reject Markdown tables / fenced blocks with >= MIN_ROWS repeated
    date/timestamp-plus-numeric observation rows."""
    lines = text.splitlines()
    # --- pipe tables: consecutive |...| lines form one table block
    i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|"):
            block = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                block.append(lines[i])
                i += 1
            hits = 0
            for row in block:
                cells = [c for c in row.strip().strip("|").split("|")]
                if all(re.fullmatch(r"[\s:\-]*", c) for c in cells):
                    continue  # separator row
                has_ts = any(_md_cell_ts(c) for c in cells)
                has_num = any(_md_cell_num(c) and not _md_cell_ts(c)
                              for c in cells)
                if has_ts and has_num:
                    hits += 1
            if hits >= MIN_ROWS:
                return f"Markdown table with {hits} dated numeric observation rows"
        else:
            i += 1
    # --- fenced blocks: data-like lines only (every token a timestamp,
    # time-of-day, or numeric)
    time_tok = re.compile(r"^\d{2}:\d{2}(:\d{2})?( ?UTC)?$")
    fenced, block_hits = False, 0
    for ln in lines + ["```"]:  # sentinel closes an unterminated fence
        if ln.strip().startswith("```"):
            if fenced and block_hits >= MIN_ROWS:
                return (f"fenced block with {block_hits} dated numeric "
                        "observation lines")
            fenced, block_hits = not fenced, 0
            continue
        if fenced:
            tokens = [t for t in re.split(r"[,;|\t ]+", ln.strip()) if t]
            data_ok = all(_md_cell_ts(t) or _md_cell_num(t)
                          or time_tok.match(t) for t in tokens)
            if len(tokens) >= 2 and data_ok and \
                    any(_md_cell_ts(t) for t in tokens) and \
                    any(_md_cell_num(t) and not _md_cell_ts(t) for t in tokens):
                block_hits += 1
    return None


# ---------------------------------------------------------------- scanner
def scan_zip(path: str) -> tuple[bool, int, list[str]]:
    zf = zipfile.ZipFile(path)
    problems: list[str] = []
    entries = [i for i in zf.infolist() if not i.is_dir()]
    for info in entries:
        name = info.filename
        if not any(rx.match(name) for rx in ALLOWED):
            problems.append(f"path not on allowlist (default deny): {name}")
            continue
        blob = zf.read(name)
        for magic, kind in MAGIC:
            if blob[:16].startswith(magic):
                problems.append(f"{kind} magic bytes in allowlisted path: {name}")
                break
        else:
            if name.endswith(".json"):
                try:
                    reason = json_series(json.loads(blob))
                    if reason:
                        problems.append(f"reconstructable series in {name}: {reason}")
                except (json.JSONDecodeError, UnicodeDecodeError):
                    problems.append(f"unparseable JSON (fail closed): {name}")
            elif name.endswith(".md"):
                try:
                    reason = md_series(blob.decode("utf-8", "strict"))
                    if reason:
                        problems.append(f"reconstructable series in {name}: {reason}")
                except UnicodeDecodeError:
                    problems.append(f"undecodable Markdown (fail closed): {name}")
    return (not problems), len(entries), problems


def run_scan(path: str) -> int:
    ok, n, problems = scan_zip(path)
    print(f"release-scan v{VERSION} of {path} at "
          f"{datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    print(f"entries: {n}")
    for p in problems:
        print(f"  FAIL {p}")
    print("RESULT: " + ("PASS" if ok else "FAIL - release blocked"))
    return 0 if ok else 1


# ------------------------------------------------------------- self-test
def _mini_zip(files: dict[str, bytes]) -> str:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)
    import tempfile
    f = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
    f.write(buf.getvalue())
    f.close()
    return f.name


def selftest() -> int:
    base = {"README.md": b"# ok\n", "pyproject.toml": b"[project]\n",
            "tools/x.py": b"print('hi')\n",
            "probes/meta.json": json.dumps(
                {"probe": {"status": 200, "latency_s": 0.1,
                           "earliest": "2015-07-20"}}).encode()}
    prose_md = (b"# spec\n\n| Quantity | Exact value |\n|---|---|\n"
                b"| Train data ends (fitting uses bars <=) | **2022-12-31** |\n"
                b"| First eligible P&L bar | 2023-04-09 |\n")
    cases: list[tuple[str, dict, bool]] = [
        ("clean minimal archive (metadata-only probe JSON)", base, True),
        ("prose Markdown table (dates, no bare numeric cells)",
         {**base, "SPEC.md": prose_md}, True),
    ]

    # --- JSON reconstructable series: two-row floor and longer
    price2 = [[1700000000, 42000.5], [1700086400, 42101.25]]
    fund2 = {"ts": [1700000000, 1700003600], "funding": [0.00001, 0.00002]}
    price60 = [[1700000000 + 86400 * i, 42000.0 + i] for i in range(60)]
    rets60 = [{"date": f"2024-01-{i % 28 + 1:02d}", "ret": 0.001 * i} for i in range(60)]
    for label, payload in [
            ("TWO-ROW JSON price series", price2),
            ("TWO-ROW JSON funding series (parallel arrays)", fund2),
            ("60-row timestamp+price series", price60),
            ("60-row timestamp+return record series", rets60)]:
        cases.append((label, {**base, "probes/x.json":
                              json.dumps(payload).encode()}, False))

    # --- Markdown market observations (two dated rows each)
    md_price = (b"# notes\n\n| date | close |\n|---|---|\n"
                b"| 2024-01-05 | 42000.50 |\n| 2024-01-06 | 42101.25 |\n")
    md_ret = (b"| day | return |\n|---|---|\n"
              b"| 2024-01-05 | -0.5% |\n| 2024-01-06 | +1.2% |\n")
    md_fund = (b"results:\n\n```\n2024-01-05 22:00, 0.000013\n"
               b"2024-01-06 22:00, 0.000021\n```\n")
    for label, blob in [("Markdown table with two dated price rows", md_price),
                        ("Markdown table with two dated return rows", md_ret),
                        ("fenced block with two dated funding rows", md_fund)]:
        cases.append((label, {**base, "NOTES.md": blob}, False))

    # --- every banned tabular/binary/archive format
    banned = {
        "a.csv": b"t,p\n1,2\n", "a.tsv": b"t\tp\n1\t2\n",
        "a.parquet": b"PAR1....", "a.feather": b"ARROW1\x00",
        "a.pkl": b"\x80\x04.", "a.pickle": b"\x80\x05.",
        "a.h5": b"\x89HDF\r\n\x1a\n", "a.hdf": b"\x89HDF\r\n\x1a\n",
        "a.sqlite": b"SQLite format 3\x00", "a.db": b"SQLite format 3\x00",
        "a.xlsx": b"PK\x03\x04", "a.npy": b"\x93NUMPY", "a.npz": b"PK\x03\x04",
        "a.arrow": b"ARROW1", "a.gz": b"\x1f\x8b\x08", "a.zst": b"\x28\xb5\x2f\xfd",
        "a.bz2": b"BZh9", "a.xz": b"\xfd7zXZ\x00", "a.7z": b"7z\xbc\xaf\x27\x1c",
        "nested.zip": b"PK\x03\x04", "a.tar": b"fake tar", "a.unknownext": b"??",
    }
    for fname, blob in banned.items():
        cases.append((f"banned format {fname}", {**base, fname: blob}, False))

    cases.append(("zip magic under allowlisted .md name",
                  {**base, "SMUGGLED.md": b"PK\x03\x04fake"}, False))

    failures = 0
    for label, files, expect_pass in cases:
        ok, _, problems = scan_zip(_mini_zip(files))
        verdict = "ok" if ok == expect_pass else "SELF-TEST FAILURE"
        if ok != expect_pass:
            failures += 1
        expected = "PASS" if expect_pass else "reject"
        got = "PASS" if ok else f"reject ({problems[0]})" if problems else "reject"
        print(f"[{verdict}] expected {expected:6s} <- {label}: {got}")
    print(f"self-test: {len(cases)} cases, {failures} failures "
          f"(scanner v{VERSION})")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    sys.exit(run_scan(sys.argv[1]))
