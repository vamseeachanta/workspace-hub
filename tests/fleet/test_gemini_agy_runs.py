"""Counting of Gemini agy runs from ledger RESULT comments."""
from __future__ import annotations

import datetime as dt
import importlib.util
from pathlib import Path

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
