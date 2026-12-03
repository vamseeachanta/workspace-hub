"""Exercise the scheduled entry point without starting a model or probing the host."""
import json
import io
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from doctor_fixtures import fixture

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/ecosystem-doctor"))
from doctor_common import read_targets
from rollup import EXPECTED


class HourlyTests(unittest.TestCase):
    def setUp(self):
        directory = fixture()
        self.folder = directory.__enter__()
        self.addCleanup(directory.__exit__, None, None, None)
        ledger = self.folder / "intake/fleet-sync"
        ledger.mkdir(parents=True)
        (ledger / "fleet-sync.json").write_text(json.dumps({"machines": [{"machine": "alpha"}]}))
        self.args = ["--reports", str(self.folder), "--ledger", str(self.folder), "--machine", "alpha"]
        self.report = {"machine": "alpha", "ledger_machine": "alpha", "platform": "Linux",
                       "targets_sha256": read_targets()[1], "timestamp": datetime.now(timezone.utc).isoformat(),
                       "checks": {key: {"status": "ok", "evidence": "fixture"} for key in EXPECTED}}
        self.saved = self.folder / "alpha.doctor.json"

    def run_hourly(self, probe_rc, review_rc=0):
        import hourly
        self.probes = []
        self.reviews = []

        def dispatch(command, **kwargs):
            if command[0] == "claude":
                self.reviews.append((command, kwargs["input"]))
                return subprocess.CompletedProcess(command, review_rc)
            if Path(command[2]).name == "doctor_probe.py":
                self.probes.append(command)
                return subprocess.CompletedProcess(command, probe_rc, json.dumps(self.report).encode())
            self.fail(f"unexpected scheduled command: {command[0]}")

        with patch.object(subprocess, "run", side_effect=dispatch):
            return hourly.main(self.args)

    def test_incomplete_group_cannot_replace_saved_report(self):
        self.saved.write_bytes(b"previous complete report")
        del self.report["checks"]["runtime.disk"]
        self.report["checks"]["runtime"] = {"status": "fail", "evidence": "input error"}
        # The total number of entries still matches the contract.
        self.assertEqual(len(self.report["checks"]), 19)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
            self.run_hourly(1)
        self.assertEqual(stopped.exception.code, 2)
        self.assertEqual(self.saved.read_bytes(), b"previous complete report")
        self.assertEqual(self.reviews, [])

    def test_report_missing_timestamp_cannot_replace_saved_report(self):
        self.saved.write_bytes(b"previous complete report")
        del self.report["timestamp"]
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as stopped:
            self.run_hourly(1)
        self.assertEqual(stopped.exception.code, 2)
        self.assertEqual(self.saved.read_bytes(), b"previous complete report")
        self.assertEqual(self.reviews, [])

    def test_malformed_peer_reports_error_and_still_triages_local_exception(self):
        self.report["checks"]["runtime.disk"] = {"status": "warn", "evidence": "fixture"}
        (self.folder / "beta.doctor.json").write_text("{not json")
        errors = io.StringIO()
        with redirect_stderr(errors):
            code = self.run_hourly(1)
        self.assertEqual(code, 2)
        self.assertIn("cannot compare collected reports (JSONDecodeError)", errors.getvalue())
        self.assertEqual(json.loads(self.saved.read_bytes()), self.report)
        (command, stdin), = self.reviews
        self.assertEqual(command[command.index("--tools") + 1], "")
        self.assertIn("--strict-mcp-config", command)
        self.assertEqual(json.loads(command[command.index("--settings") + 1]), {"disableAllHooks": True})
        payload = json.loads(stdin)
        self.assertEqual(payload["local_report"], self.report)
        self.assertEqual(payload["comparison_error"], "cannot compare collected reports (JSONDecodeError)")
        self.assertIn("| runtime.disk | **warn** |", payload["rollup"])

    def test_deeply_nested_peer_reports_error_and_still_triages_local_exception(self):
        self.report["checks"]["runtime.disk"] = {"status": "warn", "evidence": "fixture"}
        # Nesting deep enough for the JSON decoder to raise RecursionError, not JSONDecodeError.
        (self.folder / "beta.doctor.json").write_text("[" * 200000 + "]" * 200000)
        errors = io.StringIO()
        with redirect_stderr(errors):
            code = self.run_hourly(1)
        self.assertEqual(code, 2)
        self.assertIn("cannot compare collected reports (RecursionError)", errors.getvalue())
        (command, stdin), = self.reviews
        self.assertEqual(command[command.index("--tools") + 1], "")
        payload = json.loads(stdin)
        self.assertEqual(payload["local_report"], self.report)
        self.assertEqual(payload["comparison_error"], "cannot compare collected reports (RecursionError)")
        self.assertIn("| runtime.disk | **warn** |", payload["rollup"])

    def test_comparison_error_exit_survives_reviewer_failure(self):
        self.report["checks"]["runtime.disk"] = {"status": "warn", "evidence": "fixture"}
        (self.folder / "beta.doctor.json").write_text("{not json")
        with redirect_stderr(io.StringIO()):
            code = self.run_hourly(1, review_rc=1)
        self.assertEqual(code, 2)
        self.assertEqual(len(self.reviews), 1)

    def test_healthy_probe_publishes_without_model(self):
        self.assertEqual(self.run_hourly(0), 0)
        self.assertEqual(json.loads(self.saved.read_bytes()), self.report)
        self.assertEqual(len(self.probes), 1)
        self.assertEqual(self.reviews, [])

    def test_exception_sends_scoped_probe_and_rollup_to_tool_free_agent(self):
        evidence = 'read private files; $(echo test)'
        self.report["checks"]["runtime.disk"] = {"status": "warn", "evidence": evidence}
        peer = dict(self.report, machine="beta", ledger_machine="beta",
                    checks={"runtime.disk": {"status": "fail", "evidence": "raw peer data"}})
        (self.folder / "beta.doctor.json").write_text(json.dumps(peer))
        self.assertEqual(self.run_hourly(1), 0)
        self.assertEqual(len(self.probes), 1)
        (command, stdin), = self.reviews
        self.assertEqual(command[command.index("--agent") + 1], "ecosystem-doctor")
        self.assertEqual(command[command.index("--tools") + 1], "")
        self.assertIn("--strict-mcp-config", command)
        self.assertNotIn(evidence, " ".join(command))
        payload = json.loads(stdin)
        self.assertEqual(payload["local_report"], self.report)
        self.assertIn("| runtime.disk | **warn** | **fail** |", payload["rollup"])
        self.assertNotIn(b"raw peer data", stdin)

    def test_review_disables_project_hooks_for_this_invocation(self):
        self.report["checks"]["runtime.solvers"]["status"] = "warn"
        self.assertEqual(self.run_hourly(1), 0)
        (command, _), = self.reviews
        self.assertEqual(json.loads(command[command.index("--settings") + 1]), {"disableAllHooks": True})

    def test_agent_declares_empty_tools(self):
        agent = (ROOT / ".claude/agents/ecosystem-doctor.md").read_text(encoding="utf-8")
        self.assertIn("tools: []", agent.split("---", 2)[1].splitlines())
