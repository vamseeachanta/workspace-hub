"""Publish one complete local report and triage local exceptions with a tool-free reviewer."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from doctor_common import ROOT, safe_path
from rollup import EXPECTED, check_identity, collect, expected_rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--reports", type=Path, required=True)
    parser.add_argument("--machine", required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--machine-row", metavar="MACHINE=ROW", action="append", default=[])
    args, probe_options = parser.parse_known_args(argv)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    scripts = Path(__file__).resolve().parent
    reports = args.reports.absolute()
    if not safe_path(reports) or not reports.is_dir():
        parser.error("supply an existing local reports directory")

    probe = subprocess.run([sys.executable, "-B", scripts / "doctor_probe.py", "--machine", args.machine,
                            "--ledger", args.ledger, *probe_options], stdout=subprocess.PIPE, creationflags=flags)
    if probe.returncode not in (0, 1):
        return probe.returncode
    try:
        report = json.loads(probe.stdout)
        rows = expected_rows(args.machine_row)
        check_identity(report, args.machine, rows)
        checks = report["checks"]
        if (set(checks) != set(EXPECTED) or
                any(row["status"] not in ("ok", "warn", "fail") or not isinstance(row["evidence"], str)
                    for row in checks.values())):
            raise ValueError("incomplete checks")
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        parser.error(f"invalid local report ({exc})")

    destination = reports / (args.machine.casefold() + ".doctor.json")
    temp = NamedTemporaryFile(dir=reports, prefix=".doctor.", delete=False)
    staged = Path(temp.name)
    try:
        with temp:
            temp.write(probe.stdout)
        staged.replace(destination)
    finally:
        staged.unlink(missing_ok=True)

    try:
        table, _ = collect(reports.glob("*.doctor.json"), args.ledger, rows)
    except (KeyError, TypeError, ValueError, AttributeError, OSError) as exc:
        parser.error(f"cannot compare collected reports ({type(exc).__name__})")
    if probe.returncode == 0:
        return 0

    packet = json.dumps({"local_report": report, "rollup": table})
    return subprocess.run(["claude", "--agent", "ecosystem-doctor", "--tools", "", "--strict-mcp-config",
                           "--disable-slash-commands", "--no-session-persistence",
                           "--settings", '{"disableAllHooks":true}', "-p"],
                          input=packet.encode("ascii"), cwd=ROOT, creationflags=flags).returncode


if __name__ == "__main__":
    raise SystemExit(main())
