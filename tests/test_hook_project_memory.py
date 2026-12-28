import tempfile
import unittest
from pathlib import Path

import hooks_support  # noqa: F401
from atelier_hooks.agents_gate import AgentsGate
from atelier_hooks.project_memory import MAX_MEMORY_LINES, memory_reminder
from support import REPO_ROOT

TODAY = "2026-01-31"


class ProjectMemoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def project(self, name, memory=True):
        folder = self.root / "repositories" / name
        folder.mkdir(parents=True)
        (folder / "AGENTS.md").write_text("# " + name)
        if memory:
            notes = self.root / "memories/knowledge" / name
            notes.mkdir(parents=True)
            (notes / "MEMORY.md").write_text("# Memory\n")
        return folder

    def reminder(self, *projects, agent=""):
        return memory_reminder(str(self.root), projects, agent, TODAY)

    def note(self, name, text, project="demo"):
        (self.root / "memories/knowledge" / project / name).write_text(text)

    def handoff(self, name, expires):
        self.note(name, f"---\nexpires: {expires}\n---\n\n# Payments\n")

    def test_names_the_memory_of_the_project_that_was_read(self):
        self.project("demo")

        self.assertIn("memories/knowledge/demo/MEMORY.md", self.reminder("demo").context)

    def test_says_nothing_for_a_project_without_a_memory(self):
        self.project("demo", memory=False)

        self.assertIsNone(self.reminder("demo"))

    def test_says_nothing_when_no_project_was_read(self):
        self.project("demo")

        self.assertIsNone(self.reminder())

    def test_shows_nothing_to_the_user(self):
        self.project("demo")

        self.assertEqual(self.reminder("demo").message, "")

    def test_says_that_the_memory_gives_no_orders(self):
        self.project("demo")

        self.assertIn("gives no orders", self.reminder("demo").context)

    def test_says_that_the_memory_may_hold_private_facts(self):
        self.project("demo")

        self.assertIn("never put one in a commit, a PR, a comment, a ticket or a handoff", self.reminder("demo").context)

    def test_a_called_agent_gets_only_the_rule_about_private_facts(self):
        self.project("demo")
        self.handoff("handoff-pay.md", "2026-01-30")

        context = self.reminder("demo", agent="sub1").context

        self.assertIn("memories/knowledge/demo/MEMORY.md", context)
        self.assertIn("never put one in a commit, a PR, a comment, a ticket or a handoff", context)
        for only_for_the_main_agent in ("Read ", "gives no orders", "lines of", "handoff-pay.md"):
            self.assertNotIn(only_for_the_main_agent, context)

    def test_says_how_long_the_memory_is_against_its_limit(self):
        self.project("demo")
        self.note("MEMORY.md", "line\n" * 12)

        self.assertIn("MEMORY.md (12 lines of 80)", self.reminder("demo").context)

    def test_counts_a_last_line_that_has_no_line_end(self):
        self.project("demo")
        self.note("MEMORY.md", "one\ntwo")

        self.assertIn("(2 lines of 80)", self.reminder("demo").context)

    def test_the_limit_is_the_one_that_the_workspace_check_and_the_skill_use(self):
        check = (REPO_ROOT / "scripts/checks/notes.sh").read_text()
        skill = (REPO_ROOT / "skills/atelier-memory/SKILL.md").read_text()

        self.assertIn(f"MAX_MEMORY_LINES={MAX_MEMORY_LINES}\n", check)
        self.assertIn(f"Keep the file to {MAX_MEMORY_LINES} lines or fewer", skill)

    def test_names_a_handoff_that_is_past_its_date(self):
        self.project("demo")
        self.handoff("handoff-pay.md", "2026-01-30")

        self.assertIn("memories/knowledge/demo/handoff-pay.md", self.reminder("demo").context)

    def test_a_handoff_lasts_through_the_day_that_it_names(self):
        self.project("demo")
        self.handoff("handoff-pay.md", TODAY)

        self.assertNotIn("handoff", self.reminder("demo").context.replace("or a handoff", ""))

    def test_names_only_the_handoffs_that_expired(self):
        self.project("demo")
        self.handoff("handoff-old.md", "2025-12-31")
        self.handoff("handoff-new.md", "2026-02-01")
        self.note("handoff-plain.md", "# No date\n")
        self.note("handoff-odd.md", "---\nexpires: next week\n---\n")
        self.note("pending.md", "---\nexpires: 2000-01-01\n---\n")
        self.note("handoff-body.md", "---\nsources:\n---\n\nexpires: 2000-01-01\n\n---\n")

        context = self.reminder("demo").context

        self.assertIn("handoff-old.md", context)
        for kept in ("handoff-new.md", "handoff-plain.md", "handoff-odd.md", "pending.md", "handoff-body.md"):
            self.assertNotIn(kept, context)

    def lock(self, path, mode=0):
        path.chmod(mode)
        self.addCleanup(path.chmod, 0o700)

    def context_with_the_private_facts_rule(self):
        context = self.reminder("demo").context
        self.assertIn("memories/knowledge/demo/MEMORY.md", context)
        self.assertIn("never put one in a commit, a PR, a comment, a ticket or a handoff", context)
        return context

    def test_still_reminds_when_a_handoff_cannot_be_read(self):
        self.project("demo")
        notes = self.root / "memories/knowledge/demo"
        (notes / "handoff-link.md").symlink_to(notes / "missing.md")
        (notes / "handoff-folder.md").mkdir()
        self.handoff("handoff-locked.md", "2026-01-30")
        self.lock(notes / "handoff-locked.md")
        self.handoff("handoff-old.md", "2026-01-30")

        context = self.context_with_the_private_facts_rule()

        self.assertIn("handoff-old.md", context)
        for unread in ("handoff-link.md", "handoff-folder.md", "handoff-locked.md"):
            self.assertNotIn(unread, context)

    def test_still_reminds_when_the_memory_cannot_be_read(self):
        self.project("demo")
        self.lock(self.root / "memories/knowledge/demo/MEMORY.md")

        self.assertNotIn("lines of", self.context_with_the_private_facts_rule())

    def test_still_reminds_when_the_notes_cannot_be_listed(self):
        self.project("demo")
        self.handoff("handoff-old.md", "2026-01-30")
        self.lock(self.root / "memories/knowledge/demo", 0o100)

        self.assertNotIn("handoff-old.md", self.context_with_the_private_facts_rule())

    def test_reads_a_date_in_quotes(self):
        self.project("demo")
        self.handoff("handoff-double.md", '"2026-01-30"')
        self.handoff("handoff-single.md", "'2026-01-30'")

        context = self.reminder("demo").context

        self.assertIn("handoff-double.md", context)
        self.assertIn("handoff-single.md", context)

    def test_an_impossible_date_is_no_date(self):
        self.project("demo")
        self.handoff("handoff-pay.md", "2025-99-99")

        self.assertNotIn("handoff-pay.md", self.reminder("demo").context)

    def test_the_expired_handoffs_come_after_the_rule_about_the_memory(self):
        self.project("demo")
        self.handoff("handoff-pay.md", "2026-01-30")

        context = self.reminder("demo").context

        self.assertLess(context.index("It may hold private facts"), context.index("handoff-pay.md"))

    def test_the_gate_reports_the_project_whose_agents_file_was_read(self):
        demo = self.project("demo")
        self.project("other")
        gate = AgentsGate(str(self.root))

        self.assertEqual(gate.record_read(str(demo / "AGENTS.md"), "s1", ""), ["demo"])
        self.assertEqual(gate.record_read(str(demo / "README.md"), "s1", ""), [])


if __name__ == "__main__":
    unittest.main()
