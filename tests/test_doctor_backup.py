import unittest

from test_doctor import DoctorFixture


class DoctorBackupTests(DoctorFixture):
    def setUp(self):
        super().setUp()
        (self.root / ".state/backup.json").unlink()

    def add_note(self):
        self.write("memories/knowledge/demo/MEMORY.md", "# Memory\n")

    def test_says_nothing_in_a_fresh_workspace_with_no_backup(self):
        self.assertEqual(self.assert_healthy().stderr, "")

    def test_warns_when_the_notes_were_never_backed_up(self):
        self.add_note()

        self.assertEqual(
            self.assert_healthy().stderr,
            "warning: your notes and local config have no backup. "
            "Run: atelier backup <folder>, with a folder outside Atelier\n",
        )

    def test_warns_when_a_folder_of_notes_cannot_be_read(self):
        self.add_note()
        self.note_backup(age_in_days=0)
        locked = self.root / "memories/knowledge/demo/plans"
        locked.mkdir(mode=0)
        self.addCleanup(locked.chmod, 0o700)

        self.assertIn(
            f"warning: your notes cannot be backed up: cannot read {locked}: Permission denied\n",
            self.assert_healthy().stderr,
        )

    def test_warns_when_the_last_backup_is_older_than_14_days(self):
        self.add_note()
        self.note_backup(age_in_days=15)

        self.assertEqual(
            self.assert_healthy().stderr,
            "warning: the last backup of your notes and local config is 15 days old. "
            "Run: atelier backup /backups/atelier\n",
        )

    def test_says_nothing_after_a_recent_backup(self):
        self.add_note()
        self.note_backup(age_in_days=14)

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_a_backup_script_that_fails_is_not_a_problem_of_the_workspace(self):
        self.add_note()
        (self.root / "scripts/backup.py").write_text("#!/usr/bin/env python3\nraise SystemExit('broken')\n")

        self.assertEqual(self.assert_healthy().stderr, "")


if __name__ == "__main__":
    unittest.main()
