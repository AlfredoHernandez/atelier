import contextlib
import io
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import hooks_support  # noqa: F401
from atelier_hooks import policies
from atelier_hooks.digest import digest
from atelier_hooks.events import Event

DAY = 24 * 60 * 60
NOW = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)


def broken(*arguments, **options):
    raise RuntimeError("broken check")


class PoliciesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.demo = self.root / "repositories/demo"
        self.demo.mkdir(parents=True)
        (self.demo / "AGENTS.md").write_text("# demo")

    def evaluate(self, event):
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            return policies.evaluate(event, str(self.root)), errors.getvalue()

    def test_a_check_that_fails_does_not_drop_the_answer_of_another(self):
        event = Event("shell", session="s1", cwd=str(self.root), command="git push --force")

        with mock.patch.object(policies, "check_local_work", broken):
            decision, errors = self.evaluate(event)

        self.assertEqual(decision.action, "deny")
        self.assertIn("broken check", errors)

    def test_a_state_check_that_fails_does_not_unlock_the_code_of_a_project(self):
        event = Event("edit", session="s1", path=str(self.demo / "App.swift"), tool="Edit")

        with mock.patch.object(policies.OwnFiles, "check_edit", broken):
            decision, errors = self.evaluate(event)

        self.assertEqual(decision.action, "deny")
        self.assertIn("broken check", errors)

    def reads_of(self, session, folder_age, marker_age):
        folder = self.root / ".state/agents-read" / digest(session)
        marker = folder / digest("") / "demo"
        marker.parent.mkdir(parents=True)
        marker.write_text("")
        for path, age_in_days in ((marker, marker_age), (marker.parent, folder_age), (folder, folder_age)):
            moment = NOW.timestamp() - age_in_days * DAY
            os.utime(path, (moment, moment))
        return folder

    def end_session(self, session):
        with mock.patch.object(policies, "_local_now", lambda: NOW):
            return self.evaluate(Event("end", session=session))

    def test_the_end_of_a_session_deletes_the_reads_of_sessions_from_long_ago(self):
        old = self.reads_of("old", folder_age=15, marker_age=15)
        recent = self.reads_of("recent", folder_age=13, marker_age=13)
        read_again = self.reads_of("read again", folder_age=15, marker_age=1)
        own = self.reads_of("s1", folder_age=15, marker_age=15)
        stray_file = self.root / ".state/agents-read/notes.txt"
        stray_file.write_text("not a session")
        os.utime(stray_file, (0, 0))

        self.end_session("s1")

        self.assertFalse(old.exists())
        self.assertTrue(recent.exists())
        self.assertTrue(read_again.exists())
        self.assertTrue(own.exists())
        self.assertTrue(stray_file.exists())

    def test_a_step_that_fails_at_the_end_of_a_session_does_not_stop_the_others(self):
        for failing in ((policies.ReleasePermission, "end"), (policies.UnattendedMode, "end")):
            with self.subTest(failing=failing):
                old = self.reads_of("old " + failing[0].__name__, folder_age=15, marker_age=15)

                with mock.patch.object(*failing, broken):
                    decision, errors = self.end_session("s1")

                self.assertIsNone(decision)
                self.assertIn("broken check", errors)
                self.assertFalse(old.exists())

    def test_reads_that_cannot_be_deleted_do_not_stop_the_end_of_the_unattended_mode(self):
        active = self.root / ".state/unattended" / "{}.json".format(digest("s1"))
        active.parent.mkdir(parents=True)
        active.write_text("{}")

        with mock.patch.object(policies.AgentsGate, "forget_sessions_unused_since", broken):
            self.end_session("s1")

        self.assertFalse(active.exists())

    def test_the_end_of_a_session_with_no_reads_says_nothing(self):
        decision, errors = self.end_session("s1")

        self.assertIsNone(decision)
        self.assertEqual(errors, "")


if __name__ == "__main__":
    unittest.main()
