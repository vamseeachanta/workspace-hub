"""The nightly learning run reads the shared learnings file (decision 2, 11 Dec 2026).

Raw agent logs stay on the machine that wrote them; what all machines have learned
arrives as learnings/agent-learnings.md in the private snapshot repository. These
tests use a synthetic file in a temporary directory.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("fcntl")  # the pipeline locks with fcntl (POSIX hosts)

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "comprehensive_learning_pipeline",
    ROOT / "scripts" / "analysis" / "comprehensive_learning_pipeline.py",
)
pipeline = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pipeline)

LEARNINGS = """# Agent learnings

Preamble text that is not an item.

## Rules

- [R-001] Run Python through the managed environment, never bare python3.
  - why: drift.
- [R-002] Reference the tracking issue in commit subjects.

## Lessons

- [L-001] Label-only tests pass when a sign convention flips.

## Patterns

- [P-001] Repeated re-edits of one file signal an unclear spec.

## Candidates

- [C-001] A hook that blocks absolute paths in scripts.
"""


@pytest.fixture
def learnings_file(tmp_path, monkeypatch):
    path = tmp_path / "learnings" / "agent-learnings.md"
    path.parent.mkdir()
    path.write_text(LEARNINGS, encoding="utf-8")
    monkeypatch.setenv("AGENT_LEARNINGS_FILE", str(path))
    return path


def test_loader_reads_only_item_lines(learnings_file):
    items = pipeline.load_shared_learnings()
    assert [i["id"] for i in items] == ["R-001", "R-002", "L-001", "P-001", "C-001"]
    assert items[0]["kind"] == "rules"
    assert items[2]["kind"] == "lessons"
    assert items[0]["text"].startswith("Run Python through")


def test_missing_file_gives_no_items(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENT_LEARNINGS_FILE", str(tmp_path / "absent.md"))
    assert pipeline.load_shared_learnings() == []
    status, _ = pipeline.phase_0_shared_learnings()
    assert status == "SKIP"


def test_default_path_is_the_private_snapshot_clone(tmp_path, monkeypatch):
    monkeypatch.delenv("AGENT_LEARNINGS_FILE", raising=False)
    monkeypatch.setenv("CLAUDE_MEMORY_SNAPSHOT_PRIVATE_CLONE", str(tmp_path / "clone"))
    assert Path(pipeline.shared_learnings_path()) == (
        tmp_path / "clone" / "learnings" / "agent-learnings.md"
    )


def test_phase_0_writes_a_local_index(learnings_file, tmp_path, monkeypatch):
    index = tmp_path / "state" / "shared-learnings-index.json"
    monkeypatch.setattr(pipeline, "STATE_DIR", str(index.parent))
    monkeypatch.setattr(pipeline, "SHARED_LEARNINGS_INDEX", str(index))
    status, notes = pipeline.phase_0_shared_learnings()
    assert status == "DONE"
    assert notes.startswith("5 shared learnings read")
    data = json.loads(index.read_text(encoding="utf-8"))
    assert len(data["items"]) == 5


def test_candidate_already_in_learnings_is_recognised(learnings_file):
    items = pipeline.load_shared_learnings()
    assert pipeline.covered_by_shared_learning("C-001", items)
    assert pipeline.covered_by_shared_learning(items[-1]["text"].upper(), items)
    assert pipeline.covered_by_shared_learning(
        "whole_candidate", [{"id": "C-002", "text": "Whole candidate"}]
    )
    for name in ("python", "commit", "blocks absolute paths", "bare_python3"):
        assert not pipeline.covered_by_shared_learning(name, items)
    assert not pipeline.covered_by_shared_learning("unrelated candidate name", items)
    assert not pipeline.covered_by_shared_learning("the", items)


def test_phase_7_reports_exact_matches_without_dropping_generic_names(
    learnings_file, tmp_path, monkeypatch
):
    candidates = tmp_path / "candidates"
    candidates.mkdir()
    (candidates / "skill-candidates.md").write_text(
        "- **python** — score: 0.9\n"
        "- **commit** — score: 0.9\n"
        "- **C-001** — score: 0.9\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(pipeline, "CANDIDATES_DIR", str(candidates))
    monkeypatch.setattr(pipeline, "STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setattr(pipeline, "CORRECTIONS_DIR", str(tmp_path / "corrections"))
    created = []
    monkeypatch.setattr(pipeline, "create_wrk_item", lambda **item: created.append(item))
    status, summary = pipeline.phase_7_action_candidates()
    assert status == "DONE"
    assert len(created) == 2
    assert "1 candidate skipped (shared learnings)" in summary
    assert any("python" in item["title"] for item in created)
    assert any("commit" in item["title"] for item in created)


def git_env():
    return {key: value for key, value in os.environ.items()
            if key not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")}


@pytest.mark.parametrize("relative", [
    "state/session-signals/future.jsonl",
    "state/reflect-history/2026-12-12.md",
    "state/learned-patterns.jsonl",
    ".planning/quick/review-9999-codex.out",
])
def test_raw_logs_are_ignored(relative):
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", "-q", relative],
        cwd=ROOT, env=git_env(), capture_output=True,
    )
    assert result.returncode == 0


def test_root_raw_logs_leave_the_working_tree():
    assert not list((ROOT / "state/session-signals").rglob("*.*"))
    assert not list((ROOT / "state/reflect-history").rglob("*.*"))
    assert not (ROOT / "state/learned-patterns.jsonl").exists()


def test_daily_reflect_writes_ignored_output_and_is_idempotent(tmp_path):
    workspace = tmp_path / "workspace"
    command = ["bash", str(ROOT / "scripts/analysis/daily-reflect.sh"),
               "--workspace", str(workspace), "--date", "2026-12-12"]
    first = subprocess.run(command, env=git_env(), capture_output=True)
    assert first.returncode == 0
    report = workspace / ".claude/state/reflect-history/2026-12-12.md"
    assert report.is_file()
    before = report.read_bytes()
    assert subprocess.run(command, env=git_env(), capture_output=True).returncode == 0
    assert report.read_bytes() == before
    assert not (workspace / "state/reflect-history").exists()


def test_daily_reflect_dry_run_creates_no_output(tmp_path):
    workspace = tmp_path / "workspace"
    result = subprocess.run(
        ["bash", str(ROOT / "scripts/analysis/daily-reflect.sh"),
         "--workspace", str(workspace), "--date", "2026-12-12", "--dry-run"],
        env=git_env(), capture_output=True,
    )
    assert result.returncode == 0
    assert not workspace.exists()
