"""Run the real scanner: our config must catch a planted key and pass clean text (#3552).

test_gitleaks_config.py checks the text of .gitleaks.toml. These tests check that
the pinned scanner, given that file, finds something. Without a scanner they skip;
the PR gate supplies one and sets REQUIRE_GITLEAKS=1, which turns the skip into a failure.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / ".gitleaks.toml"
# Made up, and joined at run time so that this file holds nothing a scanner matches.
PLANTED = "AKIA" + "Q3EGZ7XK" + "2MWVT5RB"
# The two ways the repository runs the scanner: the pre-commit hook on staged
# files, and scripts/security/secrets-scan.sh on history.
MODES = {
    "staged": ("protect", "--staged", "--verbose", "--redact", "--config"),
    "history": ("detect", "--redact", "--exit-code", "1", "--config"),
}


@pytest.fixture(scope="module")
def gitleaks() -> str:
    found = os.environ.get("GITLEAKS_BIN") or shutil.which("gitleaks")
    if not found:
        if os.environ.get("REQUIRE_GITLEAKS") == "1":
            pytest.fail("REQUIRE_GITLEAKS=1, but no gitleaks executable was supplied")
        pytest.skip("gitleaks is not installed on this host")
    return found


def _scan(gitleaks: str, repo: Path, mode: str, text: str, config: Path = CONFIG):
    def git(*args: str) -> None:
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
             "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
            cwd=repo, check=True, capture_output=True,
        )

    repo.mkdir()
    git("init", "--quiet", "--template=")
    git("commit", "--quiet", "--allow-empty", "-m", "start")
    (repo / "settings.py").write_text(text, encoding="utf-8")
    git("add", "settings.py")
    if mode == "history":
        git("commit", "--quiet", "-m", "add settings")
    return subprocess.run(
        [gitleaks, *MODES[mode], str(config)],
        cwd=repo, capture_output=True, text=True, timeout=60, check=False,
    )


@pytest.mark.parametrize("mode", MODES)
def test_planted_key_is_found(gitleaks, tmp_path, mode):
    result = _scan(gitleaks, tmp_path / "repo", mode, f'aws_key = "{PLANTED}"\n')
    output = result.stdout + result.stderr
    assert result.returncode == 1, output
    assert "leaks found: 1" in output
    assert PLANTED not in output


@pytest.mark.parametrize("mode", MODES)
def test_clean_text_passes(gitleaks, tmp_path, mode):
    result = _scan(gitleaks, tmp_path / "repo", mode, 'region = "us-east-1"\n')
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "no leaks found" in output


@pytest.mark.parametrize("mode", MODES)
def test_config_without_default_rules_finds_nothing(gitleaks, tmp_path, mode):
    """The original defect: it shows that the planted-key test can fail."""
    config = tmp_path / "allowlist-only.toml"
    config.write_text('[allowlist]\npaths = ["^none$"]\n', encoding="utf-8")
    result = _scan(gitleaks, tmp_path / "repo", mode, f'aws_key = "{PLANTED}"\n', config)
    assert result.returncode == 0, result.stdout + result.stderr
