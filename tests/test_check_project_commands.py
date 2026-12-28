import unittest

from support import REPO_ROOT, WorkspaceTestCase

FIELDS = {
    "Platform": "none",
    "Build": "none",
    "Fast tests": "`git --version`",
    "Slow tests": "none",
    "Format": "none",
    "Tickets": "none",
    "CI": "none",
}


def agents_text(fields, after=""):
    lines = "".join(f"- {name}: {value}\n" for name, value in fields.items())
    return f"# Demo\n\n## Project commands\n\nFor this project.\n\n{lines}{after}\n## Other\n\n- Deploy: `make deploy`\n"


class CheckProjectCommandsTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts")
        self.project = self.root / "repositories/demo"
        self.project.mkdir(parents=True)

    def write_agents(self, after="", **changes):
        fields = {name: value for name, value in {**FIELDS, **changes}.items() if value is not None}
        (self.project / "AGENTS.md").write_text(agents_text(fields, after))

    def check(self, project=None):
        return self.run_script("check-project-commands.py", project or str(self.project))

    def findings(self):
        result = self.check()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        return result.stdout.splitlines()

    def test_passes_with_every_field_in_shape(self):
        self.write_agents()

        result = self.check()

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(result.stdout, "check-project-commands: no problems in repositories/demo/AGENTS.md\n")

    def test_accepts_the_optional_fields_and_notes_after_a_value(self):
        self.write_agents(
            **{
                "CI": "none (the workflow is off on GitHub)",
                "Fast tests": "`git --version`. It prints the version",
                "Skip tests for": "`docs/**`, `README.md`",
                "Module tests": "none",
                "Ticket review": "no",
                "Checks": "none",
                "Review": "strict",
                "Light review for": "`docs/**`",
                "Balanced review for": "none",
                "Strict review for": "`hooks/**`",
                "PR artifacts": "yes",
            },
            after="\n- Always pass `--rerun`: without it the tests may not run.\n",
        )

        result = self.check()

        self.assertEqual(result.returncode, 0, result.stdout)

    def test_finds_a_project_by_its_name_in_the_registry_folder(self):
        self.write_agents()

        self.assertEqual(self.check("demo").returncode, 0)

    def test_reports_each_missing_field(self):
        self.write_agents(Build=None, CI=None)

        self.assertEqual(self.findings(), ["missing field: Build", "missing field: CI"])

    def test_reports_a_missing_section(self):
        (self.project / "AGENTS.md").write_text("# Demo\n\n- Build: none\n")

        self.assertEqual(self.findings(), ["AGENTS.md has no '## Project commands' section"])

    def test_reports_a_field_that_no_tool_reads(self):
        self.write_agents(**{"Fast test": "none", "Lint": "none"})

        self.assertEqual(
            self.findings(),
            [
                "unknown field 'Fast test': no tool reads it. Fix its name, or write it as a note under the list",
                "unknown field 'Lint': no tool reads it. Fix its name, or write it as a note under the list",
            ],
        )

    def test_reports_a_field_written_twice(self):
        self.write_agents(after="- Build: `git status`\n")

        self.assertEqual(self.findings(), ["'Build' is there more than once"])

    def test_reports_a_command_that_is_not_in_backticks(self):
        self.write_agents(**{"Build": "make build", "Fast tests": "`make test", "Format": ""})

        self.assertEqual(
            self.findings(),
            [
                "Build: write the command in backticks, or 'none'",
                "Fast tests: write the command in backticks, or 'none'",
                "Format: write the command in backticks, or 'none'",
            ],
        )

    def test_reports_a_value_that_is_not_one_of_the_choices(self):
        self.write_agents(**{"Platform": "web", "CI": "jenkins", "Review": "hard", "Ticket review": "maybe", "PR artifacts": "si"})

        self.assertEqual(
            self.findings(),
            [
                "Platform: 'web' is not one of ios, macos, android, none",
                "CI: 'jenkins' is not one of github-actions, xcode-cloud, none",
                "Review: 'hard' is not one of light, balanced, strict",
                "Ticket review: 'maybe' is not one of yes, no",
                "PR artifacts: 'si' is not one of yes, no",
            ],
        )

    def test_reports_a_program_that_is_not_installed(self):
        self.write_agents(Build="`no-such-tool-of-atelier build --fast`")

        self.assertEqual(self.findings(), ["Build: the program 'no-such-tool-of-atelier' is not on your PATH"])

    def test_reports_a_script_that_the_project_does_not_have(self):
        (self.project / "scripts").mkdir()
        (self.project / "scripts/test.sh").write_text("#!/bin/sh\n")
        self.write_agents(**{"Build": "`./gradlew assembleDebug`", "Fast tests": "`scripts/test.sh --all`"})

        self.assertEqual(self.findings(), ["Build: the script './gradlew' is not in the project"])

    def test_never_runs_a_command(self):
        marker = self.tmp / "ran"
        script = self.project / "build.sh"
        script.write_text(f"#!/bin/sh\ntouch '{marker}'\n")
        script.chmod(0o755)
        self.write_agents(Build="`./build.sh`")

        self.assertEqual(self.check().returncode, 0)
        self.assertFalse(marker.exists())

    def test_does_not_guess_the_program_of_a_command_that_starts_with_shell_syntax(self):
        self.write_agents(
            **{
                "Build": '`base="$(git merge-base main HEAD)" && no-such-tool-of-atelier`',
                "Fast tests": "`(cd engine && no-such-tool-of-atelier)`",
                "Format": "`cd app && no-such-tool-of-atelier`",
            }
        )

        self.assertEqual(self.check().returncode, 0)

    def test_reports_a_platform_that_the_repo_does_not_show(self):
        cases = {
            "ios": ([], "Platform is ios, but the repo shows no Xcode project and no Swift package"),
            "macos": (["gradlew"], "Platform is macos, but the repo shows a Gradle build: is it android?"),
            "android": (["Package.swift"], "Platform is android, but the repo shows Swift code: is it ios or macos?"),
            "none": (["app/build.gradle.kts"], "Platform is none, but the repo shows a Gradle build: is it android?"),
        }
        for platform, (files, finding) in cases.items():
            with self.subTest(platform=platform):
                for path in files:
                    (self.project / path).parent.mkdir(exist_ok=True)
                    (self.project / path).write_text("")
                self.write_agents(Platform=platform)

                self.assertEqual(self.findings(), [finding])

                for path in files:
                    (self.project / path).unlink()

    def test_accepts_a_platform_that_the_repo_shows(self):
        (self.project / "App.xcodeproj").mkdir()
        (self.project / "android").mkdir()
        (self.project / "android/gradlew").write_text("")
        for platform in ("ios", "macos", "android"):
            with self.subTest(platform=platform):
                self.write_agents(Platform=platform)

                self.assertEqual(self.check().returncode, 0)

    def test_reports_a_draft_that_nobody_reviewed(self):
        self.write_agents(after="\nDraft by Atelier: nobody checked these lines.\n")

        self.assertEqual(self.findings(), ["the draft note is still there: check each line, then delete the note"])

    def test_cannot_run_without_an_agents_file_or_a_project(self):
        cases = {str(self.project): "has no AGENTS.md", "missing": "no project 'missing'"}
        for project, reason in cases.items():
            with self.subTest(project=project):
                result = self.check(project)

                self.assertEqual(result.returncode, 2)
                self.assertIn(reason, result.stderr)

    def test_fails_with_the_usage_without_one_project(self):
        result = self.run_script("check-project-commands.py")

        self.assertEqual(result.returncode, 2)
        self.assertIn("usage: atelier check-project <name or path>", result.stderr)

    def test_ateliers_own_commands_pass(self):
        result = self.run_file(REPO_ROOT / "scripts/check-project-commands.py", str(REPO_ROOT))

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
