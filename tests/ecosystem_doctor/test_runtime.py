import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/ecosystem-doctor"))
from runtime_checks import chain_status, disk_status, solver_status
from doctor_fixtures import fixture


class RuntimeTests(unittest.TestCase):
    def test_ownership_uses_ancestry(self):
        processes = {10: (1, "wrapper"), 11: (10, "AQWA"), 12: (1, "OrcaWave"),
                     13: (11, "OrcaFlex Python"), 14: (1, "python"), 15: (1, "OrcaFlex64.exe")}
        row = solver_status(processes, {10}, 0)
        self.assertEqual(row["status"], "warn")
        self.assertIn("OrcaWave pid=12", row["evidence"])
        self.assertIn("OrcaFlex64 pid=15", row["evidence"])
        self.assertNotIn("pid=11", row["evidence"])
        self.assertEqual(solver_status(processes, {10, 12, 15}, 0)["status"], "ok")

    def test_chain_checks_current_terminal_footer(self):
        with fixture() as tmp:
            directory = Path(tmp)
            for tag in ("late", "done", "stale", "future"):
                prompt = directory / (tag + "-prompt.txt")
                prompt.touch()
                os.utime(prompt, (200, 200))
            (directory / "late.log").write_bytes(b"rc=0\ncontinued\n")
            (directory / "done.log").write_bytes(b"rc=4\r\n")
            stale = directory / "stale.log"
            stale.write_bytes(b"rc=0\n")
            os.utime(stale, (100, 100))
            os.utime(directory / "future-prompt.txt", (500, 500))
            row = chain_status(directory, 2, 400)
            self.assertEqual(row["status"], "warn")
            self.assertIn("late", row["evidence"])
            self.assertIn("stale", row["evidence"])
            self.assertIn("future prompt", row["evidence"])
            self.assertNotIn("done", row["evidence"])

    def test_configured_floors(self):
        with fixture() as tmp:
            settings = Path(tmp) / "disk-gate.conf"
            settings.write_text(f"{tmp} floor_gb=99999999\n", encoding="utf-8")
            self.assertEqual(disk_status(ROOT, settings, 0)["status"], "fail")
            settings.write_text(f"{tmp} floor_gb=0\n", encoding="utf-8")
            self.assertEqual(disk_status(ROOT, settings, 0)["status"], "ok")
            settings.write_text(f"{tmp} flor_gb=80\n", encoding="utf-8")
            self.assertEqual(disk_status(ROOT, settings, 0)["status"], "warn")

