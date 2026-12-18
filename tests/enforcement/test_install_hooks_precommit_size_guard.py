"""The pre-commit state-file size guard must run, not sit below `exit 0` (#2723)."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
GUARD = "check-state-file-size-precommit.sh"
DEAD_BLOCK = (
    f'if [[ -f "${{REPO_ROOT}}/.claude/hooks/{GUARD}" ]]; then\n'
    f'  bash "${{REPO_ROOT}}/.claude/hooks/{GUARD}" || exit 1\n'
    "fi\n"
)
HEADER = '#!/usr/bin/env bash\nREPO_ROOT="$(git rev-parse --show-toplevel)"\n'


def _git_env() -> dict[str, str]:
    return {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}


def _run_installer(repo: Path) -> None:
    result = subprocess.run(
        ["bash", "scripts/enforcement/install-hooks.sh"],
        cwd=repo, capture_output=True, text=True, env=_git_env(),
    )
    assert result.returncode == 0, result.stdout + result.stderr


def _install(tmp_path: Path, pre_commit: str) -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    enforcement = repo / "scripts/enforcement"
    enforcement.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, env=_git_env())
    for name in ("install-hooks.sh", "enforcement-env.sh"):
        shutil.copy2(REPO_ROOT / "scripts/enforcement" / name, enforcement / name)
    guard = repo / ".claude/hooks" / GUARD
    guard.parent.mkdir(parents=True)
    guard.write_text("#!/usr/bin/env bash\necho GUARD-RAN\nexit 1\n", encoding="utf-8", newline="\n")
    hook = repo / ".git/hooks/pre-commit"
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(pre_commit, encoding="utf-8", newline="\n")
    hook.chmod(0o755)
    _run_installer(repo)
    return repo, hook


@pytest.mark.parametrize(
    "body",
    [HEADER + "exit 0\n", HEADER + "exit 0\n\n" + DEAD_BLOCK, HEADER],
    ids=["ends-with-exit", "dead-block-from-old-installer", "no-exit"],
)
def test_size_guard_runs_before_exit(tmp_path: Path, body: str) -> None:
    repo, hook = _install(tmp_path, body)
    result = subprocess.run(
        ["bash", str(hook)], cwd=repo, capture_output=True, text=True, env=_git_env(),
    )
    assert "GUARD-RAN" in result.stdout
    assert result.returncode == 1


def test_second_install_does_not_add_another_copy(tmp_path: Path) -> None:
    repo, hook = _install(tmp_path, HEADER + "exit 0\n")
    before = hook.read_text(encoding="utf-8")
    _run_installer(repo)
    assert hook.read_text(encoding="utf-8") == before
    assert before.count(f"hooks/{GUARD}") == 2  # one guard block names the file twice
