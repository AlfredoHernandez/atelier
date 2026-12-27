import unittest

from support import WorkspaceTestCase

SCRIPT = "review-level.py"


class ReviewLevelTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/" + SCRIPT, "scripts/branch_diff.py")
        self.project = self.tmp / "project"
        self.git("init", "-q", "-b", "main", str(self.project))

    def commit(self, files):
        for path, text in files.items():
            target = self.project / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
            self.git("-C", str(self.project), "add", path)
        self.git("-C", str(self.project), "commit", "-q", "-m", "Change")

    def level_of(self, changed, commands=()):
        lines = "".join(f"- {line}\n" for line in commands)
        self.commit({"AGENTS.md": f"# Demo\n\n## Project commands\n\n{lines}"})
        self.git("-C", str(self.project), "switch", "-q", "-c", "task")
        self.commit({path: "new\n" for path in changed})
        return self.run_script(SCRIPT, str(self.project), "main")

    def assert_level(self, result, level):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines()[0], level)

    def test_is_balanced_without_any_review_line(self):
        self.assert_level(self.level_of(["app/a.py"]), "balanced")

    def test_uses_the_base_level_of_the_project(self):
        self.assert_level(self.level_of(["app/a.py"], ["Review: strict"]), "strict")

    def test_a_file_in_a_list_gets_the_level_of_that_list(self):
        commands = ["Review: strict", "Light review for: `docs/**`, `README.md`"]

        self.assert_level(self.level_of(["docs/guide/a.md", "README.md"], commands), "light")

    def test_the_highest_level_of_the_changed_files_wins(self):
        commands = ["Light review for: `docs/**`", "Strict review for: `hooks/**`"]

        result = self.level_of(["docs/a.md", "app/a.py", "hooks/run.py"], commands)

        self.assert_level(result, "strict")
        self.assertEqual(result.stdout.splitlines()[1:], ["hooks/run.py: Strict review for"])

    def test_a_file_in_two_lists_gets_the_higher_level(self):
        commands = ["Review: light", "Balanced review for: `app/**`", "Strict review for: `**/Payments/**`"]

        self.assert_level(self.level_of(["app/Payments/a.py"], commands), "strict")

    def test_a_file_in_no_list_that_needs_no_tests_is_light(self):
        commands = ["Review: strict", "Skip tests for: `docs/**`"]

        result = self.level_of(["docs/a.md"], commands)

        self.assert_level(result, "light")
        self.assertEqual(result.stdout.splitlines()[1:], ["docs/a.md: Skip tests for"])

    def test_a_list_wins_over_skip_tests_for(self):
        commands = ["Skip tests for: `docs/**`", "Strict review for: `docs/adr/**`"]

        self.assert_level(self.level_of(["docs/adr/0001.md"], commands), "strict")

    def test_names_the_base_level_as_the_reason(self):
        result = self.level_of(["app/a.py"], ["Review: light", "Balanced review for: none"])

        self.assertEqual(result.stdout.splitlines(), ["light", "app/a.py: Review"])

    def test_reads_only_the_project_commands(self):
        self.commit({"AGENTS.md": "# Demo\n\n## Notes\n\n- Review: strict\n"})
        self.git("-C", str(self.project), "switch", "-q", "-c", "task")
        self.commit({"app/a.py": "new\n"})

        self.assert_level(self.run_script(SCRIPT, str(self.project), "main"), "balanced")

    def test_counts_the_old_path_of_a_moved_file(self):
        self.commit({"hooks/run.py": "old\n"})
        commands = ["Strict review for: `hooks/**`"]
        self.commit({"AGENTS.md": "# Demo\n\n## Project commands\n\n- " + commands[0] + "\n"})
        self.git("-C", str(self.project), "switch", "-q", "-c", "task")
        (self.project / "app").mkdir()
        self.git("-C", str(self.project), "mv", "hooks/run.py", "app/run.py")
        self.git("-C", str(self.project), "commit", "-q", "-m", "Move")

        self.assert_level(self.run_script(SCRIPT, str(self.project), "main"), "strict")

    def test_is_the_base_level_when_the_branch_changes_nothing(self):
        self.commit({"AGENTS.md": "# Demo\n\n## Project commands\n\n- Review: strict\n"})
        self.git("-C", str(self.project), "switch", "-q", "-c", "task")

        result = self.run_script(SCRIPT, str(self.project), "main")

        self.assertEqual(result.stdout.splitlines(), ["strict"])

    def test_fails_on_a_level_that_does_not_exist(self):
        result = self.level_of(["app/a.py"], ["Review: maximum"])

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("'maximum'", result.stderr)

    def test_fails_on_a_list_with_a_note_after_its_patterns(self):
        result = self.level_of(["hooks/run.py"], ["Strict review for: `hooks/**` (they run on every command)"])

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("Strict review for", result.stderr)

    def test_fails_on_an_agents_file_that_is_not_text(self):
        self.commit({"AGENTS.md": "# Demo\n"})
        (self.project / "AGENTS.md").write_bytes(b"## Project commands\n\n- Review: \xff\n")

        result = self.run_script(SCRIPT, str(self.project), "main")

        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn("review-level:", result.stderr)

    def test_fails_without_a_project_and_a_base(self):
        result = self.run_script(SCRIPT, str(self.project))

        self.assertEqual(result.returncode, 2)
        self.assertIn("usage: review-level.py", result.stderr)

    def test_fails_on_an_unknown_base(self):
        self.commit({"AGENTS.md": "# Demo\n"})

        result = self.run_script(SCRIPT, str(self.project), "nowhere")

        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown base", result.stderr)


if __name__ == "__main__":
    unittest.main()
