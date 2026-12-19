import json
from pathlib import Path
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/ecosystem-doctor"))
import hygiene
from doctor_fixtures import fixture


class InstructionHygiene(unittest.TestCase):
    def test_reference_in_rule_file(self):
        with fixture() as hub:
            rules = hub / ".claude/rules"
            rules.mkdir(parents=True)
            (rules / "review.md").write_text("[Guide](missing.md)")
            row = hygiene.checks(hub, "test", TARGETS)["instructions.references"]
            self.assertEqual(row["status"], "warn")
            self.assertIn(".claude/rules/review.md:1 unresolved local reference: missing.md",
                          row["evidence"])

    def test_agents_md_has_its_own_line_cap(self):
        targets = dict(TARGETS, agents_md_lines="60")
        with fixture() as hub:
            (hub / ".claude/memory").mkdir(parents=True)
            (hub / ".claude/memory/MEMORY.md").write_text("index\n")
            (hub / "AGENTS.md").write_text("line\n" * 45)
            row = hygiene.checks(hub, "test", targets)["instructions.size"]
            self.assertEqual(row["status"], "ok")
            self.assertIn("AGENTS.md: 45 lines", row["evidence"])
            self.assertIn("cap 60 lines", row["evidence"])
            (hub / "AGENTS.md").write_text("line\n" * 61)
            row = hygiene.checks(hub, "test", targets)["instructions.size"]
            self.assertEqual(row["status"], "warn")

    def test_scoped_entries(self):
        with fixture() as temp:
            hub = Path(temp)
            mem = hub / ".claude/memory"
            topics = mem / "topics"
            topics.mkdir(parents=True)
            for name in ("linked", "orphan"):
                (topics / f"{name}.md").touch()
            (mem / "loose-note.md").touch()
            (mem / "MEMORY.md").write_text(
                "[live](topics/linked.md)\n[missing](topics/gone.md)\n"
                "Run `fixture-absent-utility`\nRun `scripts/test.py --gone`\n"
                "[external](../../.ssh/config)\n"
                "Run scripts/retired.py and read [prior](../old-guide.md).\n")
            scripts = hub / "scripts"
            scripts.mkdir()
            (scripts / "test.py").write_text("parser.add_argument('--exists')")
            (mem / "solver-lessons.md").write_text("Line cap: 2\nline two\nline three")
            (hub / "AGENTS.md").write_text("- Publish: Always ask\n- Publish: Never ask\n")
            result = hygiene.checks(hub, "test", TARGETS)
            for key, part in [
                ("references", "MEMORY.md:2"), ("references", "fixture-absent-utility"),
                ("references", "--gone"), ("rules", "AGENTS.md:1"), ("rules", "AGENTS.md:2"),
                ("references", "scripts/retired.py"), ("references", "../old-guide.md"),
                ("lessons", "solver-lessons.md:1"), ("unlinked", "orphan.md"),
                ("unlinked", "loose-note.md"),
            ]:
                with self.subTest(key=key, part=part):
                    self.assertEqual(result["instructions." + key]["status"], "warn")
                    self.assertIn(part, result["instructions." + key]["evidence"])
            self.assertNotIn(".ssh", json.dumps(result))
            self.assertNotIn("linked.md", result["instructions.unlinked"]["evidence"])

    def test_size_and_lesson_criteria(self):
        with fixture() as hub:
            memory = hub / ".claude/memory"
            memory.mkdir(parents=True)
            (memory / "MEMORY.md").write_bytes(b"x" * (24 * 1024))
            (memory / "solver-lessons.md").touch()
            actual = hygiene.checks(hub, "test", TARGETS)
            self.assertEqual(actual["instructions.size"]["status"], "fail")
            self.assertIn("AGENTS.md unavailable", actual["instructions.size"]["evidence"])
            self.assertIn("0 stated caps", actual["instructions.lessons"]["evidence"])

    def test_explicit_index_belongs_to_this_hub(self):
        with fixture() as temp:
            hub = temp / "workspace-hub"
            hub.mkdir()
            slug = str(hub).replace(chr(92), "-").replace("/", "-").replace(":", "-")
            home = temp / "home"
            local = home / ".claude/projects" / slug / "memory"
            local.mkdir(parents=True)
            (local / "MEMORY.md").write_text("[entry](gone.md)")
            (local / "orphan.md").touch()
            (home / ".codex").mkdir()
            (home / ".codex/AGENTS.md").write_bytes(b"global instructions")
            with mock.patch.object(Path, "home", return_value=home):
                actual = hygiene.checks(hub, "test", TARGETS, local)
                automatic = hygiene.checks(hub, "test", TARGETS)
                other = hygiene.checks(hub, "test", TARGETS, local.parent / "unrelated")
            self.assertIn("live-memory/MEMORY.md:1", actual["instructions.references"]["evidence"])
            self.assertEqual(automatic, actual)
            self.assertIn("installed .codex/AGENTS.md: 19 bytes", actual["instructions.size"]["evidence"])
            self.assertIn("orphan.md", actual["instructions.unlinked"]["evidence"])
            self.assertEqual(other["instructions.unlinked"]["status"], "warn")
            self.assertTrue(other["instructions.unlinked"]["evidence"].startswith("skipped:"))

    def test_never_opens_a_linked_memory_directory(self):
        with fixture() as temp:
            hub = Path(temp)
            mem = hub / ".claude/memory"
            mem.mkdir(parents=True)
            (mem / "MEMORY.md").write_text("secret")
            # Simulate a junction even on machines without symlink privileges.
            with mock.patch.object(hygiene, "safe_path", side_effect=lambda p: not p.is_relative_to(mem)):
                result = hygiene.checks(hub, "test", TARGETS)
            self.assertTrue(result["instructions.references"]["evidence"].startswith("skipped:"))


TARGETS = {"harness_lines": "20", "index_warn_kib": "17", "index_fail_kib": "24"}
