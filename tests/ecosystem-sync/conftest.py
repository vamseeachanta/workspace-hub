"""Build the small local git repositories the signal tests read (#2414)."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

REPOS = Path(__file__).resolve().parent / "fixtures" / "repos"
REQUIRED = (
    "repo-with-release/.git",
    "repo-with-casestudy/.git",
    "repo-with-readme/README.md",
    "repo-with-casestudy.baseline-sha",
)


@pytest.fixture(scope="session", autouse=True)
def local_git_fixtures() -> None:
    """A fresh checkout has none of these; they are git-ignored build outputs."""
    if all((REPOS / name).exists() for name in REQUIRED):
        return
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    result = subprocess.run(
        ["bash", "build_fixtures.sh"], cwd=REPOS, env=env, capture_output=True, text=True,
    )
    missing = [name for name in REQUIRED if not (REPOS / name).exists()]
    if result.returncode or missing:
        pytest.fail(
            f"fixture build failed (missing: {missing}):\n{result.stdout}{result.stderr}",
            pytrace=False,
        )
