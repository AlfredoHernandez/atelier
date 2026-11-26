import os
import shutil
import subprocess
import unittest

from support import WorkspaceTestCase

TOOLS = ["claude", "cursor", "cursor-agent"]
OPENERS = ["claude", "claude-desktop", "cursor", "cursor-agent"]
BINARIES = dict(zip(OPENERS, ["claude", "claude", "cursor", "cursor-agent"]))


class OpenFixture(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts")
        self.fake_bin = self.tmp / "bin"
        self.fake_bin.mkdir()
        (self.fake_bin / "jq").symlink_to(shutil.which("jq"))
        self.launches = self.tmp / "launches"
        # Without the user's folders, so that a test never starts a real tool.
        self.env["PATH"] = os.pathsep.join([str(self.fake_bin), "/usr/bin", "/bin"])
        for tool in TOOLS:
            self.add_fake_tool(tool)

    def add_fake_tool(self, name):
        path = self.fake_bin / name
        path.write_text('#!/bin/sh\necho "' + name + '|$(pwd -P)|$*" >>"' + str(self.launches) + '"\n')
        path.chmod(0o755)

    def launched(self):
        return self.launches.read_text().splitlines() if self.launches.exists() else []

    def expected_launch(self, opener):
        if opener == "cursor":
            return "|".join(["cursor", str(self.tmp), str(self.root)])
        arguments = "--desktop" if opener == "claude-desktop" else ""
        return "|".join([BINARIES[opener], str(self.root), arguments])

    def write_favorite(self, content):
        path = self.root / "config/open.local.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(content)


class OpenTests(OpenFixture):
    def test_opens_each_tool_in_the_atelier_root(self):
        for tool in OPENERS:
            with self.subTest(tool=tool):
                self.launches.unlink(missing_ok=True)

                result = self.run_script("open.sh", tool)

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.launched(), [self.expected_launch(tool)])

    def test_without_a_name_it_opens_the_favorite(self):
        for tool in OPENERS:
            with self.subTest(tool=tool):
                self.launches.unlink(missing_ok=True)
                self.write_favorite('{"favorite": "' + tool + '"}')

                result = self.run_script("open.sh")

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.launched(), [self.expected_launch(tool)])

    def test_a_name_wins_over_the_favorite_and_keeps_it(self):
        self.write_favorite('{"favorite": "claude"}')

        self.run_script("open.sh", "cursor-agent")

        self.assertEqual(self.launched(), [self.expected_launch("cursor-agent")])
        self.assertEqual((self.root / "config/open.local.json").read_text(), '{"favorite": "claude"}')

    def test_without_a_favorite_it_says_how_to_choose_one(self):
        result = self.run_script("open.sh")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("./setup.sh --favorite", result.stderr)
        self.assertEqual(self.launched(), [])

    def test_rejects_an_invalid_favorite_file(self):
        for content in ["", "{", "[]", "{}", '{"favorite": "vim"}', '{"favorite": "claude\\ncursor"}', '{"favorite": 1}']:
            with self.subTest(content=content):
                self.write_favorite(content)

                result = self.run_script("open.sh")

                self.assertNotEqual(result.returncode, 0)
                self.assertIn("config/open.local.json is not valid", result.stderr)
                self.assertEqual(self.launched(), [])

    def test_a_missing_tool_gives_a_clear_message(self):
        for opener in OPENERS:
            with self.subTest(opener=opener):
                binary = BINARIES[opener]
                (self.fake_bin / binary).unlink(missing_ok=True)

                result = self.run_script("open.sh", opener)

                self.assertNotEqual(result.returncode, 0)
                self.assertIn("missing tool '" + binary + "'", result.stderr)
                self.assertIn("Install", result.stderr)
                self.assertEqual(self.launched(), [])

    def test_rejects_unknown_names_and_extra_arguments(self):
        for arguments in [["vim"], [""], ["claude", "--force"], ["--desktop"], ["--trust"], ["claude cursor"]]:
            with self.subTest(arguments=arguments):
                result = self.run_script("open.sh", *arguments)

                self.assertNotEqual(result.returncode, 0)
                self.assertIn("usage:", result.stderr)
                self.assertEqual(self.launched(), [])

    def test_help_shows_the_usage_and_opens_nothing(self):
        result = self.run_script("open.sh", "--help")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("usage:", result.stdout)
        self.assertEqual(self.launched(), [])

    def test_works_through_links_from_another_folder(self):
        first = self.tmp / "first"
        first.symlink_to(self.root / "scripts/open.sh")
        relative = self.tmp / "links" / "atelier"
        relative.parent.mkdir()
        relative.symlink_to("../first")

        result = subprocess.run(
            [str(relative), "claude"], cwd=str(self.home), env=self.env, capture_output=True, text=True
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.launched(), [self.expected_launch("claude")])


if __name__ == "__main__":
    unittest.main()
