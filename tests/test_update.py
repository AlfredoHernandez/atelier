import os
import shutil
import time
import unittest

from support import REPO_ROOT, WorkspaceTestCase

INSTALLED = [
    ".gitignore",
    "setup.sh",
    "update.sh",
    "scripts",
    "config/repositories.template.json",
    "config/roles.json",
    "config/hooks",
    "hooks",
    "rules/swift.md",
]


class UpdateFixture(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.upstream = self.tmp / "upstream"
        self.git("init", "-q", str(self.upstream))
        self.git("-C", str(self.upstream), "symbolic-ref", "HEAD", "refs/heads/main")
        for relative in INSTALLED:
            self.copy_into_upstream(relative)
        self.write_upstream("CHANGELOG.md", "# Changelog\n")
        self.release("v0.1.0", "First version")
        self.root.rmdir()
        self.git("clone", "-q", str(self.upstream), str(self.root))

    def copy_into_upstream(self, relative):
        source = REPO_ROOT / relative
        target = self.upstream / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, target, symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(source, target)

    def write_upstream(self, relative, content):
        path = self.upstream / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def commit_upstream(self, message):
        self.git("-C", str(self.upstream), "add", ".")
        self.git("-C", str(self.upstream), "commit", "-q", "-m", message)

    def release(self, tag, message):
        self.commit_upstream(message)
        self.git("-C", str(self.upstream), "tag", tag)

    def add_changelog_line(self, line):
        path = self.upstream / "CHANGELOG.md"
        path.write_text(path.read_text() + line + "\n")

    def release_empty(self, tag):
        self.git("-C", str(self.upstream), "commit", "-q", "--allow-empty", "-m", "Release " + tag)
        self.git("-C", str(self.upstream), "tag", tag)

    def commit_locally(self, relative):
        (self.root / relative).write_text("mine\n")
        self.git("-C", str(self.root), "add", relative)
        self.git("-C", str(self.root), "commit", "-q", "-m", "Local work")

    def head(self, repo=None):
        return self.git("-C", str(repo or self.root), "rev-parse", "HEAD")

    def commit_of(self, ref):
        return self.git("-C", str(self.upstream), "rev-parse", ref + "^{commit}")

    def update(self, *args):
        return self.run_file(self.root / "update.sh", *args)

    def follow_branch(self, branch):
        self.git("-C", str(self.upstream), "branch", branch)
        self.git("-C", str(self.root), "fetch", "-q", "origin")
        self.git("-C", str(self.root), "switch", "-q", branch)

    def commit_upstream_on(self, branch, message):
        self.git("-C", str(self.upstream), "switch", "-q", branch)
        self.write_upstream("NOTES.md", message + "\n")
        self.commit_upstream(message)
        self.git("-C", str(self.upstream), "switch", "-q", "main")


class UpdateCheckTests(UpdateFixture):
    def test_says_it_is_up_to_date_when_there_is_no_new_release(self):
        result = self.update("--check")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("up to date with v0.1.0", result.stdout)

    def test_shows_the_new_release_and_its_changelog_without_changing_anything(self):
        before = self.head()
        self.add_changelog_line("- A new skill.")
        self.release("v0.2.0", "Add a skill")

        result = self.update("--check")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("v0.2.0", result.stdout)
        self.assertIn("- A new skill.", result.stdout)
        self.assertIn("CHANGELOG.md", result.stdout)
        self.assertEqual(self.head(), before)

    def test_lists_the_commits_when_the_changelog_did_not_change(self):
        self.write_upstream("rules/kotlin.md", "# Kotlin\n")
        self.release("v0.2.0", "Add the Kotlin rule")

        result = self.update("--check")

        self.assertIn("Add the Kotlin rule", result.stdout)

    def test_counts_a_version_with_more_digits_as_newer(self):
        self.git("-C", str(self.upstream), "tag", "v0.9.0", "v0.1.0")
        self.git("-C", str(self.upstream), "commit", "-q", "--allow-empty", "-m", "Release v0.10.0")
        self.git("-C", str(self.upstream), "tag", "v0.10.0")

        result = self.update("--check")

        self.assertIn("v0.10.0", result.stdout)

    def test_main_channel_follows_the_tip_of_main(self):
        self.write_upstream("NOTES.md", "not released\n")
        self.commit_upstream("Work after the release")

        result = self.update("--check", "--main")

        self.assertIn("origin/main", result.stdout)
        self.assertIn("Work after the release", result.stdout)

    def test_follows_an_annotated_release_tag(self):
        self.write_upstream("rules/kotlin.md", "# Kotlin\n")
        self.commit_upstream("Add the Kotlin rule")
        self.git("-C", str(self.upstream), "tag", "-a", "v0.2.0", "-m", "Version 0.2.0")

        result = self.update("--check")

        self.assertIn("Add the Kotlin rule", result.stdout)

    def test_prefers_the_final_release_to_its_release_candidate(self):
        self.release_empty("v0.2.0-rc1")
        self.git("-C", str(self.upstream), "tag", "v0.2.0", "v0.1.0")

        result = self.update("--check")

        self.assertIn("up to date with v0.2.0", result.stdout)

    def test_ignores_a_release_tag_that_is_not_on_main(self):
        self.git("-C", str(self.upstream), "switch", "-q", "-c", "release/0.2.0")
        self.release_empty("v0.2.0")
        self.git("-C", str(self.upstream), "switch", "-q", "main")

        result = self.update("--check")

        self.assertIn("up to date with v0.1.0", result.stdout)

    def test_check_fails_when_main_cannot_move_forward(self):
        self.commit_locally("NOTES.md")
        self.release_empty("v0.2.0")

        result = self.update("--check")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("git log --oneline v0.2.0..main", result.stderr)

    def test_check_fails_when_tracked_files_have_changes(self):
        (self.root / "setup.sh").write_text("mine\n")
        self.release_empty("v0.2.0")

        result = self.update("--check")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("setup.sh", result.stderr)
        self.assertEqual((self.root / "setup.sh").read_text(), "mine\n")

    def test_shows_why_the_fetch_failed(self):
        self.git("-C", str(self.root), "tag", "v0.2.0")
        self.release_empty("v0.2.0")

        result = self.update("--check")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("would clobber existing tag", result.stderr)
        self.assertIn("git tag -d", result.stderr)

    def test_rejects_an_unknown_option(self):
        result = self.update("--force")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("usage: ./update.sh", result.stderr)

    def test_rejects_check_with_yes(self):
        for args in (["--check", "--yes"], ["--yes", "--check"]):
            with self.subTest(args=args):
                result = self.update(*args)

                self.assertNotEqual(result.returncode, 0)
                self.assertIn("usage: ./update.sh", result.stderr)


class UpdateStatusTests(UpdateFixture):
    def test_prints_one_line_when_a_new_release_exists(self):
        before = self.head()
        self.release_empty("v0.2.0")

        result = self.update("--status")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 1)
        self.assertIn("v0.2.0", result.stdout)
        self.assertTrue(result.stdout.endswith("run ./update.sh\n"), result.stdout)
        self.assertEqual(self.head(), before)

    def test_prints_nothing_when_up_to_date(self):
        result = self.update("--status")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_uses_the_refs_it_has_when_origin_cannot_be_reached(self):
        self.release_empty("v0.2.0")
        self.git("-C", str(self.root), "fetch", "-q", "--tags", "origin")
        self.git("-C", str(self.root), "remote", "set-url", "origin", str(self.tmp / "missing"))
        (self.root / ".git/FETCH_HEAD").unlink()

        result = self.update("--status")

        self.assertEqual(result.returncode, 0)
        self.assertIn("v0.2.0", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_is_silent_when_it_cannot_tell(self):
        self.git("-C", str(self.root), "remote", "set-url", "origin", str(self.tmp / "missing"))
        self.git("-C", str(self.root), "update-ref", "-d", "refs/remotes/origin/main")

        result = self.update("--status")

        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_is_silent_on_another_branch(self):
        self.git("-C", str(self.root), "switch", "-q", "-c", "feature/mine")
        self.release_empty("v0.2.0")

        result = self.update("--status")

        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_main_channel_reports_new_commits_on_main(self):
        self.write_upstream("NOTES.md", "not released\n")
        self.commit_upstream("Work after the release")

        result = self.update("--status", "--main")

        self.assertIn("origin/main", result.stdout)
        self.assertTrue(result.stdout.endswith("run ./update.sh --main\n"), result.stdout)

    def test_is_silent_when_main_cannot_move_forward(self):
        self.commit_locally("NOTES.md")
        self.release_empty("v0.2.0")

        result = self.update("--status")

        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_is_silent_on_a_detached_head(self):
        self.git("-C", str(self.root), "switch", "-q", "--detach")
        self.release_empty("v0.2.0")

        result = self.update("--status")

        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_skips_the_fetch_when_the_last_one_is_recent(self):
        self.git("-C", str(self.root), "fetch", "-q", "origin")
        self.release_empty("v0.2.0")

        result = self.update("--status")

        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_fetches_again_when_the_last_fetch_is_old(self):
        self.git("-C", str(self.root), "fetch", "-q", "origin")
        seven_hours_ago = time.time() - 7 * 3600
        os.utime(self.root / ".git/FETCH_HEAD", (seven_hours_ago, seven_hours_ago))
        self.release_empty("v0.2.0")

        result = self.update("--status")

        self.assertIn("v0.2.0", result.stdout)

    def test_fetches_over_ssh_in_batch_mode(self):
        self.use_ssh_remote()

        result = self.update("--status")

        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertIn("BatchMode=yes", self.ssh_log.read_text())

    def test_keeps_the_users_own_ssh_command(self):
        for name, value in (("GIT_SSH_COMMAND", "own-ssh"), ("GIT_SSH", "own-ssh"), ("core.sshCommand", "own-ssh")):
            with self.subTest(name=name):
                self.use_ssh_remote()
                own_log = self.tmp / "own.log"
                self.write_recorder("own-ssh", own_log)
                if name.startswith("core."):
                    self.git("-C", str(self.root), "config", name, value)
                else:
                    self.env[name] = value

                self.update("--status")

                self.assertTrue(own_log.exists())
                self.assertFalse(self.ssh_log.exists())

    def test_turns_off_password_helpers(self):
        self.use_ssh_remote()
        self.env["GIT_ASKPASS"] = "askpass"

        self.update("--status")

        seen = self.ssh_log.read_text()
        for line in (
            "GIT_ASKPASS=",
            "SSH_ASKPASS_REQUIRE=never",
            "GIT_TERMINAL_PROMPT=0",
            "GCM_INTERACTIVE=never",
            "GIT_HTTP_LOW_SPEED=1000/5",
        ):
            with self.subTest(line=line):
                self.assertIn(line + "\n", seen)

    def use_ssh_remote(self):
        self.env = {k: v for k, v in self.env.items() if k not in ("GIT_SSH", "GIT_SSH_COMMAND")}
        (self.root / ".git/FETCH_HEAD").unlink(missing_ok=True)
        self.ssh_log = self.tmp / "ssh.log"
        self.ssh_log.unlink(missing_ok=True)
        self.write_recorder("ssh", self.ssh_log)
        self.git("-C", str(self.root), "remote", "set-url", "origin", "ssh://example.invalid/atelier.git")

    def write_recorder(self, name, log):
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir(exist_ok=True)
        log.unlink(missing_ok=True)
        recorder = bin_dir / name
        recorder.write_text(
            "#!/bin/sh\n"
            f'echo "$@" >> "{log}"\n'
            f'echo "GIT_ASKPASS=$GIT_ASKPASS" >> "{log}"\n'
            f'echo "SSH_ASKPASS_REQUIRE=$SSH_ASKPASS_REQUIRE" >> "{log}"\n'
            f'echo "GIT_TERMINAL_PROMPT=$GIT_TERMINAL_PROMPT" >> "{log}"\n'
            f'echo "GCM_INTERACTIVE=$GCM_INTERACTIVE" >> "{log}"\n'
            f'echo "GIT_HTTP_LOW_SPEED=$GIT_HTTP_LOW_SPEED_LIMIT/$GIT_HTTP_LOW_SPEED_TIME" >> "{log}"\n'
            "exit 255\n"
        )
        recorder.chmod(0o755)
        if str(bin_dir) not in self.env["PATH"]:
            self.env["PATH"] = f"{bin_dir}:{self.env['PATH']}"

    def test_rejects_status_with_check_or_yes(self):
        for other in ("--check", "--yes"):
            with self.subTest(other=other):
                result = self.update("--status", other)

                self.assertNotEqual(result.returncode, 0)
                self.assertIn("usage: ./update.sh", result.stderr)


class UpdateApplyTests(UpdateFixture):
    def test_moves_main_to_the_latest_release_and_not_past_it(self):
        self.write_upstream("rules/kotlin.md", "# Kotlin\n")
        self.release("v0.2.0", "Add the Kotlin rule")
        self.write_upstream("NOTES.md", "not released\n")
        self.commit_upstream("Work after the release")

        result = self.update("--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.head(), self.commit_of("v0.2.0"))

    def test_main_channel_moves_main_to_the_tip(self):
        self.write_upstream("NOTES.md", "not released\n")
        self.commit_upstream("Work after the release")

        result = self.update("--yes", "--main")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.head(), self.commit_of("main"))

    def test_runs_setup_so_new_rules_get_their_links(self):
        self.write_upstream("rules/kotlin.md", "# Kotlin\n")
        self.release("v0.2.0", "Add the Kotlin rule")

        result = self.update("--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(os.readlink(self.root / ".claude/rules/kotlin.md"), "../../rules/kotlin.md")
        self.assertIn("./scripts/doctor.sh", result.stdout)

    def test_can_replace_its_own_script(self):
        self.write_upstream("scripts/update.sh", "#!/usr/bin/env bash\necho replaced\n")
        self.release("v0.2.0", "Rewrite the update script")

        result = self.update("--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.head(), self.commit_of("v0.2.0"))
        self.assertNotIn("replaced", result.stdout)

    def test_does_not_run_setup_when_up_to_date(self):
        result = self.update("--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("./scripts/doctor.sh", result.stdout)

    def test_fails_without_yes_outside_a_terminal(self):
        before = self.head()
        self.release_with_a_change()

        result = self.update()

        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(result.stderr.endswith("run: ./update.sh --yes\n"), result.stderr)
        self.assertEqual(self.head(), before)

    def test_suggests_the_main_channel_when_it_fails_without_yes(self):
        self.write_upstream("NOTES.md", "not released\n")
        self.commit_upstream("Work after the release")

        result = self.update("--main")

        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(result.stderr.endswith("run: ./update.sh --yes --main\n"), result.stderr)

    def test_shows_why_git_could_not_move_main(self):
        self.release_with_a_change()
        (self.root / "rules/kotlin.md").write_text("mine\n")

        result = self.update("--yes")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("untracked working tree files would be overwritten", result.stderr)
        self.assertNotIn("git log --oneline", result.stderr)
        self.assertEqual((self.root / "rules/kotlin.md").read_text(), "mine\n")

    def test_keeps_uncommitted_changes_and_changes_nothing(self):
        before = self.head()
        (self.root / "setup.sh").write_text("mine\n")
        self.release_with_a_change()

        result = self.update("--yes")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("setup.sh", result.stderr)
        self.assertEqual((self.root / "setup.sh").read_text(), "mine\n")
        self.assertEqual(self.head(), before)

    def test_stops_when_main_has_its_own_commits(self):
        self.commit_locally("NOTES.md")
        before = self.head()
        self.release_with_a_change()

        result = self.update("--yes")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("git log --oneline v0.2.0..main", result.stderr)
        self.assertEqual(self.head(), before)

    def test_stops_on_another_branch(self):
        self.git("-C", str(self.root), "switch", "-q", "-c", "feature/mine")
        before = self.head()
        self.release_with_a_change()

        result = self.update("--yes")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("git switch main", result.stderr)
        self.assertEqual(self.head(), before)

    def release_with_a_change(self):
        self.write_upstream("rules/kotlin.md", "# Kotlin\n")
        self.release("v0.2.0", "Add the Kotlin rule")


class UpdateCommandTests(UpdateFixture):
    def test_the_old_command_in_scripts_still_works(self):
        self.release_empty("v0.2.0")

        result = self.run_script("update.sh", "--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.head(), self.commit_of("v0.2.0"))

    def test_help_lists_every_option_and_changes_nothing(self):
        before = self.head()
        self.release_empty("v0.2.0")

        for option in ("--help", "-h"):
            with self.subTest(option=option):
                result = self.update(option)

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("usage: ./update.sh", result.stdout)
                for name in ("--check", "--yes", "--status", "--main", "--no-fetch", "--help"):
                    self.assertIn(name, result.stdout)
                self.assertEqual(self.head(), before)

    def test_an_unknown_option_points_to_the_help(self):
        result = self.update("--force")

        self.assertIn("--help", result.stderr)

    def test_help_wins_over_other_options_in_any_order(self):
        for args in (["--force", "--help"], ["--check", "--yes", "-h"]):
            with self.subTest(args=args):
                result = self.update(*args)

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("usage: ./update.sh", result.stdout)

    def test_stops_on_a_detached_head(self):
        self.git("-C", str(self.root), "switch", "-q", "--detach")
        before = self.head()
        self.release_empty("v0.2.0")

        result = self.update("--yes")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("detached HEAD", result.stderr)
        self.assertEqual(self.head(), before)


class UpdateNoFetchTests(UpdateFixture):
    def test_check_does_not_see_a_release_that_was_not_fetched(self):
        self.release_empty("v0.2.0")

        result = self.update("--check", "--no-fetch")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("up to date with v0.1.0", result.stdout)

    def test_applies_the_release_that_git_already_has(self):
        self.release_empty("v0.2.0")
        self.git("-C", str(self.root), "fetch", "-q", "--tags", "origin")
        self.git("-C", str(self.root), "remote", "set-url", "origin", str(self.tmp / "missing"))

        result = self.update("--yes", "--no-fetch")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.head(), self.commit_of("v0.2.0"))

    def test_status_does_not_fetch_even_when_the_last_fetch_is_old(self):
        self.git("-C", str(self.root), "fetch", "-q", "origin")
        seven_hours_ago = time.time() - 7 * 3600
        os.utime(self.root / ".git/FETCH_HEAD", (seven_hours_ago, seven_hours_ago))
        self.release_empty("v0.2.0")

        result = self.update("--status", "--no-fetch")

        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_says_to_fetch_when_git_has_no_origin_main(self):
        self.git("-C", str(self.root), "update-ref", "-d", "refs/remotes/origin/main")

        for args in (["--check", "--no-fetch"], ["--check", "--main", "--no-fetch"]):
            with self.subTest(args=args):
                result = self.update(*args)

                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn("without --no-fetch", result.stderr)

    def test_does_not_blame_no_fetch_when_the_fetch_ran(self):
        self.git("-C", str(self.upstream), "branch", "nightly")
        self.git("-C", str(self.root), "config", "remote.origin.fetch", "+refs/heads/nightly:refs/remotes/origin/nightly")
        self.git("-C", str(self.root), "update-ref", "-d", "refs/remotes/origin/main")

        result = self.update("--check")

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertNotIn("--no-fetch", result.stderr)
        self.assertIn("even after a fetch", result.stderr)

    def test_says_to_fetch_a_channel_that_git_does_not_have_yet(self):
        self.git("-C", str(self.upstream), "branch", "nightly")
        self.git("-C", str(self.root), "switch", "-q", "-c", "nightly")

        result = self.update("--check", "--no-fetch")

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("without --no-fetch", result.stderr)


class UpdateBranchChannelTests(UpdateFixture):
    def test_check_shows_new_commits_of_the_branch_on_origin(self):
        self.follow_branch("nightly")
        self.commit_upstream_on("nightly", "Nightly work")

        result = self.update("--check")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("origin/nightly", result.stdout)
        self.assertIn("Nightly work", result.stdout)

    def test_moves_the_branch_to_its_tip_on_origin(self):
        self.follow_branch("nightly")
        self.commit_upstream_on("nightly", "Nightly work")
        self.release_empty("v0.2.0")

        result = self.update("--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.head(), self.commit_of("nightly"))

    def test_says_it_is_up_to_date_with_the_branch(self):
        self.follow_branch("nightly")

        result = self.update("--check")

        self.assertIn("up to date with origin/nightly", result.stdout)

    def test_status_reports_new_commits_of_the_branch(self):
        self.follow_branch("nightly")
        (self.root / ".git/FETCH_HEAD").unlink()
        self.commit_upstream_on("nightly", "Nightly work")

        result = self.update("--status")

        self.assertIn("origin/nightly", result.stdout)
        self.assertTrue(result.stdout.endswith("run ./update.sh\n"), result.stdout)

    def test_stops_when_the_branch_has_its_own_commits(self):
        self.follow_branch("nightly")
        self.commit_locally("MINE.md")
        before = self.head()
        self.commit_upstream_on("nightly", "Nightly work")

        result = self.update("--yes")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("git log --oneline origin/nightly..nightly", result.stderr)
        self.assertEqual(self.head(), before)

    def test_rejects_main_channel_on_another_branch(self):
        self.follow_branch("nightly")
        before = self.head()
        self.commit_upstream_on("nightly", "Nightly work")

        result = self.update("--yes", "--main")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--main works only on main", result.stderr)
        self.assertEqual(self.head(), before)

    def test_status_with_main_is_silent_on_another_branch(self):
        self.follow_branch("nightly")
        (self.root / ".git/FETCH_HEAD").unlink()
        self.commit_upstream_on("nightly", "Nightly work")

        result = self.update("--status", "--main")

        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_a_branch_with_a_slash_is_not_a_channel(self):
        self.follow_branch("feature/mine")
        before = self.head()
        self.commit_upstream_on("feature/mine", "Task work")

        result = self.update("--yes")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("with a / in their name", result.stderr)
        self.assertIn("git switch main", result.stderr)
        self.assertEqual(self.head(), before)

    def test_says_when_origin_does_not_have_the_branch(self):
        self.git("-C", str(self.root), "switch", "-q", "-c", "mine")

        result = self.update("--check")

        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("origin does not have", result.stderr)
        self.assertIn("git switch main", result.stderr)

    def test_status_is_silent_on_a_branch_with_a_slash(self):
        self.follow_branch("feature/mine")
        (self.root / ".git/FETCH_HEAD").unlink()
        self.commit_upstream_on("feature/mine", "Task work")

        result = self.update("--status")

        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))


class UpdateInsideAnotherRepoTests(UpdateFixture):
    def setUp(self):
        super().setUp()
        self.outer = self.tmp / "outer"
        self.git("clone", "-q", str(self.upstream), str(self.outer))
        self.nested = self.outer / "atelier"
        shutil.copytree(self.root, self.nested, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        self.write_upstream("rules/kotlin.md", "# Kotlin\n")
        self.release("v0.2.0", "Add the Kotlin rule")

    def test_does_not_move_the_repo_that_contains_atelier(self):
        before = self.head(self.outer)

        result = self.run_file(self.nested / "update.sh", "--yes")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("is not a git clone of its own", result.stderr)
        self.assertEqual(self.head(self.outer), before)

    def test_status_does_not_report_the_tags_of_the_repo_that_contains_atelier(self):
        result = self.run_file(self.nested / "update.sh", "--status")

        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))


class UpdateOwnRepoTests(UpdateFixture):
    def test_ignores_an_exported_git_dir_of_another_repo(self):
        other = self.tmp / "other"
        self.git("clone", "-q", str(self.upstream), str(other))
        before = self.head(other)
        self.write_upstream("rules/kotlin.md", "# Kotlin\n")
        self.release("v0.2.0", "Add the Kotlin rule")
        self.env["GIT_DIR"] = str(other / ".git")
        self.env["GIT_WORK_TREE"] = str(other)

        result = self.update("--yes")

        del self.env["GIT_DIR"], self.env["GIT_WORK_TREE"]
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.head(), self.commit_of("v0.2.0"))
        self.assertEqual(self.head(other), before)

    def test_works_when_started_through_a_symlink_to_atelier(self):
        link = self.tmp / "link"
        link.symlink_to(self.root)

        result = self.run_file(link / "update.sh", "--check")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("up to date with v0.1.0", result.stdout)


    def test_works_when_started_through_a_path_in_another_letter_case(self):
        other_case = self.root.parent / self.root.name.upper()
        if not other_case.exists():
            self.skipTest("the file system is case-sensitive")
        self.release_empty("v0.2.0")

        check = self.run_file(other_case / "update.sh", "--check")
        status = self.run_file(other_case / "update.sh", "--status")

        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertIn("new commit(s) up to v0.2.0", check.stdout)
        self.assertIn("Atelier v0.2.0 is available", status.stdout)


class UpdateLocalBranchNamedLikeTheRemoteTests(UpdateFixture):
    def test_main_channel_follows_origin_and_not_a_local_branch_named_origin_main(self):
        self.git("-C", str(self.root), "branch", "origin/main")
        self.write_upstream("NOTES.md", "not released\n")
        self.commit_upstream("Work after the release")

        result = self.update("--yes", "--main")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.head(), self.commit_of("main"))
        self.assertIn("Atelier updated to origin/main\n", result.stdout)

    def test_finds_the_release_on_origin_and_not_on_a_local_branch_named_origin_main(self):
        self.git("-C", str(self.root), "branch", "origin/main")
        self.release_empty("v0.2.0")

        result = self.update("--check")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("new commit(s) up to v0.2.0", result.stdout)

    def test_a_channel_follows_origin_and_not_a_local_branch_named_like_it(self):
        self.follow_branch("nightly")
        self.git("-C", str(self.root), "branch", "origin/nightly")
        self.commit_upstream_on("nightly", "Nightly work")

        result = self.update("--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.head(), self.commit_of("nightly"))


class UpdateSetupFailureTests(UpdateFixture):
    def test_says_that_atelier_was_updated_when_setup_fails(self):
        self.write_upstream("setup.sh", "#!/usr/bin/env bash\nexit 3\n")
        self.release("v0.2.0", "Break setup")

        result = self.update("--yes")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Atelier was updated, but setup failed: run ./setup.sh", result.stderr)
        self.assertEqual(self.head(), self.commit_of("v0.2.0"))


if __name__ == "__main__":
    unittest.main()
