import json
import runpy
import shutil
import sys
import subprocess
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/ecosystem-doctor"))
import doctor_probe
import rollup
from doctor_common import personal_prefixes, private_component, read_targets, registry, safe_path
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
        (state / "equality-host-a.yaml").write_text(
            f'machine: host-a\ngenerated_at: "{old}"\n')
        intake = self.root / "intake/fleet-sync"
        intake.mkdir(parents=True)
        (intake / "fleet-sync.json").write_text(json.dumps({"machines": [
            {"machine": "other", "updated_utc": old},
            {"machine": "HOST-B", "updated_utc": self.now.isoformat()}]}))
        result = doctor_probe.freshness(self.root, "host-a", self.root,
                                        "host-b", self.targets, self.now)
        self.assertEqual(result["equality age"]["status"], "warn")
        self.assertEqual(result["fleet-sync age"]["status"], "ok")
        result = doctor_probe.freshness(self.root, "other", None, "other", self.targets, self.now)
        self.assertTrue(all(row["evidence"].startswith("skipped:") for row in result.values()))

    def test_rollup_compares_each_column_to_current_target(self):
        def report(machine, status):
            return dict(machine=machine, ledger_machine=machine, platform="Linux",
                        timestamp=self.now.isoformat(), targets_sha256="abc",
                        checks={"git": {"status": status, "evidence": "example"}})
        alpha, beta = report("alpha", "ok"), report("beta", "fail")
        reports = [("alpha", alpha), ("beta", beta)]
        table, exceptions = rollup.render(reports, ["alpha", "beta", "gamma"], "abc", 2, self.now)
        self.assertIn("| git | ok | **fail** | **missing** |", table)
        self.assertTrue(exceptions)
        beta["targets_sha256"] = "older"
        alpha["timestamp"] = (self.now - timedelta(hours=3)).isoformat()
        table, _ = rollup.render(reports, [], "abc", 2, self.now)
        self.assertIn("different targets", table)
        self.assertIn("stale", table)
        self.assertIn("| fleet_permissions | **missing** | **missing** |", table)
        with self.assertRaises(ValueError):
            rollup.render(reports + reports[:1], [], "abc", 2, self.now)

    def test_bootstrap_rejects_personal_ancestor_before_inventory_open(self):
        inventory = (ROOT / "config/repos.conf").read_text(encoding="utf-8-sig")
        source = ROOT / "scripts/ecosystem-doctor/doctor_common.py"
        for prefix in personal_prefixes(inventory):
            checkout = self.root / (prefix.upper() + "fixture") / "checkout"
            module = checkout / "scripts/ecosystem-doctor" / source.name
            module.parent.mkdir(parents=True)
            shutil.copyfile(source, module)
            config = checkout / "config/repos.conf"
            config.parent.mkdir()
            config.write_text("# example-data (Personal)\n")
            with patch.object(Path, "open", side_effect=AssertionError("excluded inventory opened")):
                with self.assertRaises(OSError):
                    runpy.run_path(str(module))

    def test_bootstrap_handles_surrogate_before_hyphen(self):
        component = b"checkout\xff-copy".decode("utf-8", "surrogateescape")
        inventory = (ROOT / "config/repos.conf").read_text(encoding="utf-8-sig")
        with patch("doctor_common.PRIVATE_PREFIXES", None):
            self.assertFalse(private_component(component))
            for prefix in personal_prefixes(inventory):
                self.assertTrue(private_component(prefix + component))

    def test_privacy_and_registry(self):
        prefixes = personal_prefixes("# example-data (Personal)\n# public-data (Work)\n")
        with patch("doctor_common.PRIVATE_PREFIXES", prefixes):
            self.assertFalse(safe_path(self.root / "example-test/memory.md"))
            self.assertTrue(safe_path(self.root / "public-test/memory.md"))
        for path in [".ssh/config", ".codex/auth.json",
                     "client-wiki/MEMORY.md", "llm-wiki-private/notes.md", "../escape"]:
            self.assertFalse(safe_path(self.root / path), path)
        config = self.root / "config/workstations"
        config.mkdir(parents=True)
        (config / "registry.yaml").write_text("""workstations:
  host-a:
    hostname: host-b
""")
        self.assertEqual(registry(self.root)["host-a"]["hostname"], "host-b")

    def test_rollup_checks_collected_machine_and_expected_ledger_row(self):
        path = self.root / "alpha.doctor.json"
        intake = self.root / "intake/fleet-sync"
        intake.mkdir(parents=True)
        (intake / "fleet-sync.json").write_text(json.dumps({"machines": [
            {"machine": "alpha-row"}, {"machine": "beta"}]}))
        report = dict(machine="alpha", ledger_machine="beta",
                      timestamp=self.now.isoformat(), targets_sha256=read_targets()[1],
                      checks={k: {"status": "ok", "evidence": "fixture"} for k in rollup.EXPECTED})

        def collect(*options):
            path.write_text(json.dumps(report))
            return subprocess.run([sys.executable, "-B", str(ROOT / "scripts/ecosystem-doctor/rollup.py"),
                                   "--ledger", self.root, *options, path], capture_output=True,
                                  text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

        wrong_row = collect()
        self.assertEqual(wrong_row.returncode, 2, wrong_row.stdout)
        self.assertEqual(wrong_row.stdout, "")
        report["machine"] = "beta"
        wrong_file = collect()
        self.assertEqual(wrong_file.returncode, 2, wrong_file.stdout)
        report.update(machine="alpha", ledger_machine="ALPHA-ROW")
        mapped = collect("--machine-row", "alpha=alpha-row")
        self.assertEqual(mapped.returncode, 1, mapped.stderr)  # beta is missing
        self.assertIn("| Report | ok | **missing** |", mapped.stdout)
        report["ledger_machine"] = "beta"
        wrong_mapped_row = collect("--machine-row", "alpha=alpha-row")
        self.assertEqual(wrong_mapped_row.returncode, 2, wrong_mapped_row.stdout)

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
