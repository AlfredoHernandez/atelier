import contextlib
import io
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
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

    def at(self, moment, event):
        with mock.patch.object(policies, "_local_now", lambda: moment):
            return self.evaluate(event)

    def read_agents(self, session, moment=NOW):
        return self.at(moment, Event("read", session=session, path=str(self.demo / "AGENTS.md"), hook="PostToolUse"))

    def edit(self, session, moment=NOW, path="App.swift"):
        return self.at(moment, Event("edit", session=session, path=str(self.demo / path), tool="Edit", hook="PreToolUse"))

    def commit(self, session, command="git commit -m Work"):
        return self.at(NOW, Event("shell", session=session, cwd=str(self.demo), command=command))

    def test_an_edit_tells_the_session_that_another_one_worked_in_the_project(self):
        self.read_agents("s1")
        self.read_agents("s2")
        self.edit("s1")

        notice, errors = self.edit("s2", NOW + timedelta(minutes=20))

        self.assertIn("another session worked on this checkout, repositories/demo, 20 minutes ago", notice.context)
        self.assertEqual(errors, "")

    def test_reading_the_agents_file_tells_it_after_the_reminder_of_the_memory(self):
        memory = self.root / "memories/knowledge/demo/MEMORY.md"
        memory.parent.mkdir(parents=True)
        memory.write_text("# Memory\n")
        self.read_agents("s1")
        self.edit("s1")

        notice, _ = self.read_agents("s2")

        reminder, _, about_sessions = notice.context.partition("\n")
        self.assertIn("this project has a memory", reminder)
        self.assertIn("another session worked on this checkout", about_sessions)
        self.assertEqual(notice.message, "")

    def test_a_commit_in_the_project_counts_as_work_of_the_session(self):
        self.commit("s1")

        notice, _ = self.read_agents("s2")

        self.assertIn("another session worked on this checkout", notice.context)

    def test_an_edit_or_a_commit_that_is_rejected_is_not_work(self):
        self.edit("s1")
        self.commit("s1", "git commit -m Work && git push --force")

        notice, _ = self.read_agents("s2")

        self.assertIsNone(notice)

    def test_a_mark_older_than_two_hours_says_nothing(self):
        self.read_agents("s1")
        self.edit("s1")

        notice, _ = self.read_agents("s2", NOW + timedelta(hours=2))

        self.assertIsNone(notice)

    def test_the_notice_never_replaces_the_rejection_of_an_edit(self):
        self.read_agents("s1")
        self.edit("s1")

        decision, _ = self.edit("s2")

        self.assertEqual(decision.action, "deny")

    def test_a_failure_in_the_notice_about_sessions_drops_no_other_answer(self):
        memory = self.root / "memories/knowledge/demo/MEMORY.md"
        memory.parent.mkdir(parents=True)
        memory.write_text("# Memory\n")
        for method in ("record_edit", "record_commit", "notice_on_read", "reset", "forget_stale"):
            with mock.patch.object(policies.OtherSessions, method, broken):
                reminder, read_errors = self.read_agents("s1")
                allowed, edit_errors = self.edit("s1")
                denied, _ = self.edit("s2")
                forced, push_errors = self.commit("s1", "git push --force")
                safe, safe_errors = self.commit("s1", "git status")
                _, reset_errors = self.at(NOW, Event("reset", session="s1", source="clear"))
                relocked, _ = self.edit("s1")
                _, end_errors = self.at(NOW, Event("end", session="s1"))

            with self.subTest(method=method):
                self.assertIn("this project has a memory", reminder.context)
                self.assertIsNone(allowed)
                self.assertIsNone(safe)
                self.assertEqual((denied.action, forced.action, relocked.action), ("deny", "deny", "deny"))
                errors = read_errors + edit_errors + push_errors + safe_errors + reset_errors + end_errors
                self.assertIn("broken check", errors)

    def test_compaction_makes_the_hook_tell_the_session_again(self):
        self.read_agents("s1")
        self.edit("s1")
        self.read_agents("s2")
        self.at(NOW, Event("reset", session="s2", source="compact"))

        notice, _ = self.read_agents("s2")

        self.assertIn("another session worked on this checkout", notice.context)

    def test_the_end_of_a_session_deletes_the_stale_marks_of_every_project(self):
        self.read_agents("s1")
        self.edit("s1")
        state = self.root / ".state/checkout-sessions/demo.json"
        self.assertTrue(state.exists())

        self.at(NOW + timedelta(hours=3), Event("end", session="s9"))

        self.assertFalse(state.exists())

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
