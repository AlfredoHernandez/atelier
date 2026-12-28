import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import hooks_support  # noqa: F401
from atelier_hooks.agents_gate import AgentsGate


class AgentsGateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.demo = self.project("demo")
        self.agents = self.demo / "AGENTS.md"
        self.code = str(self.demo / "Sources/App.swift")
        self.gate = AgentsGate(str(self.root))

    def project(self, name, agents=True):
        folder = self.root / "repositories" / name
        folder.mkdir(parents=True)
        if agents:
            (folder / "AGENTS.md").write_text("# " + name)
        return folder

    def read(self, path, session="s1", agent=""):
        self.gate.record_read(str(path), session, agent)

    def check(self, path, session="s1", agent=""):
        return self.gate.check_edit(str(path), session, agent)

    def assert_denied(self, *args, **kwargs):
        decision = self.check(*args, **kwargs)
        self.assertIsNotNone(decision)
        self.assertEqual(decision.action, "deny")
        return decision.reason

    def test_denies_editing_code_before_reading_the_agents_file(self):
        self.assertIn("repositories/demo/AGENTS.md", self.assert_denied(self.code))

    def test_allows_editing_after_reading_it(self):
        self.read(self.agents)

        self.assertIsNone(self.check(self.code))

    def test_remembers_the_read_in_a_new_process(self):
        self.read(self.agents)

        self.assertIsNone(AgentsGate(str(self.root)).check_edit(self.code, "s1", ""))

    def test_reading_one_project_does_not_unlock_another(self):
        other = self.project("other")
        self.read(self.agents)

        self.assert_denied(other / "a.kt")

    def test_reading_another_file_does_not_count(self):
        (self.demo / "docs").mkdir()
        (self.demo / "docs/AGENTS.md").write_text("nested")

        self.read(self.demo / "docs/AGENTS.md")
        self.read(self.demo / "README.md")

        self.assert_denied(self.code)

    def test_accepts_the_target_of_a_linked_agents_file(self):
        linked = self.project("linked", agents=False)
        (linked / "CLAUDE.md").write_text("rules")
        (linked / "AGENTS.md").symlink_to("CLAUDE.md")

        self.read(linked / "CLAUDE.md")

        self.assertIsNone(self.check(linked / "a.swift"))

    def test_each_session_and_subagent_must_read_it(self):
        self.read(self.agents)

        self.assert_denied(self.code, session="s2")
        self.assert_denied(self.code, agent="sub1")

    def test_reset_forgets_the_whole_session_only(self):
        self.read(self.agents)
        self.read(self.agents, agent="sub1")
        self.read(self.agents, session="s2")

        self.gate.reset("s1")

        self.assert_denied(self.code)
        self.assert_denied(self.code, agent="sub1")
        self.assertIsNone(self.check(self.code, session="s2"))

    def test_asks_to_create_a_missing_agents_file(self):
        bare = self.project("bare", agents=False)

        self.assertIn("has no AGENTS.md", self.assert_denied(bare / "a.swift"))

    def test_allows_markdown_files(self):
        bare = self.project("bare", agents=False)

        self.assertIsNone(self.check(bare / "AGENTS.md"))
        self.assertIsNone(self.check(self.demo / "docs/notes.MD"))

    def test_ignores_files_outside_the_projects(self):
        for path in [
            self.root / "scripts/lib.sh",
            self.root / "repositories/loose.txt",
            self.root.parent / "elsewhere.swift",
        ]:
            with self.subTest(path=path):
                self.assertIsNone(self.check(path))

    def test_resolves_paths_that_walk_or_link_into_a_project(self):
        (self.root / "shortcut").symlink_to(self.demo)

        self.assert_denied(self.root / "skills/../repositories/demo/a.swift")
        self.assert_denied(self.root / "shortcut/a.swift")

    def test_matches_the_folder_name_regardless_of_case(self):
        self.assert_denied(self.root / "Repositories/demo/a.swift")

    def in_another_case(self, path):
        other = Path(str(self.root).upper()) / Path(path).relative_to(self.root)
        if not other.parent.exists():
            self.skipTest("this disk does not ignore the letter case")
        return other

    def test_a_path_typed_in_another_letter_case_is_still_in_the_project(self):
        self.assert_denied(self.in_another_case(self.demo / "App.swift"))

    def test_counts_a_read_through_a_path_in_another_letter_case(self):
        self.read(self.in_another_case(self.agents))

        self.assertIsNone(self.check(self.code))

    def test_still_names_the_project_when_the_read_cannot_be_noted(self):
        errors = io.StringIO()
        with mock.patch("atelier_hooks.agents_gate.os.makedirs", side_effect=OSError(28, "No space left on device")):
            with contextlib.redirect_stderr(errors):
                read = self.gate.record_read(str(self.agents), "s1", "")

        self.assertEqual(read, ["demo"])
        self.assertIn("No space left on device", errors.getvalue())
        self.assert_denied(self.code)

    def test_hostile_session_ids_stay_inside_the_state_folder(self):
        self.read(self.agents, session="../../escape", agent="../x")

        self.assertIsNone(self.check(self.code, session="../../escape", agent="../x"))
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), [".state", "repositories"])


if __name__ == "__main__":
    unittest.main()
