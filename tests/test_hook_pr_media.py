import tempfile
import unittest
from pathlib import Path

import hooks_support  # noqa: F401
from atelier_hooks.pr_media import check_pr_media


class PrMediaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.app = self.project("demo", "ios")

    def project(self, name, platform):
        folder = self.root / "repositories" / name
        folder.mkdir(parents=True)
        (folder / "AGENTS.md").write_text(
            "# Demo\n\n## Project commands\n\n- Platform: {}\n- Build: none\n".format(platform), encoding="utf-8"
        )
        return folder

    def body(self, text, name="body.md"):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        return path

    def check(self, command, cwd=None):
        return check_pr_media(command, str(cwd or self.app), str(self.root))

    def assert_denies(self, *commands, cwd=None):
        for command in commands:
            with self.subTest(command=command):
                decision = self.check(command, cwd)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "deny")

    def assert_allows(self, *commands, cwd=None):
        for command in commands:
            with self.subTest(command=command):
                self.assertIsNone(self.check(command, cwd))

    def test_rejects_an_app_pr_whose_body_has_no_media_line(self):
        body = self.body("## Summary\n\nThe screenshots are in the chat.\n")

        self.assert_denies(
            "gh pr create --title Fix --body-file {}".format(body),
            "gh pr create --title Fix -F {}".format(body),
            "gh pr create --title Fix --body-file={}".format(body),
            "gh pr create --title Fix --body 'Fixes the list'",
            "gh pr create --title Fix -b 'Media:'",
            "gh pr new --title Fix --body 'Fixes the list'",
        )

    def test_allows_an_app_pr_that_says_what_media_it_has(self):
        body = self.body("## Summary\n\nMedia: none, no screen changed.\n")

        self.assert_allows(
            "gh pr create --title Fix --body-file {}".format(body),
            "gh pr create --title Fix -F{}".format(body),
            "gh pr create --title Fix --body 'Media: recorded, the link follows'",
            "gh pr create --title Fix --body=$'Fix\\n\\nMedia: none, no screen changed'",
            "gh pr create --title Fix --body-file - <<'EOF'\nMedia: none, no screen changed\nEOF",
        )

    def test_rejects_a_body_that_it_cannot_read(self):
        self.assert_denies(
            "gh pr create --title Fix --body-file missing.md",
            'gh pr create --title Fix --body-file "$BODY"',
            "gh pr create --fill",
            "gh pr create --web",
        )

    def test_applies_to_every_app_platform(self):
        for platform in ("android", "macos"):
            with self.subTest(platform=platform):
                folder = self.project(platform + "-app", platform)

                self.assert_denies("gh pr create --title Fix --body Fix", cwd=folder)

    def test_leaves_a_project_that_is_not_an_app_alone(self):
        folder = self.project("tool", "none")

        self.assert_allows("gh pr create --title Fix --body Fix", cwd=folder)

    def test_finds_the_project_that_the_command_enters(self):
        self.assert_denies("(cd repositories/demo && gh pr create --title Fix --body Fix)", cwd=self.root)
        self.assert_allows("gh pr create --title Fix --body Fix", cwd=self.root)

    def test_reads_a_body_file_from_the_folder_that_the_command_enters(self):
        (self.app / "body.md").write_text("Media: none, no screen changed\n", encoding="utf-8")

        self.assert_allows("cd repositories/demo && gh pr create --title Fix -F body.md", cwd=self.root)

    def test_reads_the_platform_in_backticks_and_only_from_the_project_commands(self):
        folder = self.project("noted", "`ios`")
        agents = folder / "AGENTS.md"
        agents.write_text("- Platform: none yet\n\n" + agents.read_text(encoding="utf-8"), encoding="utf-8")

        self.assert_denies("gh pr create --title Fix --body Fix", cwd=folder)

    def test_rejects_an_escape_that_the_shell_leaves_as_text(self):
        self.assert_denies('gh pr create --title Fix --body "Fix\\n\\nMedia: none, no screen changed"')

    def test_leaves_other_commands_alone(self):
        self.assert_allows("gh pr view 1", "gh pr edit 1 --body Fix", "echo 'gh pr create'", "git status")


if __name__ == "__main__":
    unittest.main()
