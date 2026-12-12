"""The nightly learning run reads the shared learnings file (decision of 11 Dec 2026).

Raw agent logs stay on the machine that wrote them; what all machines have learned
arrives as learnings/agent-learnings.md in the private snapshot repository. These
tests use a synthetic file in a temporary directory.
"""
from __future__ import annotations

import importlib.util
import json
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
    assert not pipeline.covered_by_shared_learning("blocks absolute paths", items)
    assert not pipeline.covered_by_shared_learning("bare_python3", items)
    assert not pipeline.covered_by_shared_learning("unrelated candidate name", items)
    assert not pipeline.covered_by_shared_learning("the", items)


def test_candidates_match_only_ids_or_entire_normalised_names(learnings_file):
    items = pipeline.load_shared_learnings()
    assert pipeline.covered_by_shared_learning("c_001", items)
    assert pipeline.covered_by_shared_learning("A_hook_that_blocks_absolute_paths_in_scripts.", items)
    assert not pipeline.covered_by_shared_learning("python", items)
    assert not pipeline.covered_by_shared_learning("commit", items)
    assert not pipeline.covered_by_shared_learning("", items)


def test_phase_7_counts_shared_matches(learnings_file, tmp_path, monkeypatch):
    candidates = tmp_path / "candidates"
    candidates.mkdir()
    (candidates / "skill-candidates.md").write_text(
        "- **C-001** — 3 occurrences\n- **python** — 3 occurrences\n"
    )
    monkeypatch.setattr(pipeline, "CANDIDATES_DIR", str(candidates))
    monkeypatch.setattr(pipeline, "STATE_DIR", str(tmp_path))
    monkeypatch.setattr(pipeline, "CORRECTIONS_DIR", str(tmp_path / "corrections"))
    created = []
    monkeypatch.setattr(pipeline, "create_wrk_item", lambda **kwargs: created.append(kwargs))
    status, summary = pipeline.phase_7_action_candidates()
    assert status == "DONE"
    assert len(created) == 1
    assert "python" in created[0]["title"]
    assert "1 candidates skipped (shared learnings)" in summary
