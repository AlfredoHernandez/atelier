import subprocess
import unittest

from support import REPO_ROOT
from swift_hook_support import SHARED_VERSION, SwiftHookFixture


class SwiftHookInstallTests(SwiftHookFixture):
    def test_installs_a_hook_that_git_can_run(self):
        result = self.hook("--install")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.hook_path.stat().st_mode & 0o100)

    def test_installing_twice_changes_nothing(self):
        self.install_hook()
        content = self.hook_path.read_text()

        result = self.hook("--install")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.hook_path.read_text(), content)

    def test_never_replaces_another_hook(self):
        self.hook_path.write_text("#!/bin/sh\necho mine\n")

        result = self.hook("--install")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already has a pre-commit hook", result.stderr)
        self.assertIn("swift-format-staged.sh", result.stderr)
        self.assertEqual(self.hook_path.read_text(), "#!/bin/sh\necho mine\n")

    def test_never_writes_to_a_shared_hooks_folder(self):
        self.git("-C", str(self.project), "config", "core.hooksPath", str(self.tmp / "shared"))

        result = self.hook("--install")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("core.hooksPath", result.stderr)
        self.assertFalse((self.tmp / "shared").exists())

    def test_uninstall_removes_the_hook(self):
        self.install_hook()

        result = self.hook("--uninstall")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.hook_path.exists())

    def test_uninstall_keeps_another_hook(self):
        self.hook_path.write_text("#!/bin/sh\necho mine\n")

        result = self.hook("--uninstall")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.hook_path.read_text(), "#!/bin/sh\necho mine\n")

    def test_rejects_a_project_that_is_not_in_the_registry(self):
        result = self.run_script("swift-hook.sh", "--install", "other")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not in the registry", result.stderr)

    def test_rejects_a_folder_that_is_not_a_repo(self):
        (self.root / "repositories/empty").mkdir()
        self.write_registry([self.entry("empty")])

        result = self.run_script("swift-hook.sh", "--install", "empty")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not a cloned repo", result.stderr)

    def test_never_installs_into_the_atelier_repo(self):
        self.git("init", "-q", str(self.root))
        (self.root / "repositories/broken/.git").mkdir(parents=True)
        self.write_registry([self.entry("broken")])

        result = self.run_script("swift-hook.sh", "--install", "broken")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not a cloned repo", result.stderr)
        self.assertFalse((self.root / ".git/hooks/pre-commit").exists())

    def test_works_in_a_folder_with_a_quote_in_its_path(self):
        renamed = self.tmp / "it's here" / "atelier"
        renamed.parent.mkdir()
        self.root.rename(renamed)
        self.root = renamed
        self.project = renamed / "repositories/demo"
        self.install_hook()
        self.write("A.swift", "let a = 1\n")

        result = self.commit_all()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.committed("A.swift"), "let a = 1\n// formatted")


class SwiftHookCommitTests(SwiftHookFixture):
    def setUp(self):
        super().setUp()
        self.install_hook()

    def test_a_commit_includes_the_formatted_swift_files(self):
        self.write("A.swift", "let a = 1\n")
        self.write("notes.txt", "text\n")

        result = self.commit_all()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.committed("A.swift"), "let a = 1\n// formatted")
        self.assertEqual(self.committed("notes.txt"), "text")
        self.assertEqual(self.status(), "")

    def test_formats_only_the_files_of_the_commit(self):
        self.write("A.swift", "let a = 1\n")
        self.write("B.swift", "let b = 1\n")
        self.stage("A.swift")

        result = self.commit()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.project / "B.swift").read_text(), "let b = 1\n")

    def test_handles_unusual_file_names(self):
        names = ["My View.swift", "-dash.swift", "[a].swift", "ñ.swift"]
        for name in names:
            self.write(name, "let a = 1\n")

        result = self.commit_all()

        self.assertEqual(result.returncode, 0, result.stderr)
        for name in names:
            with self.subTest(name=name):
                self.assertEqual(self.committed(name), "let a = 1\n// formatted")

    def test_stops_when_the_staged_part_of_a_file_is_not_formatted(self):
        self.write("A.swift", "let a = 1\n")
        self.stage("A.swift")
        self.write("A.swift", "let a = 1\nlet later = 2\n")

        result = self.commit()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("partly staged", result.stderr)
        self.assertIn("A.swift", result.stderr)
        self.assertEqual((self.project / "A.swift").read_text(), "let a = 1\nlet later = 2\n")

    def test_commits_a_formatted_part_and_leaves_the_rest_out(self):
        self.write("A.swift", "let a = 1\n// formatted\n")
        self.stage("A.swift")
        self.write("A.swift", "let a = 1\n// formatted\nlet later = 2\n")

        result = self.commit()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.committed("A.swift"), "let a = 1\n// formatted")
        self.assertEqual((self.project / "A.swift").read_text(), "let a = 1\n// formatted\nlet later = 2\n")
        self.assertEqual(self.status(), "M A.swift")

    def test_formats_the_other_files_when_one_is_partly_staged(self):
        self.write("A.swift", "// formatted\n")
        self.write("B.swift", "let b = 1\n")
        self.stage("A.swift")
        self.stage("B.swift")
        self.write("A.swift", "// formatted\nlet later = 2\n")

        result = self.commit()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.committed("A.swift"), "// formatted")
        self.assertEqual(self.committed("B.swift"), "let b = 1\n// formatted")

    def test_commit_with_all_formats_the_changes(self):
        self.write("A.swift", "let a = 1\n")
        self.commit_all()
        self.write("A.swift", "let a = 2\n")

        result = self.commit("-a")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.committed("A.swift"), "let a = 2\n// formatted")
        self.assertEqual(self.status(), "")

    def test_stops_a_commit_that_names_paths(self):
        self.write("A.swift", "let a = 1\n")
        self.commit_all()
        self.write("A.swift", "let a = 2\n")

        result = self.commit("A.swift")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("without paths", result.stderr)
        self.assertEqual((self.project / "A.swift").read_text(), "let a = 2\n")

    def test_does_not_format_a_merge_commit(self):
        self.write("A.swift", "let a = 1\n")
        self.stage("A.swift")
        head = self.git("-C", str(self.project), "rev-parse", "HEAD")
        (self.project / ".git/MERGE_HEAD").write_text(head + "\n")

        result = self.commit()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("merge", result.stderr)
        self.assertEqual(self.formatter_calls(), [])

    def test_git_pathspec_options_do_not_change_which_files_are_formatted(self):
        (self.project / "Sources").mkdir()
        for option in ["--literal-pathspecs", "--glob-pathspecs", "--icase-pathspecs"]:
            with self.subTest(option=option):
                name = "Sources/" + option.strip("-") + ".swift"
                self.write(name, "let a = 1\n")
                self.stage(name)
                command = ["git", option, "-C", str(self.project), "commit", "-q", "-m", "Change"]

                result = subprocess.run(command, env=self.env, capture_output=True, text=True)

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.committed(name), "let a = 1\n// formatted")

    def test_commits_a_tracked_file_in_an_ignored_folder(self):
        (self.project / "Ignored").mkdir()
        self.write(".gitignore", "Ignored/\n")
        self.write("Ignored/I.swift", "let a = 1\n")
        self.git("-C", str(self.project), "add", "-f", ".gitignore", "Ignored/I.swift")

        result = self.commit()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.committed("Ignored/I.swift"), "let a = 1\n// formatted")

    def test_a_failed_format_leaves_the_files_as_they_were(self):
        self.add_formatter('#!/bin/sh\necho changed >>./A.swift\nexit 1\n')
        self.write("A.swift", "let a = 1\n")
        self.stage("A.swift")

        result = self.commit()

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.project / "A.swift").read_text(), "let a = 1\n")
        self.assertEqual(self.status(), "A  A.swift")

    def test_a_failed_format_with_commit_all_keeps_the_uncommitted_changes(self):
        self.write("A.swift", "let a = 1\n")
        self.commit_all()
        self.write("A.swift", "let a = 2\n")
        self.add_formatter('#!/bin/sh\necho changed >>./A.swift\nexit 1\n')

        result = self.commit("-a")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual((self.project / "A.swift").read_text(), "let a = 2\n")

    def test_the_lint_of_a_partial_file_does_not_print_its_content(self):
        self.add_formatter("#!/bin/sh\ncat\n")
        self.write("A.swift", "let secret = 1\n")
        self.stage("A.swift")
        self.write("A.swift", "let secret = 2\n")

        result = self.commit()

        self.assertNotIn("let secret", result.stdout + result.stderr)

    def test_skips_links(self):
        (self.tmp / "outside.swift").write_text("let a = 1\n")
        (self.project / "Link.swift").symlink_to(self.tmp / "outside.swift")

        result = self.commit_all()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.tmp / "outside.swift").read_text(), "let a = 1\n")

    def test_commits_without_swift_files_do_not_need_swiftformat(self):
        (self.fake_bin / "swiftformat").unlink()
        self.write("notes.txt", "text\n")

        result = self.commit_all()

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_stops_when_swiftformat_is_missing(self):
        (self.fake_bin / "swiftformat").unlink()
        self.write("A.swift", "let a = 1\n")

        result = self.commit_all()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("brew install swiftformat", result.stderr)

    def test_stops_when_swiftformat_fails(self):
        self.add_formatter("#!/bin/sh\nexit 1\n")
        self.write("A.swift", "let a = 1\n")

        result = self.commit_all()

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("could not format", result.stderr)


class SwiftHookSettingsTests(SwiftHookFixture):
    def setUp(self):
        super().setUp()
        self.install_hook()
        self.write("A.swift", "let a = 1\n")

    def only_call(self):
        calls = self.formatter_calls()
        self.assertEqual(len(calls), 1)
        return calls[0]

    def test_uses_the_atelier_settings(self):
        self.commit_all()

        call = self.only_call()
        self.assertIn("--swift-version " + SHARED_VERSION, call["arguments"])
        self.assertIn("--indent tab", call["config"])

    def test_adds_the_users_local_settings(self):
        (self.root / "config/swift.local.swiftformat").write_text('--header "mine"\n')

        self.commit_all()

        self.assertIn("--indent tab", self.only_call()["config"])
        self.assertIn('--header "mine"', self.only_call()["config"])

    def test_the_project_settings_win(self):
        self.write(".swiftformat", "--indent 2\n")
        (self.root / "config/swift.local.swiftformat").write_text('--header "mine"\n')

        self.commit_all()

        self.assertNotIn("--config", self.only_call()["arguments"])

    def test_only_the_files_at_the_project_root_replace_the_atelier_settings(self):
        (self.project / "Package").mkdir()
        self.write("Package/.swiftformat", "--indent 2\n")
        self.write("Package/.swift-version", "5.0\n")

        self.commit_all()

        self.assertIn("--config", self.only_call()["arguments"])
        self.assertIn("--swift-version " + SHARED_VERSION, self.only_call()["arguments"])

    def test_excludes_in_the_settings_are_relative_to_the_project(self):
        (self.root / "config/swift.local.swiftformat").write_text("--exclude Generated,Pods\n--exclude  **/*.pb.swift\n")

        self.commit_all()

        self.assertIn("--exclude Generated,Pods,**/*.pb.swift", self.only_call()["arguments"])

    def test_the_project_swift_version_wins(self):
        self.write(".swift-version", "5.9\n")

        self.commit_all()

        self.assertNotIn("--swift-version", self.only_call()["arguments"])


class SwiftFormatFilesTests(SwiftHookFixture):
    def format_files(self, *files, folder=None):
        command = [str(self.root / "scripts/swift-format.sh"), *files]
        return subprocess.run(
            command, cwd=str(folder or self.project), env=self.env, capture_output=True, text=True
        )

    def test_formats_only_the_given_files_with_the_atelier_settings(self):
        self.write("My View.swift", "let a = 1\n")
        self.write("B.swift", "let b = 1\n")

        result = self.format_files("My View.swift")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.project / "My View.swift").read_text(), "let a = 1\n// formatted\n")
        self.assertEqual((self.project / "B.swift").read_text(), "let b = 1\n")
        self.assertIn("--indent tab", self.formatter_calls()[0]["config"])
        self.assertEqual(self.status().count("??"), 2)

    def test_rejects_what_is_not_a_swift_file(self):
        (self.project / "Folder.swift").mkdir()
        self.write("notes.txt", "text\n")
        (self.tmp / "outside.swift").write_text("let a = 1\n")
        (self.project / "Link.swift").symlink_to(self.tmp / "outside.swift")
        for arguments in [[], ["."], ["Folder.swift"], ["notes.txt"], ["Missing.swift"], ["--lint"], ["Link.swift"]]:
            with self.subTest(arguments=arguments):
                result = self.format_files(*arguments)

                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.formatter_calls(), [])

    def test_must_run_at_the_root_of_a_repo(self):
        (self.project / "Sources").mkdir()
        self.write("Sources/A.swift", "let a = 1\n")

        result = self.format_files("A.swift", folder=self.project / "Sources")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("root of the repo", result.stderr)
        self.assertEqual(self.formatter_calls(), [])


class SwiftHookAddProjectTests(SwiftHookFixture):
    def add(self, name, files):
        return self.run_script("add-project.sh", self.make_remote(name, files=files))

    def test_a_new_swift_project_gets_the_hook(self):
        result = self.add("app", {"App.swift": "let a = 1\n"})

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.root / "repositories/app/.git/hooks/pre-commit").is_file())

    def test_a_project_without_swift_gets_no_hook(self):
        result = self.add("web", {"README.md": "web\n"})

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / "repositories/web/.git/hooks/pre-commit").exists())


class SharedSwiftSettingsTests(unittest.TestCase):
    def test_the_shared_config_adds_no_header(self):
        shared = (REPO_ROOT / "config/swift/.swiftformat").read_text()

        self.assertNotIn("--header", shared)
        self.assertEqual((REPO_ROOT / "config/swift/.swift-version").read_text(), "6.2\n")


if __name__ == "__main__":
    unittest.main()
