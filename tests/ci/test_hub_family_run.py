"""Sharding and parallel execution in scripts/ci/hub_family_run.py."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def runner():
    spec = importlib.util.spec_from_file_location("hub_family_run", ROOT / "scripts/ci/hub_family_run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_split_keeps_every_file_exactly_once(runner):
    families = {"tests/a": ["a1", "a2", "a3", "a4", "a5"], "tests/b": ["b1"]}
    units = runner.split(families, {"tests/a": 2, "tests/b": 3})
    assert units == [("tests/a [1/2]", ["a1", "a3", "a5"]), ("tests/a [2/2]", ["a2", "a4"]),
                     ("tests/b", ["b1"])]


def test_configured_shards_name_real_families(runner):
    shards = json.loads((ROOT / "config/ci/fast-gate.json").read_text(encoding="utf-8"))["shards"]
    families = runner._load("hub_test_inventory").inventory(ROOT)["families"]
    assert set(shards) <= set(families)
    assert all(isinstance(count, int) and count > 1 for count in shards.values())


@pytest.mark.parametrize("jobs", [1, 3])
def test_one_failing_shard_fails_the_family_and_order_is_stable(runner, tmp_path, capfd, jobs):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pyproject.toml").write_text("[tool.pytest.ini_options]\n", encoding="utf-8")
    for name, body in (("test_one.py", "assert True"), ("test_two.py", "assert False"),
                       ("test_three.py", "assert True")):
        (root / name).write_text(f"def test_it():\n    {body}\n", encoding="utf-8")
    junit = tmp_path / "junit"
    rows = runner.run(root, {"fam": ["test_one.py", "test_two.py"], "other": ["test_three.py"]},
                      tmp_path / "scratch", junit, [], jobs=jobs, shards={"fam": 2})
    assert [(row["family"], row["ok"]) for row in rows] == [
        ("fam [1/2]", True), ("fam [2/2]", False), ("other", True)]
    assert sorted(path.name for path in junit.iterdir()) == ["fam_1_2.xml", "fam_2_2.xml", "other.xml"]
    out = capfd.readouterr().out
    assert "::error::Family fam [2/2] failed (pytest exit 1)" in out
    assert out.index("::group::fam [1/2]") < out.index("::group::fam [2/2]") < out.index("::group::other")
