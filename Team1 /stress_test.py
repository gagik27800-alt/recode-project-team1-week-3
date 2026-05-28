"""
Stress tests for large datasets and long sessions.
Run directly:  python stress_test.py
Or via pytest: pytest stress_test.py -v
"""

import json
import time
import random
import string
import tempfile
import pytest
from pathlib import Path
from collections import defaultdict

from models import Category, Status
from validator import validate_csv
from scanner import scan_ticket
from detector import check_suspicious
from session import (
    append_to_session, load_session, save_session,
    append_to_run, load_run, save_run, SESSION_FILE,
)
from reports import lookup_code
from replay import replay_session


# ------------------------------------------------------------------ #
#  Helpers                                                             #
# ------------------------------------------------------------------ #

def _make_code() -> str:
    """Generates a valid 12-digit numeric ticket code."""
    return "".join(random.choices(string.digits, k=12))


def _make_csv(path: Path, n: int, categories=None):
    """Writes a CSV with n unique valid tickets."""
    categories = categories or [c.value for c in Category]
    statuses   = [Status.VALID.value] * 8 + [Status.USED.value, Status.EXPIRED.value]

    codes = set()
    while len(codes) < n:
        codes.add(_make_code())

    with open(path, "w") as f:
        f.write("code,category,status\n")
        for code in codes:
            cat    = random.choice(categories)
            status = random.choice(statuses)
            f.write(f"{code},{cat},{status}\n")


def _make_session(n: int) -> list:
    """Returns a list of n synthetic session entries."""
    decisions = ["ACCEPTED", "REJECTED"]
    reasons   = ["Valid scan", "Already used", "Capacity reached",
                 "Invalid code format (must be 12 digits)", "Code not found in database"]
    entries = []
    for _ in range(n):
        entries.append({
            "timestamp": "2026-05-20T19:41:04.285904",
            "code":      _make_code(),
            "decision":  random.choice(decisions),
            "reason":    random.choice(reasons),
        })
    return entries


def _elapsed(fn, *args, **kwargs):
    """Calls fn and returns (result, elapsed_seconds)."""
    t0  = time.perf_counter()
    res = fn(*args, **kwargs)
    return res, time.perf_counter() - t0


# ------------------------------------------------------------------ #
#  Thresholds                                                          #
# ------------------------------------------------------------------ #

LARGE_CSV_ROWS      = 50_000
LARGE_SESSION_ROWS  = 10_000
SCAN_BATCH_SIZE     = 5_000

MAX_CSV_LOAD_S      = 5.0
MAX_SCAN_BATCH_S    = 10.0
MAX_DETECTOR_S      = 1.0
MAX_LOOKUP_S        = 2.0
MAX_SESSION_WRITE_S = 3.0
MAX_SESSION_READ_S  = 2.0
MAX_REPLAY_S        = 5.0


# ------------------------------------------------------------------ #
#  Dataset / validator tests                                           #
# ------------------------------------------------------------------ #

class TestLargeDataset:

    def test_csv_loads_within_time(self, tmp_path):
        csv = tmp_path / "big.csv"
        _make_csv(csv, LARGE_CSV_ROWS)
        _, elapsed = _elapsed(validate_csv, str(csv))
        assert elapsed < MAX_CSV_LOAD_S, (
            f"validate_csv took {elapsed:.2f}s on {LARGE_CSV_ROWS} rows "
            f"(limit {MAX_CSV_LOAD_S}s)"
        )

    def test_csv_row_count_preserved(self, tmp_path):
        csv = tmp_path / "big.csv"
        _make_csv(csv, LARGE_CSV_ROWS)
        df = validate_csv(str(csv))
        assert len(df) == LARGE_CSV_ROWS

    def test_csv_no_duplicate_codes(self, tmp_path):
        csv = tmp_path / "big.csv"
        _make_csv(csv, LARGE_CSV_ROWS)
        df = validate_csv(str(csv))
        assert df["code"].duplicated().sum() == 0

    def test_csv_all_statuses_valid(self, tmp_path):
        csv = tmp_path / "big.csv"
        _make_csv(csv, LARGE_CSV_ROWS)
        df  = validate_csv(str(csv))
        allowed = {s.value for s in Status}
        assert set(df["status"].unique()).issubset(allowed)


# ------------------------------------------------------------------ #
#  Scanner throughput tests                                            #
# ------------------------------------------------------------------ #

class TestScannerThroughput:

    def test_batch_scan_within_time(self, tmp_path):
        csv = tmp_path / "batch.csv"
        _make_csv(csv, SCAN_BATCH_SIZE)
        df    = validate_csv(str(csv))
        codes = df[df["status"] == Status.VALID.value]["code"].tolist()

        _, elapsed = _elapsed(
            lambda: [scan_ticket(c, df) for c in codes[:SCAN_BATCH_SIZE]]
        )
        assert elapsed < MAX_SCAN_BATCH_S, (
            f"Scanning {SCAN_BATCH_SIZE} tickets took {elapsed:.2f}s "
            f"(limit {MAX_SCAN_BATCH_S}s)"
        )

    def test_scan_invalid_codes_bulk(self, tmp_path):
        csv = tmp_path / "base.csv"
        _make_csv(csv, 100)
        df      = validate_csv(str(csv))
        results = [scan_ticket("INVALID", df) for _ in range(1000)]
        assert all(r["decision"] == "REJECTED" for r in results)

    def test_duplicate_scan_rejected(self, tmp_path):
        csv = tmp_path / "dup.csv"
        _make_csv(csv, 10)
        df    = validate_csv(str(csv))
        valid = df[df["status"] == Status.VALID.value]
        if valid.empty:
            pytest.skip("No valid tickets generated.")
        code = valid.iloc[0]["code"]
        r1   = scan_ticket(code, df)
        r2   = scan_ticket(code, df)
        assert r1["decision"] == "ACCEPTED"
        assert r2["decision"] == "REJECTED"
        assert "already used" in r2["reason"].lower()

    def test_scan_results_account_for_all_inputs(self, tmp_path):
        csv = tmp_path / "all.csv"
        _make_csv(csv, 200)
        df      = validate_csv(str(csv))
        codes   = df["code"].tolist()
        results = [scan_ticket(c, df) for c in codes]
        assert len(results) == len(codes)
        assert all("decision" in r for r in results)


# ------------------------------------------------------------------ #
#  Session persistence tests                                           #
# ------------------------------------------------------------------ #

class TestSessionPersistence:

    def test_write_large_session(self, tmp_path, monkeypatch):
        target = str(tmp_path / "session.json")
        monkeypatch.setattr("session.SESSION_FILE", target)
        entries = _make_session(LARGE_SESSION_ROWS)

        _, elapsed = _elapsed(save_session, entries)
        assert elapsed < MAX_SESSION_WRITE_S, (
            f"save_session took {elapsed:.2f}s for {LARGE_SESSION_ROWS} entries"
        )

    def test_read_large_session(self, tmp_path, monkeypatch):
        target = str(tmp_path / "session.json")
        monkeypatch.setattr("session.SESSION_FILE", target)
        entries = _make_session(LARGE_SESSION_ROWS)
        save_session(entries)

        loaded, elapsed = _elapsed(load_session)
        assert elapsed < MAX_SESSION_READ_S
        assert len(loaded) == LARGE_SESSION_ROWS

    def test_session_entries_intact_after_roundtrip(self, tmp_path, monkeypatch):
        target = str(tmp_path / "session.json")
        monkeypatch.setattr("session.SESSION_FILE", target)
        entries = _make_session(500)
        save_session(entries)
        loaded = load_session()
        assert loaded == entries

    def test_named_run_roundtrip(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        entries = _make_session(1_000)
        save_run("stress_run", entries)
        loaded = load_run("stress_run")
        assert loaded == entries

    def test_append_does_not_corrupt(self, tmp_path, monkeypatch):
        target = str(tmp_path / "session.json")
        monkeypatch.setattr("session.SESSION_FILE", target)
        base = _make_session(100)
        save_session(base)
        extra = {"timestamp": "2026-01-01T00:00:00",
                 "code": "000000000001", "decision": "ACCEPTED", "reason": ""}
        append_to_session(extra)
        loaded = load_session()
        assert len(loaded) == 101
        assert loaded[-1]["code"] == "000000000001"


# ------------------------------------------------------------------ #
#  Detector performance tests                                          #
# ------------------------------------------------------------------ #

class TestDetectorPerformance:

    def test_check_suspicious_large_history(self):
        entries = _make_session(LARGE_SESSION_ROWS)
        _, elapsed = _elapsed(check_suspicious, entries)
        assert elapsed < MAX_DETECTOR_S, (
            f"check_suspicious took {elapsed:.2f}s on {LARGE_SESSION_ROWS} entries"
        )

    def test_detector_finds_repeated_code(self):
        entries = [
            {"timestamp": "2026-05-20T19:41:00", "code": "123456789012",
             "decision": "REJECTED", "reason": "Code not found"}
        ] * 5
        warnings = check_suspicious(entries)
        assert any("123456789012" in w for w in warnings)

    def test_detector_finds_near_match(self):
        entries = [
            {"timestamp": "2026-05-20T19:41:00",
             "code": f"1234{i:08d}", "decision": "REJECTED",
             "reason": "Code not found"}
            for i in range(5)
        ]
        warnings = check_suspicious(entries)
        assert any("Near-matching" in w for w in warnings)

    def test_detector_no_false_positive_on_clean_session(self):
        entries = [
            {"timestamp": "2026-05-20T19:41:00",
             "code": _make_code(), "decision": "ACCEPTED", "reason": "Valid scan"}
            for _ in range(50)
        ]
        warnings = check_suspicious(entries)
        # accepted scans should not trigger failure-based rules
        failure_warnings = [w for w in warnings if "rejected" in w.lower()
                            or "failed" in w.lower() or "suspicious" in w.lower()]
        assert len(failure_warnings) == 0


# ------------------------------------------------------------------ #
#  Lookup performance                                                  #
# ------------------------------------------------------------------ #

class TestLookupPerformance:

    def test_lookup_across_large_session(self, tmp_path, monkeypatch, capsys):
        target = str(tmp_path / "session.json")
        monkeypatch.setattr("session.SESSION_FILE", target)
        monkeypatch.chdir(tmp_path)

        entries  = _make_session(LARGE_SESSION_ROWS)
        needle   = entries[LARGE_SESSION_ROWS // 2]["code"]
        # make sure needle appears multiple times
        for e in entries[::100]:
            e["code"] = needle
        save_session(entries)

        _, elapsed = _elapsed(lookup_code, needle)
        assert elapsed < MAX_LOOKUP_S, (
            f"lookup_code took {elapsed:.2f}s across {LARGE_SESSION_ROWS} entries"
        )

    def test_lookup_missing_code_graceful(self, tmp_path, monkeypatch, capsys):
        target = str(tmp_path / "session.json")
        monkeypatch.setattr("session.SESSION_FILE", target)
        monkeypatch.chdir(tmp_path)
        save_session(_make_session(100))
        lookup_code("000000000000")   # should print "not found", not raise
        out = capsys.readouterr().out
        assert "No history found" in out


# ------------------------------------------------------------------ #
#  Replay performance                                                  #
# ------------------------------------------------------------------ #

class TestReplayPerformance:

    def test_replay_large_session_non_interactive(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        entries = _make_session(LARGE_SESSION_ROWS)
        save_run("big_run", entries)

        _, elapsed = _elapsed(replay_session, "big_run", step=False)
        assert elapsed < MAX_REPLAY_S, (
            f"replay_session took {elapsed:.2f}s on {LARGE_SESSION_ROWS} entries"
        )

    def test_replay_empty_run_graceful(self, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        replay_session("nonexistent_run", step=False)
        out = capsys.readouterr().out
        assert "No entries found" in out


# ------------------------------------------------------------------ #
#  Entry point                                                         #
# ------------------------------------------------------------------ #

if __name__ == "__main__":
    import subprocess, sys
    subprocess.run([sys.executable, "-m", "pytest", __file__, "-v"], check=False)