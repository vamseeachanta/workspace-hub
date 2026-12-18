"""The interpreter running this suite must expose the Linux file-seal API.

uv's bundled Python builds lack the ``fcntl.F_SEAL_*`` constants that
``scripts/legal/genesis_broker.py`` needs, which failed over 100 tests a night
with an unrelated-looking import error. CI must use the setup-python build.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="file seals are a Linux API")
def test_interpreter_exposes_file_seals() -> None:
    import fcntl

    needed = ("F_ADD_SEALS", "F_GET_SEALS", "F_SEAL_WRITE", "F_SEAL_GROW", "F_SEAL_SHRINK", "F_SEAL_SEAL")
    missing = [name for name in needed if not hasattr(fcntl, name)]
    missing += [name for name in ("memfd_create",) if not hasattr(os, name)]
    assert missing == [], f"{sys.executable} lacks {missing}; set UV_PYTHON_PREFERENCE=system"


def test_main_full_run_prefers_the_setup_python_interpreter() -> None:
    workflow = yaml.safe_load((ROOT / ".github/workflows/main-full-run.yml").read_text(encoding="utf-8"))
    assert workflow["env"]["UV_PYTHON_PREFERENCE"] == "system"
