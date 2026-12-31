import os
import unittest

from test_doctor import DoctorFixture

OPTIONAL_COMMANDS = ("gh", "ffmpeg", "android")
SIGNED_OUT = 4


class DoctorOptionalToolsTests(DoctorFixture):
    def setUp(self):
        super().setUp()
        self.bin = self.tmp / "optional-bin"
        self.bin.mkdir()
        folders = [self.without_optional_commands(folder) for folder in self.env["PATH"].split(os.pathsep)]
        self.env["PATH"] = os.pathsep.join([str(self.bin), *folders])

    def without_optional_commands(self, folder):
        if not any(os.path.lexists(os.path.join(folder, name)) for name in OPTIONAL_COMMANDS):
            return folder
        copy = self.tmp / "path" / folder.strip("/").replace("/", "-")
        copy.mkdir(parents=True, exist_ok=True)
        for name in os.listdir(folder):
            if name not in OPTIONAL_COMMANDS and not os.path.lexists(copy / name):
                (copy / name).symlink_to(os.path.join(folder, name))
        return str(copy)

    def add_command(self, name, script="exit 0"):
        command = self.bin / name
        command.write_text(f"#!/bin/sh\n{script}\n")
        command.chmod(0o755)

    def add_gh(self, extensions="", exit_code=0):
        self.add_command(
            "gh", f"[ \"$*\" = 'extension list' ] || exit 2\nprintf '%s\\n' '{extensions}'\nexit {exit_code}"
        )

    def optional_lines(self):
        result = self.assert_healthy()
        self.assertEqual(result.stderr, "")
        return [line for line in result.stdout.splitlines() if line.startswith("Optional tools:")]

    def test_says_what_each_missing_tool_is_for_and_still_passes(self):
        self.assertEqual(
            self.optional_lines(),
            [
                "Optional tools: gh not installed; needed to open pull requests and read CI",
                "Optional tools: gh-pr-artifact not installed; needed to publish screenshots in a pull request",
                "Optional tools: ffmpeg not installed; needed to check a video before it is published, or turn it into a GIF",
                "Optional tools: android not installed; needed to see a Compose preview without an emulator",
            ],
        )

    def test_says_so_when_nothing_is_missing(self):
        self.add_gh("gh pr-artifact\tgithub/gh-pr-artifact\tv0.5.1")
        self.add_command("ffmpeg")
        self.add_command("android")

        self.assertEqual(self.optional_lines(), ["Optional tools: gh, gh-pr-artifact, ffmpeg and android are installed"])

    def test_does_not_take_another_extension_for_the_artifact_one(self):
        self.add_command("ffmpeg")
        self.add_command("android")

        for repository in ["someone/gh-pr-artifact", "my-github/gh-pr-artifact", "github/gh-pr-artifact-tools"]:
            with self.subTest(repository):
                self.add_gh(f"gh pr-artifact\t{repository}\tv1.0.0")

                self.assertEqual(
                    self.optional_lines(),
                    ["Optional tools: gh-pr-artifact not installed; needed to publish screenshots in a pull request"],
                )

    def test_asks_to_sign_in_when_gh_is_signed_out(self):
        self.add_gh(exit_code=SIGNED_OUT)
        self.add_command("ffmpeg")
        self.add_command("android")

        self.assertEqual(self.optional_lines(), ["Optional tools: gh is not signed in; run: gh auth login"])

    def test_says_that_it_cannot_check_the_extension_when_gh_fails(self):
        self.add_gh(exit_code=1)
        self.add_command("ffmpeg")
        self.add_command("android")

        self.assertEqual(
            self.optional_lines(), ["Optional tools: cannot check gh-pr-artifact; gh extension list failed"]
        )


if __name__ == "__main__":
    unittest.main()
