import unittest

from support import WorkspaceTestCase

SCRIPT = "review-level.py"


class ReviewLevelTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/" + SCRIPT, "scripts/branch_diff.py", "scripts/project_commands.py")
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

    def assert_cannot_read(self, result, *parts):
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(result.stdout, "")
        for part in parts:
            self.assertIn(part, result.stderr)

    def test_fails_on_a_list_that_is_there_twice(self):
        commands = ["Strict review for: `hooks/**`", "Strict review for: `payments/**`"]

        self.assert_cannot_read(self.level_of(["hooks/run.py"], commands), "Strict review for", "more than once")

    def test_fails_on_a_review_field_that_is_not_written_exactly(self):
        for line in (
            "Strict Review for: `hooks/**`",
            "Strict review: `hooks/**`",
            "Review:strict",
            "**Strict review for**: `hooks/**`",
            "Strict review for `hooks/**`",
        ):
            with self.subTest(line=line):
                self.setUp()
                self.assert_cannot_read(self.level_of(["hooks/run.py"], [line]), line)

    def test_reads_fields_that_only_mention_a_review_after_their_name(self):
        commands = ["Ticket review: no", "Checks: `scripts/review.sh`", "Strict review for: `hooks/**`"]

        self.assert_level(self.level_of(["hooks/run.py"], commands), "strict")

    def test_reads_lines_with_other_words_that_contain_review(self):
        commands = [
            "Preview: `swift run preview`",
            "Compose previews: none",
            "Reviewers: two people",
            "Strict review for: `hooks/**`\n\nReviews are strict here because of payments.",
        ]

        self.assert_level(self.level_of(["hooks/run.py"], commands), "strict")

    def test_fails_on_a_list_named_in_the_plural(self):
        self.assert_cannot_read(self.level_of(["hooks/run.py"], ["Strict reviews for: `hooks/**`"]), "Strict reviews for")

    def test_fails_on_a_level_named_in_the_plural(self):
        self.assert_cannot_read(self.level_of(["hooks/run.py"], ["Reviews: strict"]), "Reviews: strict")

    def test_fails_on_a_review_field_with_no_dash(self):
        self.commit({"AGENTS.md": "# Demo\n\n## Project commands\n\nStrict review for: `hooks/**`\n"})
        self.git("-C", str(self.project), "switch", "-q", "-c", "task")
        self.commit({"hooks/run.py": "new\n"})

        self.assert_cannot_read(self.run_script(SCRIPT, str(self.project), "main"), "Strict review for")

    def test_reads_a_note_about_a_review_under_another_field(self):
        commands = ["Checks: `make lint`\n  - Ask for a review when it fails", "Strict review for: `hooks/**`"]

        self.assert_level(self.level_of(["hooks/run.py"], commands), "strict")

    def test_reads_a_field_about_another_kind_of_review(self):
        commands = ["Security review: before each release", "Strict review for: `hooks/**`"]

        self.assert_level(self.level_of(["hooks/run.py"], commands), "strict")

    def test_fails_on_a_review_field_that_is_indented(self):
        result = self.level_of(["hooks/run.py"], ["Build: none\n  - Strict review for: `hooks/**`"])

        self.assert_cannot_read(result, "Strict review for")

    def test_fails_on_a_pattern_with_braces(self):
        result = self.level_of(["hooks/run.py"], ["Strict review for: `{hooks,payments}/**`"])

        self.assert_cannot_read(result, "{hooks", "Strict review for")

    def test_fails_on_patterns_with_no_commas_between_them(self):
        result = self.level_of(["hooks/run.py"], ["Strict review for: hooks/** payments/**"])

        self.assert_cannot_read(result, "hooks/** payments/**", "Strict review for")

    def test_reads_a_pattern_with_a_space_inside_backticks(self):
        self.assert_level(self.level_of(["My App/a.py"], ["Strict review for: `My App/**`"]), "strict")

    def test_fails_on_a_nested_list_under_a_review_field(self):
        result = self.level_of(["payments/a.py"], ["Strict review for: `hooks/**`\n  - `payments/**`"])

        self.assert_cannot_read(result, "Strict review for", "one line")

    def test_a_branch_cannot_lower_the_level_that_the_base_gives_a_file(self):
        self.commit({"AGENTS.md": "# Demo\n\n## Project commands\n\n- Strict review for: `hooks/**`\n"})
        self.git("-C", str(self.project), "switch", "-q", "-c", "task")
        self.commit({"AGENTS.md": "# Demo\n\n## Project commands\n\n- Light review for: `**`\n", "hooks/run.py": "new\n"})

        result = self.run_script(SCRIPT, str(self.project), "main")

        self.assert_level(result, "strict")
        self.assertEqual(result.stdout.splitlines()[1:], ["hooks/run.py: Strict review for in AGENTS.md of main"])

    def test_a_branch_cannot_lower_the_level_of_the_project(self):
        self.commit({"AGENTS.md": "# Demo\n\n## Project commands\n\n- Review: strict\n"})
        self.git("-C", str(self.project), "switch", "-q", "-c", "task")
        self.commit({"AGENTS.md": "# Demo\n\n## Project commands\n\n- Review: light\n", "app/a.py": "new\n"})

        result = self.run_script(SCRIPT, str(self.project), "main")

        self.assertEqual(
            result.stdout.splitlines(),
            ["strict", "AGENTS.md: Review in AGENTS.md of main", "app/a.py: Review in AGENTS.md of main"],
        )

    def test_a_branch_can_raise_the_level_that_the_base_gives_a_file(self):
        self.commit({"AGENTS.md": "# Demo\n\n## Project commands\n\n- Light review for: `**`\n"})
        self.git("-C", str(self.project), "switch", "-q", "-c", "task")
        self.commit({"AGENTS.md": "# Demo\n\n## Project commands\n\n- Strict review for: `hooks/**`\n", "hooks/run.py": "new\n"})

        result = self.run_script(SCRIPT, str(self.project), "main")

        self.assertEqual(result.stdout.splitlines(), ["strict", "hooks/run.py: Strict review for"])

    def test_a_base_with_no_agents_file_gives_the_default_level(self):
        self.commit({"README.md": "# Demo\n"})
        self.git("-C", str(self.project), "switch", "-q", "-c", "task")
        self.commit({"AGENTS.md": "# Demo\n\n## Project commands\n\n- Review: light\n", "app/a.py": "new\n"})

        self.assert_level(self.run_script(SCRIPT, str(self.project), "main"), "balanced")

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
