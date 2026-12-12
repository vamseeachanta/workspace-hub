"""Raw agent output remains local in the proposed repository tree."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
RAW_PATHS = (
    "state/session-signals/", "state/reflect-history/",
    "state/learned-patterns.jsonl", ".planning/quick/*.out",
)


def git(*args, cwd=ROOT):
    env = {k: v for k, v in os.environ.items()
           if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")}
    return subprocess.run(["git", *args], cwd=cwd, env=env,
                          capture_output=True, text=True, check=True).stdout


def test_raw_logs_are_absent_from_proposed_tree():
    tracked = set(git("ls-files", "--", *RAW_PATHS).splitlines())
    removed = set(git("diff", "--name-only", "--diff-filter=D", "--", *RAW_PATHS).splitlines())
    assert tracked - removed == set()


def test_new_raw_output_is_ignored():
    paths = ["state/session-signals/future.jsonl", "state/reflect-history/future.md",
             "state/learned-patterns.jsonl", ".planning/quick/review-future.out"]
    ignored = git("check-ignore", "--no-index", "--", *paths).splitlines()
    assert ignored == paths


def test_reflection_writes_only_ignored_local_output(tmp_path):
    git("init", "--quiet", cwd=tmp_path)
    (tmp_path / ".gitignore").write_bytes((ROOT / ".gitignore").read_bytes())
    env = {k: v for k, v in os.environ.items()
           if k not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE")}
    command = ["bash", str(ROOT / "scripts/analysis/daily-reflect.sh"),
               "--workspace", str(tmp_path), "--date", "2026-12-12"]
    subprocess.run(command, env=env, check=True, capture_output=True)
    reports = list(tmp_path.rglob("2026-12-12.md"))
    assert len(reports) == 1
    relative = reports[0].relative_to(tmp_path).as_posix()
    assert relative == ".claude/state/reflect-history/2026-12-12.md"
    assert git("check-ignore", "--", relative, cwd=tmp_path).strip() == relative
    first = reports[0].read_bytes()
    again = subprocess.run(command, env=env, check=True, capture_output=True, text=True)
    assert "already exists" in again.stdout
    assert reports[0].read_bytes() == first
