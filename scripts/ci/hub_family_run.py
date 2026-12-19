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
test still runs exactly once; only the grouping changes.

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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NO_TESTS_COLLECTED = 5
# Markers the fast gate defers to the daily run unless the PR changes the file.
DEFERRED_MARKERS = ("nightly", "slow")
DEFERRED_SELECTION = " and ".join(f"not {name}" for name in DEFERRED_MARKERS)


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


def split(families: dict[str, list[str]], shards: dict[str, int]) -> list[tuple[str, list[str]]]:
    """Return ``(name, files)`` units, dealing a sharded family's files out in turn."""
    units = []
    for family, paths in families.items():
        count = min(max(int(shards.get(family, 1)), 1), len(paths))
        if count == 1:
            units.append((family, paths))
            continue
        units += [(f"{family} [{index + 1}/{count}]", paths[index::count]) for index in range(count)]
    return units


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
        changed: set[str] | None = None) -> list[dict]:
    """Run every family; ``changed`` (not None) is the fast gate, without nightly or slow tests."""
    scratch.mkdir(parents=True, exist_ok=True)
    if junit_dir is not None:
        junit_dir.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")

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

    units = split(families, shards or {})
    planned = ([(name, paths, []) for name, paths in units] if changed is None
               else without_nightly(units, changed))
    rows = []
    with ThreadPoolExecutor(max_workers=max(jobs, 1)) as pool:
        # Units with the most files start first, so a long one does not run alone at
        # the end. Results are read in plan order: the log reads the same at any --jobs.
        futures = {index: pool.submit(run_unit, planned[index])
                   for index in sorted(range(len(planned)), key=lambda i: -len(planned[i][1]))}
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
    parser.add_argument("pytest_args", nargs="*", help="Extra pytest arguments (after --)")
    args = parser.parse_args()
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
    rows = run(root, families, scratch, args.junit_dir, args.pytest_args, args.jobs, shards, changed)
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
