import json
import os
import stat
import unittest
from pathlib import Path

from support import WorkspaceTestCase

NOW = 1798452000
DAY = 24 * 60 * 60
STAMP = "2026-12-28T100000Z"
PROJECT = {"name": "demo", "remote": "git@example.invalid:me/demo.git", "path": "repositories/demo", "default_branch": "main"}


class BackupFixture(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts")
        self.write_registry([])
        self.env["ATELIER_NOW"] = str(NOW)
        self.destination = self.tmp / "backups"

    def write(self, relative, content="text\n"):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def backup(self, *arguments):
        return self.run_script("backup.py", *(arguments or [str(self.destination)]))

    def backup_done(self, *arguments):
        result = self.backup(*arguments)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def copied(self, folder=None):
        copy = (folder or self.destination) / STAMP
        return sorted(str(path.relative_to(copy)) for path in copy.rglob("*") if path.is_file())

    def assert_refused(self, result, reason):
        self.assertEqual(result.returncode, 2, result.stdout)
        self.assertIn(reason, result.stderr)


class BackupTests(BackupFixture):
    def test_copies_the_notes_and_the_local_config_with_their_paths(self):
        self.write("memories/knowledge/demo/MEMORY.md", "# Memory\n")
        self.write("memories/knowledge/demo/verify/report.txt")
        self.write("memories/knowledge/demo/links.json", "{}")
        self.write("memories/knowledge/other/plan.yml")
        self.write("memories/knowledge/other/plan.yaml")
        self.write("config/rules.local.md", "My rules\n")

        self.backup_done()

        self.assertEqual(
            self.copied(),
            [
                "config/repositories.local.json",
                "config/rules.local.md",
                "memories/knowledge/demo/MEMORY.md",
                "memories/knowledge/demo/links.json",
                "memories/knowledge/demo/verify/report.txt",
                "memories/knowledge/other/plan.yaml",
                "memories/knowledge/other/plan.yml",
            ],
        )
        self.assertEqual((self.destination / STAMP / "config/rules.local.md").read_text(), "My rules\n")

    def test_skips_media_big_files_and_other_kinds_and_says_how_many(self):
        self.write("memories/knowledge/demo/MEMORY.md")
        self.write("memories/knowledge/demo/demo-login/notes.md")
        self.write("memories/knowledge/demo/verify-pay/report.md")
        self.write("memories/knowledge/demo/screen.png")
        self.write("memories/knowledge/demo/big.md", "a" * (1024 * 1024 + 1))

        result = self.backup_done()

        self.assertEqual(self.copied(), ["config/repositories.local.json", "memories/knowledge/demo/MEMORY.md"])
        self.assertEqual(
            result.stdout,
            f"Backup done: 2 files in {self.destination / STAMP}. "
            "Skipped 4: 2 in media folders, 1 not a text file, 1 over 1 MB.\n",
        )

    def test_copies_the_notes_of_a_project_named_like_a_media_folder(self):
        self.write("memories/knowledge/demo-app/MEMORY.md")
        self.write("memories/knowledge/verify-kit/plans/verify-later/plan.md")
        self.write("memories/knowledge/verify-kit/verify-pay/report.md")

        result = self.backup_done()

        self.assertEqual(
            self.copied(),
            [
                "config/repositories.local.json",
                "memories/knowledge/demo-app/MEMORY.md",
                "memories/knowledge/verify-kit/plans/verify-later/plan.md",
            ],
        )
        self.assertIn("Skipped 1: 1 in a media folder.", result.stdout)

    def test_copies_only_the_kinds_of_local_config_that_atelier_writes(self):
        for name in ("roles.local.json", "rules.local.md", "swift.local.swiftformat"):
            self.write("config/" + name)
        for name in ("signing.local.p12", "roles.local.json.a1b2c3", ".secret.local.json", "notes.local.txt"):
            self.write("config/" + name)

        result = self.backup_done()

        self.assertEqual(
            self.copied(),
            [
                "config/repositories.local.json",
                "config/roles.local.json",
                "config/rules.local.md",
                "config/swift.local.swiftformat",
            ],
        )
        self.assertIn("Skipped 4: 4 not text files.", result.stdout)

    def test_stops_when_a_folder_of_notes_cannot_be_read(self):
        self.write("memories/knowledge/demo/MEMORY.md")
        locked = self.write("memories/knowledge/other/plans/plan.md").parent
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o700)

        result = self.backup()

        self.assert_refused(result, "memories/knowledge/other/plans: Permission denied. Nothing was copied")
        self.assertFalse(self.destination.exists())
        self.assertFalse((self.root / ".state/backup.json").exists())

    def test_a_media_folder_that_cannot_be_read_does_not_stop_the_backup(self):
        self.write("memories/knowledge/demo/MEMORY.md")
        self.write("memories/knowledge/demo/demo-pr11/step.md")
        locked = self.write("memories/knowledge/demo/demo-pr12/step.md").parent
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o700)

        result = self.backup_done()

        self.assertEqual(self.copied(), ["config/repositories.local.json", "memories/knowledge/demo/MEMORY.md"])
        self.assertIn("Skipped 1: 1 in a media folder.", result.stdout)

    def test_a_copy_that_stops_halfway_does_not_look_finished(self):
        self.write("memories/knowledge/demo/MEMORY.md")
        locked = self.write("memories/knowledge/other/plan.md")
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o600)

        result = self.backup()

        self.assert_refused(result, f"The part that it copied is in {self.destination / STAMP}.unfinished")
        self.assertEqual(os.listdir(self.destination), [STAMP + ".unfinished"])
        self.assertFalse((self.root / ".state/backup.json").exists())

    def test_refuses_a_folder_inside_atelier_written_in_another_letter_case(self):
        shouting = Path(str(self.root).upper())
        if not shouting.exists():
            self.skipTest("this disk tells upper case from lower case")
        self.write("memories/knowledge/demo/MEMORY.md")

        self.assert_refused(self.backup(str(shouting / "memories/knowledge/demo/backups")), "is inside Atelier")
        self.assertFalse((self.root / "memories/knowledge/demo/backups").exists())

    def test_a_file_of_exactly_the_size_limit_is_copied(self):
        self.write("memories/knowledge/demo/MEMORY.md", "a" * (1024 * 1024))

        self.backup_done()

        self.assertIn("memories/knowledge/demo/MEMORY.md", self.copied())

    def test_never_copies_the_state_secrets_or_the_projects(self):
        self.write("memories/knowledge/demo/MEMORY.md")
        self.write("memories/knowledge/demo/.env", "TOKEN=made-up\n")
        self.write("memories/knowledge/demo/.env.json", "{}")
        self.write("memories/knowledge/demo/.hidden/notes.md")
        self.write("memories/other.md")
        self.write(".state/release/permission.json", "{}")
        self.write("repositories/demo/AGENTS.md")
        self.write("config/.env", "TOKEN=made-up\n")
        self.write("config/roles.json", "{}")

        self.backup_done()

        self.assertEqual(self.copied(), ["config/repositories.local.json", "memories/knowledge/demo/MEMORY.md"])

    def test_does_not_follow_a_link(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        (outside / "secret.md").write_text("private\n")
        self.write("memories/knowledge/demo/MEMORY.md")
        (self.root / "memories/knowledge/demo/linked.md").symlink_to(outside / "secret.md")
        (self.root / "memories/knowledge/linked-folder").symlink_to(outside)
        (self.root / "config/linked.local.md").symlink_to(outside / "secret.md")

        result = self.backup_done()

        self.assertEqual(self.copied(), ["config/repositories.local.json", "memories/knowledge/demo/MEMORY.md"])
        self.assertIn("Skipped 3: 3 links.", result.stdout)

    def test_skips_the_notes_when_their_folder_is_a_link(self):
        outside = self.tmp / "outside"
        (outside / "demo").mkdir(parents=True)
        (outside / "demo/MEMORY.md").write_text("private\n")
        (self.root / "memories").mkdir()
        (self.root / "memories/knowledge").symlink_to(outside)

        result = self.backup_done()

        self.assertEqual(self.copied(), ["config/repositories.local.json"])
        self.assertIn("memories/knowledge is a link: its notes were not copied", result.stderr)

    def test_refuses_a_folder_inside_atelier(self):
        self.write("memories/knowledge/demo/MEMORY.md")

        for inside in ("backups", "memories/backups", "repositories/demo/backups", "."):
            with self.subTest(inside=inside):
                self.assert_refused(self.backup(str(self.root / inside)), "is inside Atelier")
                self.assertFalse((self.root / "backups").exists())

    def test_refuses_a_link_to_a_folder_inside_atelier(self):
        link = self.tmp / "link"
        link.symlink_to(self.root)

        self.assert_refused(self.backup(str(link / "backups")), "is inside Atelier")

    def test_refuses_a_folder_that_a_git_repository_would_commit(self):
        repository = self.tmp / "dotfiles"
        self.git("init", "-q", str(repository))

        self.assert_refused(self.backup(str(repository / "backups")), "git does not ignore it")
        self.assertFalse((repository / "backups").exists())

    def test_accepts_a_folder_that_its_git_repository_ignores(self):
        repository = self.tmp / "dotfiles"
        self.git("init", "-q", str(repository))
        (repository / ".gitignore").write_text("backups/\n")

        self.backup_done(str(repository / "backups"))

        self.assertEqual(self.copied(repository / "backups"), ["config/repositories.local.json"])

    def test_the_copy_is_private(self):
        self.write("memories/knowledge/demo/MEMORY.md").chmod(0o644)

        self.backup_done()

        copy = self.destination / STAMP
        for folder in (self.destination, copy, copy / "memories/knowledge/demo"):
            self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700, folder)
        self.assertEqual(stat.S_IMODE((copy / "memories/knowledge/demo/MEMORY.md").stat().st_mode), 0o600)

    def test_leaves_the_permissions_of_a_folder_that_was_there(self):
        self.destination.mkdir(mode=0o755)

        self.backup_done()

        self.assertEqual(stat.S_IMODE(self.destination.stat().st_mode), 0o755)

    def test_notes_when_and_where_the_last_backup_was_made(self):
        self.backup_done()

        state = json.loads((self.root / ".state/backup.json").read_text())
        self.assertEqual(state, {"time": NOW, "folder": str(self.destination)})

    def test_a_relative_folder_starts_where_the_user_is(self):
        self.backup_done("backups")

        self.assertEqual(self.copied(), ["config/repositories.local.json"])

    def test_keeps_the_earlier_copies(self):
        self.backup_done()
        self.env["ATELIER_NOW"] = str(NOW + 60)

        self.backup_done()

        self.assertEqual(sorted(os.listdir(self.destination)), [STAMP, "2026-12-28T100100Z"])

    def test_does_not_write_over_a_copy_of_the_same_second(self):
        self.backup_done()
        self.write("memories/knowledge/demo/MEMORY.md")

        self.assert_refused(self.backup(), "already exists")
        self.assertEqual(self.copied(), ["config/repositories.local.json"])

    def test_with_nothing_to_copy_it_creates_nothing(self):
        self.registry_path.unlink()

        result = self.backup_done()

        self.assertEqual(result.stdout, "Nothing to back up: no notes and no local config.\n")
        self.assertFalse(self.destination.exists())
        self.assertFalse((self.root / ".state/backup.json").exists())

    def test_fails_with_the_usage_without_one_folder(self):
        for arguments in ([], ["one", "two"], ["--unknown"]):
            with self.subTest(arguments=arguments):
                result = self.run_script("backup.py", *arguments)

                self.assertEqual(result.returncode, 2)
                self.assertIn("usage: atelier backup <folder>", result.stderr)


class BackupStatusTests(BackupFixture):
    def status(self):
        result = self.run_script("backup.py", "--status")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_says_nothing_in_a_workspace_with_no_projects_and_no_notes(self):
        self.assertEqual(self.status(), "")

    def test_says_that_the_notes_cannot_be_backed_up_when_a_folder_cannot_be_read(self):
        locked = self.write("memories/knowledge/demo/plans/plan.md").parent
        locked.chmod(0)
        self.addCleanup(locked.chmod, 0o700)

        self.assertEqual(
            self.status(),
            f"your notes cannot be backed up: cannot read {locked}: Permission denied\n",
        )

    def test_says_that_notes_were_never_backed_up(self):
        self.write("memories/knowledge/demo/MEMORY.md")

        self.assertEqual(
            self.status(),
            "your notes and local config have no backup. Run: atelier backup <folder>, with a folder outside Atelier\n",
        )

    def test_a_project_in_the_registry_is_worth_a_backup(self):
        self.write_registry([PROJECT])

        self.assertIn("have no backup", self.status())

    def test_other_local_config_is_worth_a_backup(self):
        self.write("config/rules.local.md")

        self.assertIn("have no backup", self.status())

    def test_a_registry_that_cannot_be_read_is_worth_a_backup(self):
        self.registry_path.write_text("{")

        self.assertIn("have no backup", self.status())

    def test_says_nothing_for_14_days_after_a_backup(self):
        self.write("memories/knowledge/demo/MEMORY.md")
        self.backup_done()
        self.env["ATELIER_NOW"] = str(NOW + 14 * DAY)

        self.assertEqual(self.status(), "")

    def test_says_how_old_the_last_backup_is_and_where_it_went(self):
        self.write("memories/knowledge/demo/MEMORY.md")
        self.backup_done()
        self.env["ATELIER_NOW"] = str(NOW + 15 * DAY)

        self.assertEqual(
            self.status(),
            f"the last backup of your notes and local config is 15 days old. Run: atelier backup {self.destination}\n",
        )

    def test_quotes_a_folder_that_the_shell_would_split(self):
        self.write("memories/knowledge/demo/MEMORY.md")
        self.backup_done(str(self.tmp / "my backups"))
        self.env["ATELIER_NOW"] = str(NOW + 15 * DAY)

        self.assertIn(f"Run: atelier backup '{self.tmp}/my backups'\n", self.status())

    def test_a_choice_that_the_setup_can_write_again_is_not_worth_a_backup(self):
        self.write("config/open.local.json", '{"favorite": "claude"}')
        self.write("config/installed-agents.local.json", "{}")

        self.assertEqual(self.status(), "")

    def test_a_state_with_a_time_that_cannot_be_is_no_backup(self):
        self.write("memories/knowledge/demo/MEMORY.md")
        for time in (str(NOW + 1), "NaN", "Infinity", "-Infinity", "true"):
            with self.subTest(time=time):
                self.write(".state/backup.json", '{"time": %s, "folder": "/x"}' % time)

                self.assertIn("have no backup", self.status())

    def test_a_state_that_cannot_be_read_counts_as_no_backup(self):
        self.write("memories/knowledge/demo/MEMORY.md")
        for broken in ("{", "[]", '{"time": "soon", "folder": "/x"}', '{"time": 5}'):
            with self.subTest(broken=broken):
                self.write(".state/backup.json", broken)

                self.assertIn("have no backup", self.status())


if __name__ == "__main__":
    unittest.main()
