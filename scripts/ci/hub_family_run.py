#!/usr/bin/env python3
"""Run hub test families in the project environment, one pytest process each.

Used by two workflows:

* ``pr-fast-gate.yml`` runs only the families selected by the changed paths
  (``--select-base``), so a pull request waits minutes, not hours. A path no
  family rule maps adds the core families in ``config/ci/fast-gate.json``
  instead of every family.
* ``main-full-run.yml`` runs every family (``--all``) once a day on main.

Each family runs in its own process so modules with the same basename in
different directories cannot collide. Exit status 5 (nothing collected, for
example a family whose only module skips at import) counts as a pass. Tests
listed in ``tests/quarantine.txt`` are marked xfail(strict=False) by the root
``conftest.py``; they still run and are reported, but they cannot fail the run.
The inventory is regenerated in memory so new test files are always covered.

``--jobs N`` runs up to N pytest processes at a time. Families named under
``shards`` in ``config/ci/fast-gate.json`` are split by file into that many
processes, so one slow family does not set the length of the whole run. Every
test still runs exactly once; only the grouping changes. Units start longest
first and shards are balanced by the per-file seconds recorded in
``config/ci/hub-test-durations.json``; a file it does not list counts as
``DEFAULT_SECONDS``. The map only orders and groups work, so a stale entry can
slow a run but never drops a test. ``--all --record-durations PATH`` writes a
fresh map from the run.

With ``--select-base``, tests marked ``nightly`` (they wait out a real production
timeout) or ``slow`` (over 5 s) are left to the daily run, except in a test file
the change touches: such a file runs in full, in a process of its own.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NO_TESTS_COLLECTED = 5
# Markers the fast gate defers to the daily run unless the PR changes the file.
DEFERRED_MARKERS = ("nightly", "slow")
DEFERRED_SELECTION = " and ".join(f"not {name}" for name in DEFERRED_MARKERS)
DURATIONS = Path("config/ci/hub-test-durations.json")
DEFAULT_SECONDS = 0.1  # a file the durations map does not list (median of unlisted files)
RECORD_MIN_SECONDS = 0.5  # files below this are left out of the map
# JUnit xunit1 carries each test's file, which the recorder sums per file.
RECORD_ARGS = ["-o", "junit_family=xunit1"]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def plan(root: Path, base: str | None, head: str) -> tuple[dict[str, list[str]], str]:
    """Return the families to run and a one-line reason."""
    families = _load("hub_test_inventory").inventory(root)["families"]
    if base is None:
        return families, "all families (full run)"
    selector = _load("hub_test_select")
    rules = selector.load_rules(root / "config/ci/hub-test-rules.json")
    result = selector.select(selector.git_changes(root, base, head), families, rules)
    names = set()
    unmapped = [row["path"] for row in result["paths"] if row["rule"] == "unmapped-code"]
    for row in result["paths"]:
        if row["rule"] != "unmapped-code":
            names.update(row["families"])
    note = ""
    if unmapped:
        config = json.loads((root / "config/ci/fast-gate.json").read_text(encoding="utf-8"))
        names.update(config["unmapped_fallback"])
        note = (f"; {len(unmapped)} unmapped path(s) add the core fallback families"
                " (every family runs daily on main)")
    chosen = {name: families[name] for name in sorted(names) if name in families}
    return chosen, f"{len(chosen)} of {len(families)} families selected by changed paths{note}"


def load_durations(path: Path) -> dict[str, float]:
    """Return ``{test file: seconds}`` from a durations map (empty if absent)."""
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {name: float(value) for name, value in data.get("seconds", {}).items()}


def write_durations(path: Path, seconds: dict[str, float]) -> None:
    kept = {name: round(value, 1) for name, value in sorted(seconds.items())
            if value >= RECORD_MIN_SECONDS}
    data = {"comment": ("Per-file test seconds from one full run (hub_family_run.py --all "
                        "--record-durations). Orders and balances work only; files under "
                        f"{RECORD_MIN_SECONDS} s are omitted and count as {DEFAULT_SECONDS} s."),
            "seconds": kept}
    path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


def recorded_seconds(junit_dir: Path) -> dict[str, float]:
    """Sum test time per file from xunit1 JUnit reports written with ``RECORD_ARGS``."""
    totals: dict[str, float] = {}
    for report in sorted(junit_dir.glob("*.xml")):
        for case in ET.parse(report).iter("testcase"):
            name = case.get("file")
            if name:
                totals[name] = totals.get(name, 0.0) + float(case.get("time") or 0)
    return totals


def _cost(paths: list[str], seconds: dict[str, float]) -> float:
    return sum(seconds.get(path, DEFAULT_SECONDS) for path in paths)


def split(families: dict[str, list[str]], shards: dict[str, int],
          seconds: dict[str, float] | None = None) -> list[tuple[str, list[str]]]:
    """Return ``(name, files)`` units; a sharded family's files go heaviest first to the
    lightest shard (with no recorded seconds, that deals them out in turn)."""
    seconds = seconds or {}
    units = []
    for family, paths in families.items():
        count = min(max(int(shards.get(family, 1)), 1), len(paths))
        if count == 1:
            units.append((family, paths))
            continue
        bins: list[list[str]] = [[] for _ in range(count)]
        loads = [0.0] * count
        for path in sorted(paths, key=lambda name: -seconds.get(name, DEFAULT_SECONDS)):
            index = loads.index(min(loads))
            bins[index].append(path)
            loads[index] += seconds.get(path, DEFAULT_SECONDS)
        order = {path: position for position, path in enumerate(paths)}
        units += [(f"{family} [{index + 1}/{count}]", sorted(bins[index], key=order.__getitem__))
                  for index in range(count)]
    return units


def start_order(planned: list[tuple[str, list[str], list[str]]],
                seconds: dict[str, float]) -> list[int]:
    """Indexes of ``planned`` longest first, so a long unit never starts last."""
    return sorted(range(len(planned)),
                  key=lambda i: (-_cost(planned[i][1], seconds), -len(planned[i][1]), i))


def changed_nightly_files(root: Path, base: str, head: str) -> set[str]:
    """Changed files that hold nightly- or slow-marked tests; the fast gate runs them in full."""
    selector = _load("hub_test_select")
    marks = tuple(f"mark.{name}" for name in DEFERRED_MARKERS)
    changed = set()
    for _status, path in selector.git_changes(root, base, head):
        if path.endswith(".py") and (root / path).is_file():
            text = (root / path).read_text(encoding="utf-8", errors="replace")
            if any(mark in text for mark in marks):
                changed.add(path)
    return changed


def without_nightly(units: list[tuple[str, list[str]]],
                    changed: set[str]) -> list[tuple[str, list[str], list[str]]]:
    """Deselect nightly and slow tests, keeping each changed such file whole as its own unit."""
    planned = []
    for name, paths in units:
        rest = [path for path in paths if path not in changed]
        if rest:
            planned.append((name, rest, ["-m", DEFERRED_SELECTION]))
        planned += [(f"{name} {Path(path).stem}", [path], []) for path in paths if path in changed]
    return planned


def run(root: Path, families: dict[str, list[str]], scratch: Path, junit_dir: Path | None,
        extra: list[str], jobs: int = 1, shards: dict[str, int] | None = None,
        changed: set[str] | None = None, seconds: dict[str, float] | None = None) -> list[dict]:
    """Run every family; ``changed`` (not None) is the fast gate, without nightly or slow tests."""
    scratch.mkdir(parents=True, exist_ok=True)
    if junit_dir is not None:
        junit_dir.mkdir(parents=True, exist_ok=True)
    # Compiled bytecode is cached once under scratch and reused by every pytest
    # process and Python subprocess; the tree still gets no __pycache__ (#4631).
    env = dict(os.environ, PYTHONPYCACHEPREFIX=str(scratch / "pycache"))
    env.pop("PYTHONDONTWRITEBYTECODE", None)

    def run_unit(unit: tuple[str, list[str], list[str]]) -> tuple[dict, str]:
        family, paths, selection = unit
        slug = re.sub(r"[^A-Za-z0-9-]+", "_", family).strip("_")
        # -c/--rootdir pin the hub configuration, so a nested project file (for
        # example coordination/pyproject.toml) cannot move rootdir away from the
        # root conftest.py that applies the quarantine, and node ids stay repo-relative.
        cmd = [sys.executable, "-m", "pytest", "-q", "-rfE", "-p", "no:cacheprovider",
               "--durations=5", "--durations-min=1",
               "-c", str(root / "pyproject.toml"), "--rootdir", str(root),
               "--basetemp", str(scratch / slug), *selection, *extra]
        if junit_dir is not None:
            cmd += ["--junitxml", str(junit_dir / f"{slug}.xml")]
        cmd += ["--", *paths]
        started = time.monotonic()
        result = subprocess.run(cmd, cwd=root, env=env, check=False, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                errors="replace")
        code = result.returncode
        row = {"family": family, "files": len(paths), "exit": code,
               "ok": code in (0, NO_TESTS_COLLECTED),
               "seconds": round(time.monotonic() - started, 1)}
        return row, result.stdout

    seconds = seconds or {}
    units = split(families, shards or {}, seconds)
    planned = ([(name, paths, []) for name, paths in units] if changed is None
               else without_nightly(units, changed))
    rows = []
    with ThreadPoolExecutor(max_workers=max(jobs, 1)) as pool:
        # The longest units start first, so a long one does not run alone at the end.
        # Results are read in plan order: the log reads the same at any --jobs.
        futures = {index: pool.submit(run_unit, planned[index])
                   for index in start_order(planned, seconds)}
        for index in range(len(planned)):
            row, output = futures[index].result()
            print(f"::group::{row['family']} ({row['files']} files)", flush=True)
            print(output, end="", flush=True)
            print("::endgroup::", flush=True)
            if not row["ok"]:
                print(f"::error::Family {row['family']} failed (pytest exit {row['exit']})", flush=True)
            rows.append(row)
    return rows


def summary(reason: str, rows: list[dict]) -> str:
    failed = [row for row in rows if not row["ok"]]
    lines = ["## Hub test families", "", f"{reason}; {len(failed)} failed.", ""]
    if rows:
        lines += ["| Family | Files | Exit | Seconds |", "|---|---:|---:|---:|"]
        lines += [f"| `{r['family']}` | {r['files']} | {r['exit']} | {r['seconds']} |" for r in rows]
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--all", action="store_true", help="Run every family")
    scope.add_argument("--select-base", help="Run families selected by base...head changes")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--junit-dir", type=Path)
    parser.add_argument("--json", type=Path, help="Write per-family results here")
    parser.add_argument("--plan-only", action="store_true", help="Print the selection and exit")
    parser.add_argument("--only", action="append", default=[], metavar="FAMILY",
                        help="Restrict the run to these families (repeatable); for local reruns")
    parser.add_argument("--jobs", type=int, default=1, help="Pytest processes to run at a time")
    parser.add_argument("--record-durations", type=Path, metavar="PATH",
                        help="With --all and --junit-dir, write per-file seconds from this run")
    parser.add_argument("pytest_args", nargs="*", help="Extra pytest arguments (after --)")
    args = parser.parse_args()
    if args.record_durations and not (args.all and args.junit_dir and not args.only):
        parser.error("--record-durations needs --all and --junit-dir, without --only")
    # Captured test output can hold characters a non-UTF-8 console cannot print.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    root = args.root.resolve()
    scratch = args.scratch.resolve()
    if scratch.is_relative_to(root):
        parser.exit(2, "Scratch must be outside the repository\n")
    families, reason = plan(root, None if args.all else args.select_base, args.head)
    if args.only:
        families = {name: paths for name, paths in families.items() if name in args.only}
        reason += f"; restricted to {len(families)} by --only"
    print(reason, flush=True)
    if args.plan_only:
        print(json.dumps(sorted(families), indent=1))
        return 0
    config = root / "config/ci/fast-gate.json"
    shards = json.loads(config.read_text(encoding="utf-8")).get("shards", {}) if config.is_file() else {}
    changed = None if args.all else changed_nightly_files(root, args.select_base, args.head)
    extra = [*RECORD_ARGS, *args.pytest_args] if args.record_durations else args.pytest_args
    rows = run(root, families, scratch, args.junit_dir, extra, args.jobs, shards, changed,
               load_durations(root / DURATIONS))
    if args.record_durations:
        write_durations(args.record_durations, recorded_seconds(args.junit_dir))
    text = summary(reason, rows)
    print(text)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as handle:
            handle.write(text + "\n")
    if args.json:
        args.json.write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")
    return 0 if all(row["ok"] for row in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
