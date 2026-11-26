import tempfile
import unittest
from pathlib import Path

import hooks_support  # noqa: F401
from atelier_hooks.attribution import check_attribution


class AttributionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def check(self, command):
        return check_attribution(command, str(self.folder))

    def assert_denies(self, *commands):
        for command in commands:
            with self.subTest(command=command):
                decision = self.check(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "deny")

    def assert_allows(self, *commands):
        for command in commands:
            with self.subTest(command=command):
                self.assertIsNone(self.check(command))

    def test_denies_a_co_author_trailer(self):
        self.assert_denies(
            'git commit -m "Fix\n\nCo-Authored-By: A <a@example.invalid>"',
            'git commit -m "Fix" -m "co-authored-by: A <a@example.invalid>"',
            "git commit -m $'Fix\\n\\nCo-Authored-By: A'",
            'git commit -m Fix --trailer "Co-authored-by: A"',
            "git commit -m Fix --trailer=Co-authored-by:A",
            "git -C repositories/demo commit -F - <<'EOF'\nFix\n\nCo-Authored-By: A\nEOF",
            'git add -- a && git commit -m "$(cat <<\'EOF\'\nFix\n\nCo-Authored-By: A\nEOF\n)"',
        )

    def test_denies_generated_by_a_tool_lines(self):
        self.assert_denies(
            'git commit -m "Fix\n\n\U0001F916 Generated with [Claude Code](https://example.invalid)"',
            'git commit -m "Fix\n\nGenerated with Cursor"',
            'git commit -m "Fix" -m "Made by Claude"',
        )

    def test_reads_the_message_file(self):
        (self.folder / "message.txt").write_text("Fix\n\nCo-Authored-By: A\n")
        (self.folder / "project").mkdir()
        (self.folder / "project/other.txt").write_text("Fix\n\nMade with Claude\n")

        self.assert_denies(
            "git commit -F message.txt",
            "git commit --file=message.txt",
            "git commit -Fmessage.txt",
            "git -C project commit -F other.txt",
            "git commit --file {}".format(self.folder / "message.txt"),
        )

    def test_allows_a_normal_message(self):
        (self.folder / "message.txt").write_text("Fix the parser\n")

        self.assert_allows(
            'git commit -m "Fix the parser"',
            "git commit -F message.txt",
            "git commit -F missing.txt",
            "git commit --amend --no-edit",
        )

    def test_allows_messages_that_talk_about_attribution(self):
        self.assert_allows(
            'git commit -m "Reject Co-Authored-By trailers"',
            "git commit -F - <<'EOF'\nAdd hook\n\nIt rejects Co-Authored-By: lines and Generated with Claude.\nEOF",
            'git commit -m "Generated with swagger-codegen"',
        )

    def test_ignores_commands_that_do_not_commit(self):
        self.assert_allows(
            'git log --grep "Co-Authored-By: A"',
            'echo "Co-Authored-By: A"',
        )


if __name__ == "__main__":
    unittest.main()
