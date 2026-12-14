"""Publish one complete local report and triage local exceptions with a tool-free reviewer."""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from doctor_common import ROOT, read_targets, safe_path
from rollup import EXPECTED, MAX_REPORT_BYTES, check_identity, collect, expected_rows, render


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
        # Pass the local report alone through the comparison before publishing, so every field
        # the comparison reads (timestamp, target digest, identity, statuses) is proven first.
        targets, digest = read_targets()
        local_table, _ = render([(args.machine, report)], [], digest, float(targets["report_hours"]),
                                datetime.now(timezone.utc), rows=rows)
    except (KeyError, TypeError, ValueError, AttributeError, OSError) as exc:
        parser.error(f"invalid local report ({exc})")

    comparison_error = None
    if len(probe.stdout) > MAX_REPORT_BYTES:
        comparison_error = "local report exceeds 1 MiB"
    else:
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
        except Exception as exc:
            # Peer files are untrusted. Report the error by type and triage the local result.
            comparison_error = f"cannot compare collected reports ({type(exc).__name__})"
    if comparison_error:
        print(f"{parser.prog}: error: {comparison_error}", file=sys.stderr)
        table = local_table
    if probe.returncode == 0:
        return 2 if comparison_error else 0

    packet = {"local_report": report, "rollup": table}
    if comparison_error:
        packet["comparison_error"] = comparison_error
    packet = json.dumps(packet)
    try:
        review = subprocess.run(["claude", "--agent", "ecosystem-doctor", "--tools", "", "--strict-mcp-config",
                                 "--disable-slash-commands", "--no-session-persistence",
                                 "--settings", '{"disableAllHooks":true}', "-p"],
                                input=packet.encode("ascii"), cwd=ROOT, creationflags=flags).returncode
    except OSError as exc:
        print(f"{parser.prog}: cannot launch reviewer ({type(exc).__name__})", file=sys.stderr)
        review = 1
    # Precedence: a comparison failure exits 2 whatever the reviewer returned; otherwise the
    # reviewer's exit code is the result.
    return 2 if comparison_error else review


if __name__ == "__main__":
    raise SystemExit(main())
