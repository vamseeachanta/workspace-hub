"""Render local doctor reports against the current pins and optional fleet roster."""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from doctor_common import LABEL, ROOT, age_hours, ledger_rows, read_targets, registry, safe_path

MAX_REPORT_BYTES = 1024 * 1024

EXPECTED = (
    "tool.claude", "tool.codex", "tool.gemini_agy", "tool.git", "tool.gh", "tool.python",
    "fleet_permissions", "skill_links", "repositories", "equality age", "fleet-sync age",
    "instructions.size", "instructions.references", "instructions.rules", "instructions.lessons",
    "instructions.unlinked", "runtime.solvers", "runtime.chains", "runtime.disk",
)


def expected_rows(overrides=()):
    """Return the collector's machine-to-row mapping, independent of report content."""
    rows = {name.casefold(): row["hostname"].casefold() for name, row in registry(ROOT).items()}
    configured = set()
    for override in overrides:
        machine, _, row = override.casefold().partition("=")
        if not LABEL.fullmatch(machine) or not LABEL.fullmatch(row) or machine in configured:
            raise ValueError("invalid or duplicate machine-row mapping")
        configured.add(machine)
        rows[machine] = row
    return rows


def check_identity(report, machine, rows):
    """Verify the collected machine and its expected fleet row before giving credit."""
    machine = machine.casefold()
    key = rows.get(machine, machine)
    if (not LABEL.fullmatch(machine) or not LABEL.fullmatch(key) or
            report["machine"].casefold() != machine or report["ledger_machine"].casefold() != key):
        raise ValueError("report identity does not match the collected machine and expected row")
    return key


def render(reports, roster, digest, limit, now, expected=EXPECTED, *, rows=None):
    columns = dict.fromkeys(roster)
    checks = set(expected)
    machines = set()
    if rows is None:
        rows = expected_rows()
    for machine, report in reports:
        key = check_identity(report, machine, rows)
        if machine.casefold() in machines or columns.get(key) is not None:
            raise ValueError("invalid or duplicate machine report")
        if not isinstance(report["checks"], dict) or not report["checks"]:
            raise ValueError("missing checks")
        machines.add(machine.casefold())
        columns[key] = report
        checks.update(report["checks"])
    if not columns:
        raise ValueError("no reports or roster")
    keys = sorted(columns)
    lines = ["| Check | " + " | ".join(keys) + " |", "|---" * (len(keys) + 1) + "|"]
    exceptions = False

    def cell(check, key):
        report = columns[key]
        if report is None:
            return "missing"
        if check == "Report":
            age = age_hours(report["timestamp"], now)
            problems = []
            if not 0 <= age <= limit:
                problems.append("future" if age < 0 else "stale")
            if report["targets_sha256"] != digest:
                problems.append("different targets")
            if roster and key not in roster:
                problems.append("outside roster")
            return ", ".join(problems) or "ok"
        row = report["checks"].get(check)
        if row is None:
            return "missing"
        if row["status"] not in ("ok", "warn", "fail") or not isinstance(row["evidence"], str):
            raise ValueError("invalid check result")
        return row["status"]

    for name in ["Report", *sorted(checks)]:
        if not re.fullmatch(r"[A-Za-z0-9 ./_-]{1,80}", name):
            raise ValueError("invalid check name")
        values = [cell(name, key) for key in keys]
        exceptions |= any(v != "ok" for v in values)
        lines.append(f"| {name} | " + " | ".join(v if v == "ok" else f"**{v}**" for v in values) + " |")
    return "\n".join(lines), exceptions


class ReportTooLarge(ValueError):
    """The report exceeds the per-file byte limit."""


def collect(paths, ledger, rows):
    targets, digest = read_targets()
    reports = []
    for path in paths:
        if not path.name.endswith(".doctor.json"):
            raise ValueError("expected a .doctor.json file")
        if not safe_path(path) or not path.is_file():
            raise OSError("local metadata unavailable")
        with path.open("rb") as stream:
            data = stream.read(MAX_REPORT_BYTES + 1)
        if len(data) > MAX_REPORT_BYTES:
            raise ReportTooLarge("peer report exceeds 1 MiB")
        reports.append((path.name.removesuffix(".doctor.json"), json.loads(data.decode("utf-8-sig"))))
    roster = ledger_rows(ledger) if ledger else []
    return render(reports, roster, digest, float(targets["report_hours"]),
                  datetime.now(timezone.utc), rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, help="include every fleet-sync machine, even without a report")
    parser.add_argument("--machine-row", action="append", default=[], metavar="MACHINE=ROW",
                        help="collector's expected fleet row when it differs from the registry hostname")
    parser.add_argument("reports", type=Path, nargs="*")
    args = parser.parse_args()
    try:
        table, exceptions = collect(args.reports, args.ledger, expected_rows(args.machine_row))
    except (ValueError, KeyError, OSError, AttributeError, TypeError) as exc:
        parser.error(f"invalid report, roster or targets ({type(exc).__name__})")
    print(table)
    return int(exceptions)


if __name__ == "__main__":
    raise SystemExit(main())
