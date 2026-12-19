"""Sharding and parallel execution in scripts/ci/hub_family_run.py."""
from __future__ import annotations

import importlib.util
import json
import subprocess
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


def test_bytecode_is_cached_in_scratch_not_the_tree(runner, tmp_path, monkeypatch):
    """Every pytest process and Python subprocess reuses compiled bytecode (#4631).

    The tree stays free of __pycache__; the cache lives under the scratch folder.
    """
    monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")  # an inherited opt-out is overridden
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pyproject.toml").write_text("[tool.pytest.ini_options]\n", encoding="utf-8")
    (root / "helper.py").write_text("VALUE = 1\n", encoding="utf-8")
    (root / "test_uses_helper.py").write_text(
        "import os, sys\nsys.path.insert(0, os.path.dirname(__file__))\nimport helper\n\n"
        "def test_it():\n    assert helper.VALUE == 1\n"
        "    assert os.environ['PYTHONPYCACHEPREFIX']\n"
        "    assert 'PYTHONDONTWRITEBYTECODE' not in os.environ\n", encoding="utf-8")
    scratch = tmp_path / "scratch"
    rows = runner.run(root, {"fam": ["test_uses_helper.py"]}, scratch, None, [])
    assert [row["ok"] for row in rows] == [True]
    assert not list(root.rglob("__pycache__"))
    cached = list((scratch / "pycache").rglob("*.pyc"))
    assert {"helper", "test_uses_helper"} <= {path.name.split(".")[0] for path in cached}
    assert any(path.parent.name == "_pytest" for path in cached)  # libraries too


def _git(root, *args):
    subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.invalid", *args],
                   cwd=root, check=True, capture_output=True)


def test_fast_gate_leaves_nightly_tests_out_unless_their_file_changed(runner, tmp_path, capfd):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        "[tool.pytest.ini_options]\nmarkers = ['nightly: slow']\n", encoding="utf-8")
    body = ("import pytest\n\ndef test_quick():\n    pass\n\n"
            "@pytest.mark.nightly\ndef test_slow():\n    assert False, 'slow ran'\n")
    for name in ("test_touched.py", "test_untouched.py"):
        (root / name).write_text(body, encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", "--", "pyproject.toml", "test_touched.py", "test_untouched.py")
    _git(root, "commit", "-qm", "base")
    (root / "test_touched.py").write_text(body + "\n# edited\n", encoding="utf-8")
    (root / "notes.md").write_text("mark.nightly\n", encoding="utf-8")
    _git(root, "add", "--", "test_touched.py", "notes.md")
    _git(root, "commit", "-qm", "change")
    changed = runner.changed_nightly_files(root, "HEAD~1", "HEAD")
    assert changed == {"test_touched.py"}

    families = {"fam": ["test_touched.py", "test_untouched.py"]}
    fast = runner.run(root, families, tmp_path / "fast", None, [], changed=changed)
    assert [(row["family"], row["files"], row["ok"]) for row in fast] == [
        ("fam", 1, True), ("fam test_touched", 1, False)]
    full = runner.run(root, families, tmp_path / "full", None, [])
    assert [(row["family"], row["files"], row["ok"]) for row in full] == [("fam", 2, False)]
    assert "2 failed, 2 passed" in capfd.readouterr().out


def test_a_family_of_nightly_tests_only_passes_the_fast_gate(runner):
    assert runner.without_nightly([("fam", ["a", "b"])], set()) == [
        ("fam", ["a", "b"], ["-m", "not nightly and not slow"])]
    assert runner.without_nightly([("fam", ["a"])], {"a"}) == [("fam a", ["a"], [])]


def test_fast_gate_leaves_slow_tests_out_unless_their_file_changed(runner, tmp_path, capfd):
    """A test over 5 s carries ``slow``; the PR gate skips it, the daily run keeps it."""
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pyproject.toml").write_text(
        "[tool.pytest.ini_options]\nmarkers = ['nightly: wait', 'slow: over 5 s']\n",
        encoding="utf-8")
    body = ("import pytest\n\ndef test_quick():\n    pass\n\n"
            "@pytest.mark.slow\ndef test_long():\n    assert False, 'slow ran'\n")
    for name in ("test_touched.py", "test_untouched.py"):
        (root / name).write_text(body, encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", "--", "pyproject.toml", "test_touched.py", "test_untouched.py")
    _git(root, "commit", "-qm", "base")
    (root / "test_touched.py").write_text(body + "\n# edited\n", encoding="utf-8")
    _git(root, "add", "--", "test_touched.py")
    _git(root, "commit", "-qm", "change")
    changed = runner.changed_nightly_files(root, "HEAD~1", "HEAD")
    assert changed == {"test_touched.py"}

    families = {"fam": ["test_touched.py", "test_untouched.py"]}
    fast = runner.run(root, families, tmp_path / "fast", None, [], changed=changed)
    assert [(row["family"], row["files"], row["ok"]) for row in fast] == [
        ("fam", 1, True), ("fam test_touched", 1, False)]
    full = runner.run(root, families, tmp_path / "full", None, [])
    assert [(row["family"], row["files"], row["ok"]) for row in full] == [("fam", 2, False)]
    assert "2 failed, 2 passed" in capfd.readouterr().out


@pytest.mark.parametrize("marker", ["nightly", "slow"])
def test_deferred_marker_is_registered_and_never_used_for_a_whole_file(marker):
    """Every file keeps quick tests for the fast gate; only single tests may wait."""
    config = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert f'"{marker}: ' in config
    listed = subprocess.run(["git", "grep", "-lF", f"pytestmark = pytest.mark.{marker}", "--", "*.py"],
                            cwd=ROOT, capture_output=True, text=True, check=False).stdout.split()
    assert [path for path in listed if path != "tests/ci/test_hub_family_run.py"] == []


def test_split_balances_shards_by_recorded_seconds(runner):
    families = {"tests/a": ["a1", "a2", "a3", "a4"]}
    seconds = {"a1": 10.0, "a4": 8.0}
    units = runner.split(families, {"tests/a": 2}, seconds)
    # Heaviest file first into the lightest shard; each shard keeps inventory order.
    assert units == [("tests/a [1/2]", ["a1"]), ("tests/a [2/2]", ["a2", "a3", "a4"])]
    assert sorted(path for _, paths in units for path in paths) == families["tests/a"]


def test_longest_units_start_first(runner):
    planned = [("light", ["l1", "l2", "l3"], []), ("heavy", ["h1"], []), ("new", ["n1", "n2"], [])]
    # The heavy one-file unit starts first; unrecorded files fall back to file count.
    assert runner.start_order(planned, {"h1": 60.0}) == [1, 0, 2]
    assert runner.start_order(planned, {}) == [0, 2, 1]


def test_recorded_seconds_round_trip(runner, tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pyproject.toml").write_text("[tool.pytest.ini_options]\n", encoding="utf-8")
    (root / "sub").mkdir()
    (root / "sub/test_slow.py").write_text(
        "import time\n\ndef test_a():\n    time.sleep(0.6)\n\ndef test_b():\n    pass\n",
        encoding="utf-8")
    (root / "test_fast.py").write_text("def test_it():\n    pass\n", encoding="utf-8")
    junit = tmp_path / "junit"
    runner.run(root, {"fam": ["sub/test_slow.py", "test_fast.py"]}, tmp_path / "scratch",
               junit, runner.RECORD_ARGS)
    seconds = runner.recorded_seconds(junit)
    assert set(seconds) == {"sub/test_slow.py", "test_fast.py"}
    assert seconds["sub/test_slow.py"] >= 0.6
    out = tmp_path / "durations.json"
    runner.write_durations(out, seconds)
    assert runner.load_durations(out) == {"sub/test_slow.py": round(seconds["sub/test_slow.py"], 1)}
    assert runner.load_durations(tmp_path / "absent.json") == {}


def test_committed_durations_are_positive_seconds(runner):
    seconds = runner.load_durations(ROOT / runner.DURATIONS)
    assert seconds, "config/ci/hub-test-durations.json is missing or empty"
    assert all(path.endswith(".py") and value > 0 for path, value in seconds.items())
