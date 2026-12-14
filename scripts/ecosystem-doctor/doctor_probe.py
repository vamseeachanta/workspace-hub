"""Emit one local doctor report on stdout. Exit 0 healthy, 1 exceptions, 2 usage."""
import argparse
import json
import os
import platform
import re
from datetime import datetime, timezone
from pathlib import Path

from doctor_common import LABEL, ROOT, age_hours, ledger_rows, local_text, read_targets, registry


def freshness(root, machine, ledger, ledger_machine, targets, now):
    def assess(read_stamp, limit, local_time=False):
        try:
            stamp = read_stamp()
            age = age_hours(stamp, now, local_time)
        except (OSError, KeyError, ValueError, AttributeError, TypeError):
            return {"status": "warn", "evidence": "skipped: matching dated observation unavailable"}
        return {"status": "ok" if 0 <= age <= float(limit) else "warn",
                "evidence": f"{stamp}, age {age:.2f} h, target 0 to {limit} h"}

    def equality_stamp():
        data = local_text(root / f".claude/state/equality-{machine}.yaml")
        fields = dict(re.findall(r'^(machine|generated_at):[ \t]*"?([^"\s]+)"?\s*$', data, re.M))
        if fields.get("machine") != machine:
            raise ValueError("foreign report")
        return fields["generated_at"]

    return {
        "equality age": assess(equality_stamp, targets["equality_hours"], local_time=True),
        "fleet-sync age": assess(lambda: ledger_rows(ledger)[ledger_machine.casefold()],
                                targets["fleet_sync_hours"]) if ledger else
        {"status": "warn", "evidence": "skipped: ledger worktree not supplied"},
    }


def main():
    import equivalence
    import hygiene
    import runtime_checks

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--machine", help="local equality label (auto from workstation registry)")
    parser.add_argument("--ledger-machine", help="exact fleet-sync row name, case-insensitive")
    for option in ("ledger", "fleet-ops", "chain-dir", "disk-conf", "task-pids", "memory-dir"):
        parser.add_argument("--" + option, type=Path)
    args = parser.parse_args()
    targets, digest = read_targets()
    host = platform.node().casefold()
    try:
        roster = registry(ROOT)
    except (ValueError, OSError):
        roster = {}
    fleet_label = os.getenv("FLEET_MACHINE", "").strip().casefold()
    machine = args.machine or next((name for name, row in roster.items() if host in {
        name, row.get("hostname", "").casefold(), *(a.casefold() for a in row["hostname_aliases"])
    }), fleet_label or host)
    if not LABEL.fullmatch(machine) or (args.ledger_machine and not LABEL.fullmatch(args.ledger_machine)):
        parser.error("supply a local machine label using letters, digits, dots, underscores or hyphens")
    machine = machine.casefold()
    ledger_machine = (args.ledger_machine or fleet_label or
                      roster.get(machine, {}).get("hostname") or machine).casefold()
    if not LABEL.fullmatch(ledger_machine):
        parser.error("invalid fleet row key; supply --ledger-machine")
    now = datetime.now(timezone.utc)
    checks = freshness(ROOT, machine, args.ledger, ledger_machine, targets, now)
    for group, check, extra in (
        ("equivalence", equivalence.checks, [args.fleet_ops]),
        ("instruction hygiene", hygiene.checks, [args.memory_dir]),
        ("runtime", runtime_checks.checks, [args.chain_dir, args.disk_conf, args.task_pids]),
    ):
        try:
            checks.update(check(ROOT, machine, targets, *extra))
        except (OSError, KeyError, ValueError, TypeError) as exc:
            checks[group] = {"status": "fail", "evidence": f"input error ({type(exc).__name__})"}
    print(json.dumps(dict(machine=machine, platform=platform.system(), ledger_machine=ledger_machine,
                          timestamp=now.isoformat(), targets_sha256=digest, checks=checks)))
    return int(any(row["status"] != "ok" for row in checks.values()))


if __name__ == "__main__":
    raise SystemExit(main())
