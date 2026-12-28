import unittest

from support import WorkspaceTestCase
from test_project_commands import REQUIRED_FIELDS, project_commands

NOTHING_FOUND = {
    "Platform": "none",
    "Build": "none",
    "Fast tests": "none",
    "Slow tests": "none",
    "Format": "none",
    "Tickets": "none",
    "CI": "none",
}


class DraftAgentsTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts")
        self.project = self.root / "repositories/demo"
        self.project.mkdir(parents=True)
        self.agents = self.project / "AGENTS.md"

    def add(self, *paths, text=""):
        for path in paths:
            target = self.project / path
            if path.endswith("/"):
                target.mkdir(parents=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)

    def add_android_build(self, path):
        self.add(path, text='plugins {\n    id("com.android.application")\n}\n')

    def draft(self):
        return self.run_script("draft-agents.py", str(self.project))

    def drafted(self):
        result = self.draft()
        self.assertEqual(result.returncode, 0, result.stderr)
        return project_commands(self.agents.read_text())

    def test_a_repo_that_shows_nothing_gets_none_in_every_field(self):
        self.add("README.md")

        self.assertEqual(self.drafted(), NOTHING_FOUND)

    def test_writes_every_field_that_a_project_needs_in_their_order(self):
        self.assertEqual(list(self.drafted()), REQUIRED_FIELDS)

    def test_guesses_the_commands_of_a_swift_package(self):
        self.add("Package.swift")

        self.assertEqual(
            self.drafted(), {**NOTHING_FOUND, "Platform": "ios", "Build": "`swift build`", "Fast tests": "`swift test`"}
        )

    def test_guesses_the_build_of_an_xcode_project_and_not_its_tests(self):
        self.add("My App.xcodeproj/")

        self.assertEqual(
            self.drafted(),
            {
                **NOTHING_FOUND,
                "Platform": "ios",
                "Build": "`xcodebuild build -project 'My App.xcodeproj' -scheme 'My App' "
                "-destination 'generic/platform=iOS Simulator'`",
            },
        )

    def test_prefers_the_workspace_to_the_project(self):
        self.add("Demo.xcodeproj/project.xcworkspace/", "Demo.xcworkspace/")

        self.assertEqual(
            self.drafted()["Build"],
            "`xcodebuild build -workspace Demo.xcworkspace -scheme Demo -destination 'generic/platform=iOS Simulator'`",
        )

    def test_guesses_the_commands_of_a_gradle_project_with_its_wrapper(self):
        self.add("gradlew")
        self.add_android_build("app/build.gradle.kts")

        self.assertEqual(
            self.drafted(),
            {
                **NOTHING_FOUND,
                "Platform": "android",
                "Build": "`./gradlew assembleDebug`",
                "Fast tests": "`./gradlew testDebugUnitTest`",
            },
        )

    def test_a_gradle_project_with_no_wrapper_uses_the_installed_gradle(self):
        self.add_android_build("build.gradle")

        self.assertEqual(self.drafted()["Build"], "`gradle assembleDebug`")

    def test_finds_the_android_plugin_in_the_version_catalog(self):
        self.add("gradlew", "settings.gradle.kts", "app/build.gradle.kts")
        self.add("gradle/libs.versions.toml", text='[plugins]\nandroid = { id = "com.android.application" }\n')

        self.assertEqual(self.drafted()["Platform"], "android")

    def test_a_gradle_project_that_names_no_android_plugin_is_not_an_android_app(self):
        self.add("gradlew", "build.gradle.kts", "settings.gradle.kts")

        self.assertEqual(
            self.drafted(),
            {**NOTHING_FOUND, "Build": "`./gradlew assemble`", "Fast tests": "`./gradlew test`"},
        )

    def test_swift_wins_in_a_repo_that_shows_both_in_its_folder(self):
        self.add("Package.swift", "gradlew")

        self.assertEqual(self.drafted()["Platform"], "ios")

    def test_what_the_top_folder_shows_wins_over_a_folder_below(self):
        self.add("gradlew", "iosApp/iosApp.xcodeproj/")
        self.add_android_build("composeApp/build.gradle.kts")

        self.assertEqual(
            self.drafted(),
            {
                **NOTHING_FOUND,
                "Platform": "android",
                "Build": "`./gradlew assembleDebug`",
                "Fast tests": "`./gradlew testDebugUnitTest`",
            },
        )

    def test_names_xcode_cloud_when_the_repo_has_its_scripts_and_no_workflow(self):
        for folder in ("ci_scripts/", "App/ci_scripts/"):
            with self.subTest(folder=folder):
                self.add(folder)

                self.assertEqual(self.drafted()["CI"], "xcode-cloud")

                self.agents.unlink()
                (self.project / folder).rmdir()

    def test_finds_a_project_one_folder_down_but_guesses_no_command_for_it(self):
        self.add("app/Demo.xcodeproj/")

        self.assertEqual(self.drafted(), {**NOTHING_FOUND, "Platform": "ios"})

    def test_an_android_build_one_folder_down_gives_only_the_platform(self):
        self.add_android_build("android/build.gradle")

        self.assertEqual(self.drafted(), {**NOTHING_FOUND, "Platform": "android"})

    def test_names_github_actions_when_the_repo_has_a_workflow(self):
        for workflow, ci in {"ci.yml": "github-actions", "ci.yaml": "github-actions", "notes.md": "none"}.items():
            with self.subTest(workflow=workflow):
                self.add(".github/workflows/" + workflow)

                self.assertEqual(self.drafted()["CI"], ci)

                self.agents.unlink()
                (self.project / ".github/workflows" / workflow).unlink()

    def test_the_note_names_the_guessed_lines_and_asks_for_a_review(self):
        self.add("Package.swift", ".github/workflows/ci.yml")
        self.drafted()

        text = self.agents.read_text()

        self.assertTrue(text.startswith("# demo\n\n## Project commands\n\n- Platform: ios\n"), text)
        self.assertIn(
            "\nDraft by Atelier: nobody checked these lines. "
            "It guessed Platform, Build, Fast tests and CI from the files in this repo.",
            text,
        )
        self.assertIn("docs/project-commands.md", text)

    def test_the_note_says_which_fields_are_not_known(self):
        self.add("Package.swift")
        self.drafted()

        self.assertIn(
            "It does not know Slow tests, Format, Tickets and CI: "
            "there, `none` means not known, not that the project has none.",
            self.agents.read_text(),
        )

    def test_the_note_of_a_repo_that_shows_nothing_names_no_guess(self):
        self.drafted()

        text = self.agents.read_text()
        self.assertNotIn("It guessed", text)
        self.assertIn("It does not know Platform, Build, Fast tests, Slow tests, Format, Tickets and CI:", text)

    def test_the_note_says_that_the_file_is_new_and_to_commit_it(self):
        self.drafted()

        self.assertIn(
            "This file is new and git does not track it: check each line, fix it, delete this note "
            "and commit the file in the project.",
            self.agents.read_text(),
        )

    def test_the_note_ends_by_telling_an_agent_to_ask_the_user_first(self):
        self.drafted()

        self.assertTrue(
            self.agents.read_text().endswith(
                "An agent that reads this note shows these lines to the user "
                "and asks them to confirm before it uses any of them.\n"
            )
        )

    def test_the_check_accepts_the_draft_and_reports_only_its_note(self):
        self.add("README.md")
        self.drafted()

        result = self.run_script("check-project-commands.py", str(self.project))

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, "the draft note is still there: check each line, then delete the note\n")

    def test_never_writes_over_an_agents_file(self):
        self.agents.write_text("# Mine\n")

        result = self.draft()

        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.agents.read_text(), "# Mine\n")

    def test_never_writes_through_a_link(self):
        target = self.tmp / "elsewhere.md"
        self.agents.symlink_to(target)

        result = self.draft()

        self.assertEqual(result.returncode, 1)
        self.assertFalse(target.exists())

    def test_cannot_run_without_a_project_folder(self):
        for arguments in ([], [str(self.project / "missing")]):
            with self.subTest(arguments=arguments):
                result = self.run_script("draft-agents.py", *arguments)

                self.assertEqual(result.returncode, 2)
                self.assertNotEqual(result.stderr, "")


if __name__ == "__main__":
    unittest.main()
