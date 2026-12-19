"""The committed work-surface report cannot drift from the repository registry.

Issue 3816. ``config/mission/mission-map.yaml`` is the membership authority.
The committed report records observations from one workstation; CI cannot see
sibling checkouts, so it reapplies the registry and the contract rule to those
recorded observations and requires the result to equal the committed files.
This lives in tests/config so that a registry edit selects it in the PR gate.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "repositories" / "work_surface_inventory.py"
REGISTRY = ROOT / "config" / "mission" / "mission-map.yaml"
JSON_REPORT = ROOT / "docs" / "reports" / "work-surface-inventory.json"
OVERVIEW = ROOT / "docs" / "WORKSPACE_HUB_REPOSITORY_OVERVIEW.md"


def _module():
    spec = importlib.util.spec_from_file_location("work_surface_inventory_drift", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def test_report_membership_equals_registry():
    module = _module()
    declared = module.load_declared_repositories(REGISTRY)
    report = json.loads(JSON_REPORT.read_text(encoding="utf-8"))
    assert [item["name"] for item in report["repositories"]] == sorted(declared)
    assert report["summary"]["declared"] == len(declared)


def test_report_equals_recompute_from_registry_and_contract_rule():
    module = _module()
    report = json.loads(JSON_REPORT.read_text(encoding="utf-8"))
    declared = module.load_declared_repositories(REGISTRY)
    recomputed = module.recompute_inventory(report, declared)
    assert recomputed == report
    assert OVERVIEW.read_text(encoding="utf-8") == module.render_markdown(recomputed)


def test_cli_recompute_check_passes_and_writes_nothing():
    before = (JSON_REPORT.read_bytes(), OVERVIEW.read_bytes())
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--recompute", "--check"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert (JSON_REPORT.read_bytes(), OVERVIEW.read_bytes()) == before
