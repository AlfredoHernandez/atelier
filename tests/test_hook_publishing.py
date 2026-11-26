import unittest

import hooks_support  # noqa: F401
from atelier_hooks.publishing import check_publishing


class PublishingTests(unittest.TestCase):
    def assert_asks(self, *commands):
        for command in commands:
            with self.subTest(command=command):
                decision = check_publishing(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "ask")

    def assert_allows(self, *commands):
        for command in commands:
            with self.subTest(command=command):
                self.assertIsNone(check_publishing(command))

    def test_asks_before_any_push(self):
        self.assert_asks(
            "git push",
            "git push -u origin feature/x",
            "git -C repositories/demo push origin feature/x",
            "git push --follow-tags",
            "git push origin --delete feature/x",
            "git add -- a && git commit -m x && git push",
            'bash -c "git push"',
        )

    def test_asks_before_creating_a_pr(self):
        self.assert_asks(
            "gh pr create --fill",
            "gh pr new",
            '(cd repositories/demo && gh pr create --title "$(cat /tmp/title)" --body-file /tmp/body)',
            "gh -R owner/name pr create",
            "gh pr --repo owner/name create",
            "gh --repo=owner/name pr create",
            "GH_TOKEN=x /opt/homebrew/bin/gh pr create",
            "sudo gh pr create",
            'echo "$(gh pr create --fill)"',
            "zsh -lc 'git status && gh pr create'",
        )

    def test_allows_a_push_that_publishes_nothing(self):
        self.assert_allows("git push --dry-run", "git push -n origin x", "git push -un origin x")

    def test_allows_other_commands(self):
        self.assert_allows(
            "git status",
            "git fetch origin",
            "git stash push -m x",
            "gh pr view 3",
            "gh pr list --head create",
            "gh issue create",
            "gh label create x",
            "gh -R owner/name pr checks",
            "gh",
        )

    def test_ignores_text_that_only_mentions_a_command(self):
        self.assert_allows(
            'echo "git push"',
            "grep 'gh pr create' skills",
            'git commit -m "Ask before git push and gh pr create"',
            "git commit -F - <<'EOF'\nAsk before git push\n\ngh pr create too\nEOF",
            "ls # gh pr create",
        )

    def test_asks_when_a_publishing_command_cannot_be_parsed(self):
        self.assert_asks('git push origin "unclosed', 'gh pr create --title "unclosed')

    def test_allows_other_commands_that_cannot_be_parsed(self):
        self.assert_allows('git status "unclosed', 'gh pr view "unclosed')

    def test_explains_which_command_needs_permission(self):
        self.assertIn("git push", check_publishing("git push").reason)
        self.assertIn("gh pr create", check_publishing("gh pr new").reason)


if __name__ == "__main__":
    unittest.main()
