"""Render local doctor reports against the current pins and optional fleet roster."""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from doctor_common import LABEL, age_hours, ledger_rows, local_text, read_targets

EXPECTED = (
    "tool.claude", "tool.codex", "tool.gemini_agy", "tool.git", "tool.gh", "tool.python",
    "fleet_permissions", "skill_links", "repositories", "equality age", "fleet-sync age",
    "instructions.size", "instructions.references", "instructions.rules", "instructions.lessons",
    "instructions.unlinked", "runtime.solvers", "runtime.chains", "runtime.disk",
)


def render(reports, roster, digest, limit, now, expected=EXPECTED):
    columns = dict.fromkeys(roster)
    checks = set(expected)
    machines = set()
    for report in reports:
        machine, key = report["machine"], report["ledger_machine"].casefold()
        if (not LABEL.fullmatch(machine) or not LABEL.fullmatch(key) or
                machine.casefold() in machines or columns.get(key) is not None):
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, help="include every fleet-sync machine, even without a report")
    parser.add_argument("reports", type=Path, nargs="*")
    args = parser.parse_args()
    try:
        targets, digest = read_targets()
        reports = []
        for path in args.reports:
            if not path.name.endswith(".doctor.json"):
                raise ValueError("expected a .doctor.json file")
            reports.append(json.loads(local_text(path)))
        roster = ledger_rows(args.ledger) if args.ledger else []
        table, exceptions = render(reports, roster, digest, float(targets["report_hours"]),
                                   datetime.now(timezone.utc))
    except (ValueError, KeyError, OSError, AttributeError, TypeError) as exc:
        parser.error(f"invalid report, roster or targets ({type(exc).__name__})")
    print(table)
    return int(exceptions)


if __name__ == "__main__":
    raise SystemExit(main())
