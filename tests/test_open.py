import shutil
import subprocess
import unittest
from urllib.parse import quote

from support import WorkspaceTestCase

TOOLS = ["claude", "cursor", "cursor-agent", "open"]
OPENERS = ["claude", "claude-desktop", "cursor", "cursor-agent"]
BINARIES = dict(zip(OPENERS, ["claude", "open", "cursor", "cursor-agent"]))


class OpenFixture(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts")
        self.fake_bin = self.tmp / "bin"
        self.fake_bin.mkdir()
        for name, path in [("bash", "/bin/bash"), ("jq", shutil.which("jq"))]:
            (self.fake_bin / name).symlink_to(path)
        for name in ["chmod", "dirname", "readlink"]:
            (self.fake_bin / name).symlink_to(shutil.which(name, path="/usr/bin:/bin"))
        self.launches = self.tmp / "launches"
        # No system folder, so that a test never starts a real tool, such as `open`.
        self.env["PATH"] = str(self.fake_bin)
        for tool in TOOLS:
            self.add_fake_tool(tool)

    def add_fake_tool(self, name):
        path = self.fake_bin / name
        path.write_text('#!/bin/sh\necho "' + name + '|$(pwd -P)|$*" >>"' + str(self.launches) + '"\n')
        path.chmod(0o755)

    def use_system(self, name):
        path = self.fake_bin / "uname"
        path.write_text("#!/bin/sh\necho " + name + "\n")
        path.chmod(0o755)

    def launched(self):
        return self.launches.read_text().splitlines() if self.launches.exists() else []

    def desktop_link(self):
        return "claude://code/new?folder=" + quote(str(self.root), safe="")

    def expected_launch(self, opener):
        if opener == "cursor":
            return "|".join(["cursor", str(self.tmp), str(self.root)])
        if opener == "claude-desktop":
            return "|".join(["open", str(self.tmp), self.desktop_link()])
        return "|".join([opener, str(self.root), ""])

    def write_favorite(self, content):
        path = self.root / "config/open.local.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(content)


class OpenTests(OpenFixture):
    def test_finds_its_own_folder_with_cdpath_set(self):
        (self.tmp / "elsewhere/scripts").mkdir(parents=True)
        self.env["CDPATH"] = str(self.tmp / "elsewhere")

        result = subprocess.run(
            ["bash", "scripts/open.sh", "claude"], cwd=str(self.root), env=self.env, capture_output=True, text=True
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.launched(), [self.expected_launch("claude")])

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
                hint = "only on macOS" if opener == "claude-desktop" else "Install"
                self.assertIn(hint, result.stderr)
                self.assertEqual(self.launched(), [])

    def test_the_desktop_link_encodes_the_folder(self):
        renamed = self.tmp / "my apps & ñ?#" / "atelier"
        renamed.parent.mkdir()
        self.root.rename(renamed)
        self.root = renamed

        result = self.run_script("open.sh", "claude-desktop")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.launched(), [self.expected_launch("claude-desktop")])
        self.assertNotIn(" ", self.desktop_link())

    def test_on_macos_the_cursor_command_wins_over_the_app(self):
        self.use_system("Darwin")

        result = self.run_script("open.sh", "cursor")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.launched(), [self.expected_launch("cursor")])

    def test_without_the_cursor_command_it_opens_the_app_on_macos(self):
        self.use_system("Darwin")
        (self.fake_bin / "cursor").unlink()

        result = self.run_script("open.sh", "cursor")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.launched(), ["|".join(["open", str(self.tmp), "-a Cursor " + str(self.root)])])

    def test_says_how_to_install_when_the_cursor_app_cannot_be_opened(self):
        self.use_system("Darwin")
        (self.fake_bin / "cursor").unlink()
        (self.fake_bin / "open").write_text("#!/bin/sh\nexit 1\n")

        result = self.run_script("open.sh", "cursor")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing tool 'cursor' and could not open the Cursor app", result.stderr)
        self.assertIn("Install the Cursor app", result.stderr)

    def test_the_cursor_app_is_not_tried_outside_macos(self):
        self.use_system("Linux")
        (self.fake_bin / "cursor").unlink()

        result = self.run_script("open.sh", "cursor")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing tool 'cursor'. Install", result.stderr)
        self.assertEqual(self.launched(), [])

    def test_says_when_the_desktop_app_cannot_be_opened(self):
        (self.fake_bin / "open").write_text("#!/bin/sh\nexit 1\n")

        result = self.run_script("open.sh", "claude-desktop")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("could not open the Claude desktop app", result.stderr)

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
