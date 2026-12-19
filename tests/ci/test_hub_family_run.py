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
