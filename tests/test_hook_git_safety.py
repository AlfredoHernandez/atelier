import unittest

import hooks_support  # noqa: F401
from atelier_hooks.git_safety import check_git_safety


class GitSafetyTests(unittest.TestCase):
    def assert_asks(self, *commands):
        for command in commands:
            with self.subTest(command=command):
                decision = check_git_safety(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "ask")

    def assert_allows(self, *commands):
        for command in commands:
            with self.subTest(command=command):
                self.assertIsNone(check_git_safety(command))

    def test_asks_before_a_forced_push_that_a_word_hides(self):
        self.assert_asks(
            "git {push,--force} origin main",
            "git push origin feature/x#x +main",
            "git status#x; git push --force origin main",
        )

    def test_asks_before_a_forced_push(self):
        self.assert_asks(
            "git push --force",
            "git push -f origin main",
            "git push origin main --force-with-lease",
            "git push --force-with-lease=main:abc origin",
            "git push -uf origin x",
            "git push origin +main",
        )

    def test_asks_before_a_hard_reset(self):
        self.assert_asks("git reset --hard", "git reset --hard HEAD~1")

    def test_asks_before_a_forced_clean(self):
        self.assert_asks("git clean -f", "git clean -fdx", "git clean -xdf", "git clean -d --force")

    def test_asks_before_adding_everything(self):
        self.assert_asks("git add -A", "git add --all", "git add -Av", "git add --no-ignore-removal .")

    def test_finds_git_behind_global_options_and_wrappers(self):
        self.assert_asks(
            "git -C repositories/demo push --force",
            "git -c core.x=1 --no-pager reset --hard",
            "git --git-dir /tmp/x --work-tree /tmp/y clean -f",
            "/usr/bin/git add -A",
            "GIT_TRACE=1 git push -f",
            "sudo git clean -f",
            "env A=1 command git add -A",
        )

    def test_checks_every_command_in_a_chain(self):
        self.assert_asks(
            "ls && git push --force",
            "ls; git reset --hard",
            "ls\ngit clean -f",
            "(cd x && git add -A)",
            "echo hi | xargs git add -A",
            "if true; then git push -f; fi",
            'bash -c "git push --force"',
            "zsh -lc 'ls && git reset --hard'",
            'echo "$(git clean -f)"',
        )

    def test_joins_lines_continued_with_a_backslash(self):
        self.assert_asks(
            "git push \\\n  --force-with-lease origin x",
            "git reset \\\n  --hard origin/main",
            "git clean \\\n  -fdx",
        )

    def test_finds_git_behind_prefixes_that_take_arguments(self):
        self.assert_asks("timeout 60 git push -f", "timeout -s KILL 5m git clean -f", "sudo -u me git push -f")

    def test_ignores_escaped_substitutions(self):
        self.assert_allows(
            'git commit -m "Document \\`git add -A\\` hook"',
            'git commit -m "Explain \\$(git reset --hard)"',
        )

    def test_allows_safe_git_commands(self):
        self.assert_allows(
            "git push",
            "git push -u origin feature/x",
            "git push --follow-tags",
            "git reset HEAD file",
            "git reset --soft HEAD~1",
            "git clean -n",
            "git clean -nfd",
            "git clean --dry-run -f",
            "git add -- a.swift b.swift",
            "git add -- -A",
            "git commit -a -m x",
            "git status",
            "rm -f file",
        )

    def test_ignores_text_that_only_mentions_a_command(self):
        self.assert_allows(
            'echo "git push --force"',
            "grep 'git reset --hard' docs/plan.md",
            'git commit -m "Block git add -A"',
            "git commit -F - <<'EOF'\nBlock git push --force\n\ngit reset --hard is risky\nEOF",
            "cat <<-END > notes\n\tgit clean -f\n\tEND\nls",
            "ls # git push --force",
        )

    def test_still_checks_what_follows_a_heredoc(self):
        self.assert_asks("cat <<EOF\ntext\nEOF\ngit push --force")

    def test_asks_when_a_risky_command_cannot_be_parsed(self):
        self.assert_asks('git push --force "unclosed')

    def test_explains_which_command_needs_permission(self):
        self.assertIn("git reset --hard", check_git_safety("git reset --hard").reason)


if __name__ == "__main__":
    unittest.main()
