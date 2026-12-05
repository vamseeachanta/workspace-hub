"""Counting of Gemini agy runs from ledger RESULT comments."""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "scripts/fleet/gemini_agy_runs.py"
spec = importlib.util.spec_from_file_location("gar", SRC)
gar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gar)


def c(day, body):
    return {"created_at": f"{day}T10:00:00Z", "body": body}


def test_counts_only_agy_result_comments():
    comments = [
        c("2026-12-04", "RESULT agy --model gemini-4-neon-high: ok"),
        c("2026-12-04", "**RESULT** agy review done"),
        c("2026-12-04", "PRE-LOG agy call"),
        c("2026-12-04", "RESULT codex run"),
        c("2026-12-03", "## RESULT gemini-4-neon review"),
    ]
    assert gar.count_by_day(comments) == {"2026-12-04": 2, "2026-12-03": 1}


def test_summarise_windows():
    at = dt.datetime(2026, 12, 4, 12, tzinfo=dt.timezone.utc)
    s = gar.summarise({"2026-12-04": 3, "2026-11-28": 2, "2026-11-27": 5}, at)
    assert s == {"runs_today": 3, "runs_last_7_days": 5}


def test_merge_is_idempotent(tmp_path, monkeypatch):
    import io, json, sys
    led = tmp_path / "l.json"
    led.write_text('{"per_day": {"2026-12-01": 2}}')
    payload = json.dumps([c("2026-12-04", "RESULT agy ok")])
    for _ in range(2):
        monkeypatch.setattr(sys, "stdin", io.StringIO(payload))
        assert gar.main(["--merge", str(led)]) == 0
    assert json.loads(led.read_text())["per_day"] == {"2026-12-01": 2, "2026-12-04": 1}


def run_cli(ledger, payload, *args):
    return subprocess.run([sys.executable, str(SRC), "--merge", str(ledger), *args],
                          input=payload, text=True, capture_output=True, timeout=10)


def test_cli_reads_all_paginated_arrays(tmp_path):
    ledger = tmp_path / "counts.json"
    payload = "\n".join(json.dumps([c("2026-12-04", "RESULT agy ok")]) for _ in range(2))
    result = run_cli(ledger, payload)
    assert result.returncode == 0, result.stderr
    assert json.loads(ledger.read_text())["per_day"] == {"2026-12-04": 2}


@pytest.mark.parametrize("original", ['{broken', '[]', '{"per_day": []}',
                                      '{"per_day": {"2026-12-04": -1}}'])
def test_cli_rejects_malformed_existing_ledger_without_writing(tmp_path, original):
    ledger = tmp_path / "counts.json"
    ledger.write_text(original)
    result = run_cli(ledger, json.dumps([c("2026-12-04", "RESULT agy ok")]))
    assert result.returncode != 0
    assert ledger.read_text() == original


def test_complete_empty_collection_records_verified_zero(tmp_path):
    ledger = tmp_path / "counts.json"
    args = ("--complete-since", "2026-11-28", "--collected-at", "2026-12-04T12:00:00Z")
    result = run_cli(ledger, '[]\n[]', *args)
    assert result.returncode == 0, result.stderr
    data = json.loads(ledger.read_text())
    assert data["coverage_start"] == "2026-11-28"
    assert data["last_complete_collection_at"] == "2026-12-04T12:00:00+00:00"
    assert data["per_day"] == {}


def test_complete_collection_replaces_window_and_partial_invalidates_coverage(tmp_path):
    ledger = tmp_path / "counts.json"
    ledger.write_text(json.dumps({"per_day": {"2026-11-27": 2, "2026-12-04": 8}}))
    args = ("--complete-since", "2026-11-28", "--collected-at", "2026-12-04T12:00:00Z")
    assert run_cli(ledger, '[]', *args).returncode == 0
    assert json.loads(ledger.read_text())["per_day"] == {"2026-11-27": 2}
    assert run_cli(ledger, '[]').returncode == 0
    assert "last_complete_collection_at" not in json.loads(ledger.read_text())


@pytest.mark.parametrize("payload", ['', '[1]', '{}', '[]\n{broken'])
def test_invalid_input_preserves_ledger(tmp_path, payload):
    ledger = tmp_path / "counts.json"
    original = '{"per_day": {"2026-12-01": 2}}'
    ledger.write_text(original)
    assert run_cli(ledger, payload).returncode != 0
    assert ledger.read_text() == original


def test_partial_merge_keeps_stored_day_counts(tmp_path):
    """A partial input (no --complete-since) never replaces a stored day count; it only adds new days."""
    ledger = tmp_path / "counts.json"
    ledger.write_text(json.dumps({"per_day": {"2026-12-04": 8, "2026-12-01": 2}}))
    payload = json.dumps([c("2026-12-04", "RESULT agy ok"), c("2026-12-05", "RESULT agy ok"),
                          c("2026-12-05", "RESULT agy ok")])
    result = run_cli(ledger, payload)
    assert result.returncode == 0, result.stderr
    data = json.loads(ledger.read_text())
    assert data["per_day"] == {"2026-12-01": 2, "2026-12-04": 8, "2026-12-05": 2}
    assert "last_complete_collection_at" not in data and "coverage_start" not in data


def test_complete_merge_still_replaces_the_window(tmp_path):
    ledger = tmp_path / "counts.json"
    ledger.write_text(json.dumps({"per_day": {"2026-12-04": 8}}))
    args = ("--complete-since", "2026-12-04", "--collected-at", "2026-12-04T23:00:00Z")
    assert run_cli(ledger, json.dumps([c("2026-12-04", "RESULT agy ok")]), *args).returncode == 0
    assert json.loads(ledger.read_text())["per_day"] == {"2026-12-04": 1}
