"""Offline observations never accept absent or foreign evidence."""
import json
from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/ecosystem-doctor"))
import equivalence as eq
from doctor_fixtures import fixture


class EquivalenceTests(unittest.TestCase):
    def test_version_mismatch_and_suffix(self):
        with patch.object(eq, "run", return_value=b"git version 2.55.0.windows.1\n"):
            self.assertEqual(eq.version("git", "2.55.0")["status"], "ok")
            self.assertEqual(eq.version("git", "2.54.0")["status"], "warn")

    def test_wrong_machine_or_empty_skill_audit(self):
        with fixture() as folder:
            path = Path(folder) / "audit.json"
            for host, repos in [("other", 1), ("test", 0)]:
                path.write_text(json.dumps(dict(machine=host, repos_total=repos, repairable=0,
                                                worst_state="HEALTHY", unexpected_missing_repos=[])))
                self.assertNotEqual(eq.links(path, "test", 24)["status"], "ok")

    def test_link_state_and_age(self):
        with fixture() as temp:
            path = temp / "audit.json"
            data = dict(machine="test", repos_total=2, repairable=0, unexpected_missing_repos=[],
                        audited_at=datetime.now(timezone.utc).isoformat(), missing=0,
                        dangling=0, flattened=0, modified_real_dir=0)
            for state, status in [("HEALTHY", "ok"), ("MODIFIED-REAL-DIR", "warn")]:
                path.write_text(json.dumps(dict(data, worst_state=state)))
                self.assertEqual(eq.links(path, "test", 24)["status"], status)
            path.write_text(json.dumps(dict(data, worst_state="HEALTHY", audited_at="2000-01-01T00:00:00Z")))
            self.assertEqual(eq.links(path, "test", 24)["status"], "warn")
            for timestamp in (None, 123):
                with self.subTest(timestamp=timestamp):
                    path.write_text(json.dumps(dict(data, worst_state="HEALTHY", audited_at=timestamp)))
                    observation = eq.links(path, "test", 24)
                    self.assertEqual(observation["status"], "warn")
                    self.assertTrue(observation["evidence"].startswith("skipped:"))

    def test_name_only_repository_warns_when_missing(self):
        with fixture() as folder:
            hub = folder / "workspace-hub"
            (hub / ".git").mkdir(parents=True)
            registry = {"test": {"repos": ["example"]}}
            with patch.object(eq, "registry", return_value=registry), patch.object(
                    eq, "repo_state", return_value="0 0 0") as inspect_repo:
                absent = eq.repositories(hub, "test")
                self.assertEqual(absent["status"], "warn")
                self.assertIn("missing: example", absent["evidence"])
                (folder / "example").mkdir()
                present = eq.repositories(hub, "test")
                self.assertEqual(present["status"], "ok")
                self.assertIn("1 name-only entries (state unverified)", present["evidence"])
                self.assertEqual([call.args[1] for call in inspect_repo.call_args_list], [hub, hub])

    def test_reconcile_offline_repo(self):
        with fixture() as folder:
            repo = Path(folder)
            git = ["git", "-C", str(repo)]
            self.assertIsNotNone(eq.run(git + ["init", "-q"]))
            self.assertIsNotNone(eq.run(git + ["config", "status.showUntrackedFiles", "no"]))
            (repo / "sample").write_text("local changes")
            (repo / "example-fixture").mkdir()
            (repo / "example-fixture" / "private.md").touch()
            with patch.object(eq, "PRIVATE_PREFIXES", ("example-",)):
                self.assertEqual(eq.repo_state(ROOT, repo), "1 ? ?")
            self.assertFalse((repo / ".git/index").exists())

    def test_untrusted_checker_is_never_executed(self):
        with patch.object(eq, "run", return_value=b"raise AssertionError()"):
            self.assertEqual(eq.permissions(ROOT, "2026-11-26.1")["status"], "warn")
