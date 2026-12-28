import tempfile
import unittest
from pathlib import Path

import hooks_support  # noqa: F401
from atelier_hooks.agents_gate import AgentsGate
from atelier_hooks.project_memory import memory_reminder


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

    def reminder(self, *projects):
        return memory_reminder(str(self.root), projects)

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

    def test_the_gate_reports_the_project_whose_agents_file_was_read(self):
        demo = self.project("demo")
        self.project("other")
        gate = AgentsGate(str(self.root))

        self.assertEqual(gate.record_read(str(demo / "AGENTS.md"), "s1", ""), ["demo"])
        self.assertEqual(gate.record_read(str(demo / "README.md"), "s1", ""), [])


if __name__ == "__main__":
    unittest.main()
