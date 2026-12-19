"""The SOUL runtime installer is retired (#4645): it deploys nothing and changes nothing.

The SOUL runtimes in config/agents/ are reference only. The 10 rules in fleet-ops
harness/AGENTS.md are installed into the provider instruction files by the fleet-ops
harness, so this repository's installer must never overwrite them.
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PROVIDER_FILES = [".claude/CLAUDE.md", ".codex/AGENTS.md", ".hermes/SOUL.md",
                  ".gemini/GEMINI.md", ".agy/SOUL.md"]


def bash_executable():
    candidates = [shutil.which("bash")]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.insert(0, str(Path(local) / "Programs/Git/usr/bin/bash.exe"))
    found = next((p for p in candidates if p and Path(p).is_file()), None)
    assert found, "Bash capability unavailable; installer coverage is not established"
    return found


@pytest.fixture
def installation(tmp_path):
    repo, user_root = tmp_path / "repo", tmp_path / "user"
    target = repo / "scripts/agents/install-soul-runtime.sh"
    target.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "scripts/agents/install-soul-runtime.sh", target)
    for provider in [".claude", ".codex", ".hermes", ".gemini", ".agy"]:
        (user_root / provider).mkdir(parents=True)
    (user_root / ".claude/CLAUDE.md").write_text("The 10 rules\n", encoding="utf-8")
    env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH", "TMPDIR")
           if key in os.environ}
    env.update(HOME=user_root.as_posix())
    return repo, user_root, env


def install(installation, cwd=None):
    repo, user_root, env = installation
    return subprocess.run([bash_executable(), str(repo / "scripts/agents/install-soul-runtime.sh")],
                          check=False, cwd=cwd or user_root, env=env, capture_output=True,
                          text=True, encoding="utf-8", timeout=30)


def snapshot(user_root):
    return sorted((p.relative_to(user_root).as_posix(), p.is_symlink(),
                   p.read_bytes() if p.is_file() else None)
                  for p in user_root.rglob("*"))


def test_retired_installer_changes_nothing(installation):
    _, user_root, _ = installation
    before = snapshot(user_root)
    result = install(installation)
    assert result.returncode == 0, result.stdout + result.stderr
    assert snapshot(user_root) == before
    assert (user_root / ".claude/CLAUDE.md").read_text(encoding="utf-8") == "The 10 rules\n"
    for relative in PROVIDER_FILES[1:]:
        assert not (user_root / relative).exists()


def test_retired_installer_summary_keeps_parseable_shape(installation):
    result = install(installation)
    assert "retired" in result.stdout
    assert "Summary: 0 created, 0 unchanged" in result.stdout
