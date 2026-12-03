import json
import sys
import subprocess
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/ecosystem-doctor"))
import doctor_probe
import rollup
from doctor_common import read_targets, registry, safe_path
from doctor_fixtures import fixture


class Reports(unittest.TestCase):
    def setUp(self):
        directory = fixture()
        self.root = directory.__enter__()
        self.addCleanup(directory.__exit__, None, None, None)
        self.now = datetime.now(timezone.utc)
        self.targets = {"equality_hours": "24", "fleet_sync_hours": "24"}

    def test_producer_time_and_per_machine_ledger_row(self):
        state = self.root / ".claude/state"
        state.mkdir(parents=True)
        old = (self.now - timedelta(days=3)).isoformat()
        (state / "equality-dev-primary.yaml").write_text(
            f'machine: dev-primary\ngenerated_at: "{old}"\n')
        intake = self.root / "intake/fleet-sync"
        intake.mkdir(parents=True)
        (intake / "fleet-sync.json").write_text(json.dumps({"machines": [
            {"machine": "other", "updated_utc": old},
            {"machine": "ACE-LINUX-1", "updated_utc": self.now.isoformat()}]}))
        result = doctor_probe.freshness(self.root, "dev-primary", self.root,
                                        "ace-linux-1", self.targets, self.now)
        self.assertEqual(result["equality age"]["status"], "warn")
        self.assertEqual(result["fleet-sync age"]["status"], "ok")
        result = doctor_probe.freshness(self.root, "other", None, "other", self.targets, self.now)
        self.assertTrue(all(row["evidence"].startswith("skipped:") for row in result.values()))

    def test_rollup_compares_each_column_to_current_target(self):
        def report(machine, status):
            return dict(machine=machine, ledger_machine=machine, platform="Linux",
                        timestamp=self.now.isoformat(), targets_sha256="abc",
                        checks={"git": {"status": status, "evidence": "example"}})
        reports = [report("alpha", "ok"), report("beta", "fail")]
        table, exceptions = rollup.render(reports, ["alpha", "beta", "gamma"], "abc", 2, self.now)
        self.assertIn("| git | ok | **fail** | **missing** |", table)
        self.assertTrue(exceptions)
        reports[1]["targets_sha256"] = "older"
        reports[0]["timestamp"] = (self.now - timedelta(hours=3)).isoformat()
        table, _ = rollup.render(reports, [], "abc", 2, self.now)
        self.assertIn("different targets", table)
        self.assertIn("stale", table)
        self.assertIn("| fleet_permissions | **missing** | **missing** |", table)
        with self.assertRaises(ValueError):
            rollup.render(reports + reports[:1], [], "abc", 2, self.now)

    def test_privacy_and_registry(self):
        for path in ["achantas-test/memory.md", ".ssh/config", ".codex/auth.json",
                     "client-wiki/MEMORY.md", "llm-wiki-private/notes.md", "../escape"]:
            self.assertFalse(safe_path(self.root / path), path)
        self.assertIn("ace-linux-1", registry(ROOT)["dev-primary"]["hostname"])

    def test_two_saved_reports_through_cli(self):
        paths = []
        for name in ("alpha", "beta"):
            report = dict(machine=name, ledger_machine=name, platform="Linux",
                          timestamp=self.now.isoformat(), targets_sha256=read_targets()[1],
                          checks={k: {"status": "ok", "evidence": "fixture"} for k in rollup.EXPECTED})
            path = self.root / (name + ".doctor.json")
            path.write_text(json.dumps(report))
            paths.append(path)
        command = [sys.executable, "-B", str(ROOT / "scripts/ecosystem-doctor/rollup.py"), *paths]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        healthy = subprocess.run(command, capture_output=True, text=True, creationflags=flags)
        self.assertEqual(healthy.returncode, 0, healthy.stderr)
        self.assertIn("| Check | alpha | beta |", healthy.stdout)
        report["checks"]["runtime.chains"]["status"] = "warn"
        paths[-1].write_text(json.dumps(report))
        drift = subprocess.run(command, capture_output=True, text=True, creationflags=flags)
        self.assertEqual(drift.returncode, 1)
        self.assertIn("| runtime.chains | ok | **warn** |", drift.stdout)
