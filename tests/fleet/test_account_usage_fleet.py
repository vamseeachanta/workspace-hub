"""Aggregation and recommendation logic of scripts/fleet/collect_account_usage_fleet.py."""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FLEET = REPO / "scripts/fleet/collect_account_usage_fleet.py"
PROBE = REPO / "scripts/ai/assessment/collect-account-usage.py"

spec = importlib.util.spec_from_file_location("fleet_usage", FLEET)
fleet = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fleet)

AT = dt.datetime(2026, 9, 26, 12, 0, tzinfo=dt.timezone.utc)


def cfg() -> dict:
    return {
        "accounts": {
            "claude-owner": {"provider": "claude", "holder": "owner", "fingerprint": None},
            "claude-professional": {"provider": "claude", "holder": "colleague", "fingerprint": "aaaaaaaaaaaa"},
            "codex-owner": {"provider": "codex", "holder": "owner", "fingerprint": None},
            "codex-professional": {"provider": "codex", "holder": "colleague", "fingerprint": None},
        },
        "hosts": {
            "ace-linux-1": {"claude": "claude-owner", "codex": "codex-owner"},
            "ace-linux-2": {"claude": "claude-owner", "codex": "codex-owner"},
            "ace-win-2": {"claude": "claude-professional", "codex": "codex-professional"},
            "ace-win-1": {"claude": "claude-professional", "codex": "codex-professional"},
        },
        "policy": {"tight_headroom_pct": 10, "switch_margin_pct": 15, "max_sample_age_hours": 12},
    }


def rec(host, captured, claude=None, codex=None, reachable=True):
    r = {"host": host, "reachable": reachable, "captured_at": captured, "providers": {}}
    if claude is not None:
        r["providers"]["claude"] = {"provider": "claude", **claude}
    if codex is not None:
        r["providers"]["codex"] = {"provider": "codex", **codex}
    return r


def test_freshest_sample_per_account_and_recommendation():
    records = [
        rec("ace-linux-1", "2026-09-26T11:00:00+00:00",
            claude={"source": "oauth-api", "week_pct": 70, "five_hour_pct": 20, "fingerprint": "111111111111"},
            codex={"source": "app-server-live", "week_pct": 85, "five_hour_pct": 5, "fingerprint": "222222222222"}),
        rec("ace-linux-2", "2026-09-26T11:30:00+00:00",
            claude={"source": "oauth-api", "week_pct": 72, "five_hour_pct": 25, "fingerprint": "111111111111"}),
        rec("ace-win-2", "2026-09-26T11:20:00+00:00",
            claude={"source": "oauth-api", "week_pct": 30, "five_hour_pct": 0, "fingerprint": "aaaaaaaaaaaa"},
            codex={"source": "local-session-rate-limits", "week_pct": 40, "fingerprint": "bbbbbbbbbbbb"}),
        rec("ace-win-1", "", reachable=False),
    ]
    agg = fleet.aggregate(cfg(), records, AT)
    owner = agg["accounts"]["claude-owner"]
    assert owner["sampled_on"] == "ace-linux-2"  # freshest wins
    assert owner["week_pct"] == 72 and owner["headroom_pct"] == 28.0
    assert owner["reachable_hosts"] == ["ace-linux-1", "ace-linux-2"]
    prof = agg["accounts"]["claude-professional"]
    assert prof["headroom_pct"] == 70.0 and prof["fingerprint"] == "aaaaaaaaaaaa"
    assert agg["recommendation"]["claude"]["account"] == "claude-professional"
    assert agg["recommendation"]["claude"]["hosts"] == ["ace-win-2"]  # ace-win-1 unreachable
    assert agg["recommendation"]["claude"]["alternative"]["account"] == "claude-owner"
    assert "note" not in agg["recommendation"]["claude"]  # 70 vs 28: clear margin
    assert agg["recommendation"]["codex"]["account"] == "codex-professional"
    assert agg["hosts"]["ace-win-1"]["reachable"] is False
    assert not agg["warnings"]


def test_near_equal_accounts_carry_stay_note_and_tight_flag():
    records = [
        rec("ace-linux-1", "2026-09-26T11:00:00+00:00",
            claude={"source": "oauth-api", "week_pct": 92, "fingerprint": "111111111111"}),
        rec("ace-win-2", "2026-09-26T11:00:00+00:00",
            claude={"source": "oauth-api", "week_pct": 95, "fingerprint": "aaaaaaaaaaaa"}),
    ]
    agg = fleet.aggregate(cfg(), records, AT)
    assert agg["accounts"]["claude-owner"]["tight"] is True
    assert agg["recommendation"]["claude"]["account"] == "claude-owner"
    assert "defer marathons" in agg["recommendation"]["claude"]["note"]


def test_fingerprint_mismatch_and_stale_sample_are_excluded_with_warnings():
    records = [
        rec("ace-win-2", "2026-09-26T11:00:00+00:00",
            claude={"source": "oauth-api", "week_pct": 10, "fingerprint": "cccccccccccc"}),  # not the professional seat
        rec("ace-linux-1", "2026-09-25T20:00:00+00:00",  # 16h old
            claude={"source": "oauth-api", "week_pct": 50, "fingerprint": "111111111111"}),
    ]
    agg = fleet.aggregate(cfg(), records, AT)
    assert agg["accounts"]["claude-professional"]["source"] == "unavailable"
    assert agg["accounts"]["claude-owner"]["source"] == "unavailable"
    assert agg["recommendation"]["claude"]["account"] is None
    assert any("differs" in w for w in agg["warnings"])
    assert any("older" in w for w in agg["warnings"])


def test_unavailable_probe_is_reported_per_host_not_as_usage():
    records = [rec("ace-linux-1", "2026-09-26T11:00:00+00:00",
                   claude={"source": "unavailable", "error": "http 401"},
                   codex={"source": "app-server-live", "week_pct": 12})]
    agg = fleet.aggregate(cfg(), records, AT)
    assert agg["hosts"]["ace-linux-1"]["unavailable"] == {"claude": "http 401"}
    assert agg["accounts"]["codex-owner"]["headroom_pct"] == 88.0
    md = fleet.render_md(agg)
    assert "codex-owner" in md and "http 401" in md


def test_probe_runs_offline_and_prints_no_secrets(tmp_path):
    claude_dir = tmp_path / "claude"
    claude_dir.mkdir()
    (claude_dir / ".credentials.json").write_text(json.dumps(
        {"claudeAiOauth": {"accessToken": "sk-ant-oat-SECRET", "subscriptionType": "max", "expiresAt": 4102444800000}}))
    (claude_dir / ".claude.json").write_text(json.dumps({"oauthAccount": {"emailAddress": "someone@example.com"}}))
    codex_home = tmp_path / "codex"
    codex_home.mkdir()
    (codex_home / "auth.json").write_text(json.dumps({"tokens": {"id_token": "x.e30.y"}}))
    proc = subprocess.run([sys.executable, str(PROBE), "--json", "--no-live", "--host", "test-1",
                           "--claude-config-dir", str(claude_dir), "--codex-home", str(codex_home)],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert "SECRET" not in out and "example.com" not in out and str(tmp_path) not in out
    data = json.loads(out)
    assert data["host"] == "test-1"
    assert data["providers"]["claude"]["fingerprint"] == fleet_fp("someone@example.com")
    assert data["providers"]["claude"]["source"] == "unavailable"
    assert data["providers"]["claude"]["tier"] == "max"
    assert data["providers"]["codex"]["source"] == "unavailable"


def fleet_fp(email: str) -> str:
    import hashlib
    return hashlib.sha256(email.lower().encode()).hexdigest()[:12]


@pytest.mark.parametrize("path", [FLEET, PROBE])
def test_scripts_compile(path):
    subprocess.run([sys.executable, "-m", "py_compile", str(path)], check=True)


def test_remote_launcher_probes_interpreter_execution_not_presence():
    # Windows Git Bash: the Microsoft Store python3 redirector stub passes
    # `command -v python3` but exits 49 "Python was not found". The launcher
    # must verify the interpreter actually executes, not that it is on PATH.
    assert 'python3 -c' in fleet.REMOTE_CMD
    assert 'command -v python3' not in fleet.REMOTE_CMD


def test_expired_weekly_window_is_dropped_and_live_source_outranks_session_log():
    # Seen 2026-09-26: ace-linux-2's codex session log carried "1% used, resets
    # 2026-08-21" (five weeks stale) and was chosen over ace-linux-1's live answer
    # because the probe's captured_at was newer. Live must win, and a window whose
    # reset is in the past is not a sample.
    records = [
        rec("ace-linux-1", "2026-09-26T11:00:00+00:00",
            codex={"source": "app-server-live", "week_pct": 40,
                   "week_resets_at": "2026-10-01T16:57:33+00:00", "fingerprint": "222222222222"}),
        rec("ace-linux-2", "2026-09-26T11:30:00+00:00",  # captured later, but stale content
            codex={"source": "local-session-rate-limits", "week_pct": 1, "sampled_at": "2026-08-20T09:00:00+00:00",
                   "week_resets_at": "2026-08-21T11:50:27+00:00", "fingerprint": "222222222222"}),
    ]
    agg = fleet.aggregate(cfg(), records, AT)
    owner = agg["accounts"]["codex-owner"]
    assert owner["sampled_on"] == "ace-linux-1"
    assert owner["week_pct"] == 40 and owner["source"] == "app-server-live"
    assert any("ace-linux-2: codex sample's weekly window reset" in w for w in agg["warnings"])


def test_live_source_outranks_newer_session_log_even_when_both_windows_are_current():
    records = [
        rec("ace-linux-1", "2026-09-26T11:00:00+00:00",
            codex={"source": "app-server-live", "week_pct": 40, "week_resets_at": "2026-10-01T00:00:00+00:00"}),
        rec("ace-linux-2", "2026-09-26T11:30:00+00:00",
            codex={"source": "local-session-rate-limits", "week_pct": 35, "sampled_at": "2026-09-26T11:20:00+00:00",
                   "week_resets_at": "2026-10-01T00:00:00+00:00"}),
    ]
    agg = fleet.aggregate(cfg(), records, AT)
    assert agg["accounts"]["codex-owner"]["sampled_on"] == "ace-linux-1"
    assert not agg["warnings"]


def test_two_session_log_samples_rank_by_their_own_sampled_at_not_probe_time():
    records = [
        rec("ace-linux-1", "2026-09-26T11:00:00+00:00",  # probed earlier, sampled later
            codex={"source": "local-session-rate-limits", "week_pct": 30, "sampled_at": "2026-09-26T10:50:00+00:00",
                   "week_resets_at": "2026-10-01T00:00:00+00:00"}),
        rec("ace-linux-2", "2026-09-26T11:30:00+00:00",  # probed later, sampled earlier
            codex={"source": "local-session-rate-limits", "week_pct": 20, "sampled_at": "2026-09-25T10:00:00+00:00",
                   "week_resets_at": "2026-10-01T00:00:00+00:00"}),
    ]
    agg = fleet.aggregate(cfg(), records, AT)
    assert agg["accounts"]["codex-owner"]["sampled_on"] == "ace-linux-1"
    assert agg["accounts"]["codex-owner"]["week_pct"] == 30


# Gemini subscription counts do not establish quota usage.

def test_gemini_counts_are_not_quota_measurements():
    c = cfg()
    c["accounts"]["gemini-maintainer"] = {"provider": "gemini", "holder": "maintainer", "access": "full",
                                         "hosts": ["synthetic-host"], "model": "gemini-4-neon-high"}
    ledger = {"per_day": {"2026-09-26": 11, "2026-09-22": 4, "2026-09-10": 99},
              "coverage_start": "2026-09-20", "last_complete_collection_at": AT.isoformat()}
    agg = fleet.aggregate(c, [], AT, gemini_ledger=ledger)
    g = agg["accounts"]["gemini-maintainer"]
    assert g["measured"] is False
    assert g["status"] == "counted-only"
    assert g["headroom_pct"] is None and g["week_pct"] is None
    assert g["runs_today"] == 11
    assert g["runs_last_7_days"] == 15
    assert "gemini" not in agg["recommendation"]
    assert "gemini-maintainer" in fleet.render_md(agg)


def test_gemini_without_ledger_is_not_reported():
    c = cfg()
    c["accounts"]["gemini-maintainer"] = {"provider": "gemini", "holder": "maintainer"}
    agg = fleet.aggregate(c, [], AT)
    g = agg["accounts"]["gemini-maintainer"]
    assert g["status"] == "not-reported" and g["runs_today"] is None
    assert g["runs_last_7_days"] is None
    assert "| unavailable | unavailable |" in fleet.render_md(agg)


@pytest.mark.parametrize("ledger, today, week", [
    ({"per_day": {"2026-09-01": 5}}, None, None),
    ({"per_day": {}, "coverage_start": "2026-09-20",
      "last_complete_collection_at": "2026-09-25T23:00:00Z"}, None, None),
    ({"per_day": {}, "coverage_start": "2026-09-26",
      "last_complete_collection_at": AT.isoformat()}, 0, None),
    ({"per_day": {}, "coverage_start": "2026-09-20",
      "last_complete_collection_at": AT.isoformat()}, 0, 0),
    ({"per_day": {}, "coverage_start": "2026-09-20",
      "last_complete_collection_at": "2026-09-27T12:00:00Z"}, None, None),
])
def test_count_coverage_through_renderer(ledger, today, week):
    config = {"accounts": {"gemini-maintainer": {"provider": "gemini"}}, "hosts": {}}
    agg = fleet.aggregate(config, [], AT, gemini_ledger=ledger)
    row = agg["accounts"]["gemini-maintainer"]
    assert row["runs_today"] == today and row["runs_last_7_days"] == week
    cells = ["unavailable" if n is None else str(n) for n in (today, week)]
    assert f"| {cells[0]} | {cells[1]} |" in fleet.render_md(agg)


@pytest.mark.parametrize("content", [None, '{broken', '{"per_day": {}}'])
def test_collector_writes_unavailable_counts_offline(tmp_path, monkeypatch, content):
    config = {"accounts": {"gemini-maintainer": {"provider": "gemini"}}, "hosts": {}}
    ledger = tmp_path / "counts.json"
    if content is not None:
        ledger.write_text(content)
    monkeypatch.setattr(fleet, "load_config", lambda _: config)
    monkeypatch.setattr(fleet.fsl, "load_map", lambda _: {})
    monkeypatch.setattr(fleet, "assert_publishable", lambda *_: None)
    monkeypatch.setattr(fleet, "DEFAULT_GEMINI_LEDGER", ledger)
    output, markdown = tmp_path / "usage.json", tmp_path / "usage.md"
    assert fleet.main(["--out", str(output), "--md", str(markdown)]) == 0
    row = json.loads(output.read_text())["accounts"]["gemini-maintainer"]
    assert row["runs_today"] is None and row["runs_last_7_days"] is None
    assert "| unavailable | unavailable |" in markdown.read_text()
