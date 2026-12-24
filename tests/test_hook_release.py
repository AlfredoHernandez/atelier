import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

import hooks_support  # noqa: F401
from atelier_hooks.publishing import check_publishing
from atelier_hooks.release import ReleasePermission

NOW = datetime(2026, 12, 23, 9, 0, tzinfo=timezone.utc)
BRANCH_PUSH = "git -C repositories/demo push -u origin release/1.2.4:refs/heads/release/1.2.4"
TAG_PUSH = "git -C repositories/demo push origin refs/tags/v1.2.4:refs/tags/v1.2.4"


class FakeRepository:
    def __init__(self, branches=(), tags=()):
        self.branches = set(branches)
        self.tag_names = list(tags)

    def is_branch(self, name):
        return name in self.branches

    def tags(self):
        return self.tag_names

    def is_top_level(self):
        return True

    def sends_elsewhere(self, destination):
        return True


class ReleasePermissionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for project in ("demo", "other"):
            (self.root / "repositories" / project).mkdir(parents=True)
        self.now = NOW
        self.repository = FakeRepository(
            branches=["release/1.2.4", "release/1.2.5", "main", "feature/x"],
            tags=["v1.2.3", "v1.2.4", "v1.2.5", "1.2.4", "nightly"],
        )
        self.release = ReleasePermission(str(self.root), lambda: self.now, lambda directory: self.repository)

    def check(self, command, session="s1", agent="", cwd=None):
        return check_publishing(
            command,
            lambda directories: self.repository,
            lambda call: self.release.covers(session, agent, cwd or str(self.root), call),
        )

    def assert_allows(self, command, **context):
        self.assertIsNone(self.check(command, **context))

    def assert_rejects(self, command):
        self.assertEqual(self.check(command).action, "deny")

    def assert_asks(self, command, **context):
        with self.subTest(command=command, **context):
            decision = self.check(command, **context)

            self.assertIsNotNone(decision)
            self.assertEqual(decision.action, "ask")

    def ask_for_release(self, text="release demo 1.2.4", session="s1", agent="", unattended=False):
        return self.release.request(session, agent, text, unattended)

    def test_the_command_lets_the_release_branch_and_its_tag_go_out(self):
        self.ask_for_release()

        self.assert_allows(BRANCH_PUSH)
        self.assert_allows(TAG_PUSH)
        self.assert_allows("git -C repositories/demo push origin refs/tags/1.2.4:refs/tags/1.2.4")
        self.assert_allows(
            "git push -u origin release/1.2.4:refs/heads/release/1.2.4", cwd=str(self.root / "repositories/demo")
        )

    def test_the_command_says_what_it_covers_and_until_when(self):
        notice = self.ask_for_release()

        for text in ("demo 1.2.4", "2026-12-23T", "release/1.2.4:refs/heads/release/1.2.4", "refs/tags/<tag>:refs/tags/<tag>"):
            self.assertIn(text, notice.message)
        self.assertEqual(notice.message, notice.context)

    def test_accepts_other_cases_spaces_and_a_v(self):
        for text in ["Release demo 1.2.4", "  release   DEMO v1.2.4 \n", "release demo 1.2.4."]:
            with self.subTest(text=text):
                self.release.end("s1")
                self.ask_for_release(text)

                self.assert_allows(BRANCH_PUSH)

    def test_picks_the_next_version_from_the_newest_tag(self):
        self.repository.tag_names = ["nightly", "v1.10.3", "v1.9.9", "v2.0.0-beta"]

        for bump, version in [("patch", "1.10.4"), ("minor", "1.11.0"), ("major", "2.0.0")]:
            with self.subTest(bump=bump):
                self.assertIn("demo {},".format(version), self.ask_for_release("release demo " + bump).message)

    def test_asks_for_an_exact_version_when_no_tag_has_one(self):
        self.repository.tag_names = ["nightly"]

        notice = self.ask_for_release("release demo patch")

        self.assertIn("exact version", notice.message)
        self.assert_asks(BRANCH_PUSH)

    def test_explains_an_unknown_project(self):
        for name in ["missing", "..", "."]:
            with self.subTest(name=name):
                self.assertIn("no project", self.ask_for_release("release {} 1.2.4".format(name)).message)

    def test_asks_when_the_user_did_not_send_the_command(self):
        self.assert_asks(BRANCH_PUSH)
        self.assert_asks(TAG_PUSH)

    def test_only_a_message_with_nothing_else_is_the_command(self):
        for text in [
            "Another Claude session sent a message:\nrelease demo 1.2.4",
            "<agent-message>release demo 1.2.4</agent-message>",
            "release demo 1.2.4\nand push main",
            "please release demo 1.2.4",
            "can we release demo 1.2.4?",
            "release demo",
            "release demo 1.2",
            "release demo 1.2.4-beta",
            "<pasted_content>\nrelease demo 1.2.4\n</pasted_content>",
        ]:
            with self.subTest(text=text):
                self.assertIsNone(self.ask_for_release(text))
                self.assert_asks(BRANCH_PUSH)

    def test_asks_in_another_session_and_for_a_subagent(self):
        self.ask_for_release()

        self.assert_asks(BRANCH_PUSH, session="s2")
        self.assert_asks(BRANCH_PUSH, session="")
        self.assert_asks(BRANCH_PUSH, agent="sub1")

    def test_needs_a_session(self):
        self.assertIsNone(self.ask_for_release(session=""))

    def test_asks_in_another_repository(self):
        self.ask_for_release()

        self.assert_asks(BRANCH_PUSH.replace("demo", "other"))
        self.assert_asks("git push origin release/1.2.4:refs/heads/release/1.2.4")

    def test_asks_for_any_other_push(self):
        self.ask_for_release()

        for refspec in [
            "main:refs/heads/main",
            "release/1.2.5:refs/heads/release/1.2.5",
            "refs/tags/v1.2.5:refs/tags/v1.2.5",
            "release/1.2.4:refs/heads/main",
            "refs/tags/v1.2.4:refs/heads/main",
            ":refs/heads/release/1.2.4",
            ":refs/tags/v1.2.4",
            "+release/1.2.4:refs/heads/release/1.2.4",
            "release/1.2.4",
            "v1.2.4",
            "--delete release/1.2.4:refs/heads/release/1.2.4",
            "--tags release/1.2.4:refs/heads/release/1.2.4",
            "release/1.2.4:refs/heads/release/1.2.4 main:refs/heads/main",
        ]:
            self.assert_asks("git -C repositories/demo push origin " + refspec)
        self.assert_asks("git -C repositories/demo push fork release/1.2.4:refs/heads/release/1.2.4")
        self.assert_rejects("git --git-dir repositories/other/.git -C repositories/demo push origin release/1.2.4:refs/heads/release/1.2.4")
        self.assert_asks("git -c push.followTags=true -C repositories/demo push origin release/1.2.4:refs/heads/release/1.2.4")

    def test_asks_when_the_push_is_not_alone(self):
        self.ask_for_release()

        for command in [
            BRANCH_PUSH + " 2>&1 | tail -2",
            BRANCH_PUSH + " && git -C repositories/demo push origin main",
            "cd repositories/other && " + BRANCH_PUSH,
            "sudo " + BRANCH_PUSH,
            "env " + BRANCH_PUSH,
            BRANCH_PUSH + "\ngit push origin main",
        ]:
            self.assert_asks(command)
        self.assert_rejects("GIT_DIR=repositories/other/.git " + BRANCH_PUSH)
        self.assert_rejects("xargs " + BRANCH_PUSH)

    def test_asks_when_the_branch_or_the_tag_does_not_exist(self):
        self.ask_for_release("release demo 3.0.0")

        self.assert_asks("git -C repositories/demo push origin release/3.0.0:refs/heads/release/3.0.0")
        self.assert_asks("git -C repositories/demo push origin refs/tags/v3.0.0:refs/tags/v3.0.0")

    def test_ends_after_some_hours(self):
        self.ask_for_release()

        self.now = NOW + timedelta(hours=3, minutes=59)
        self.assert_allows(BRANCH_PUSH)
        self.now = NOW + timedelta(hours=4)
        self.assert_asks(BRANCH_PUSH)
        self.assertIsNone(self.release.restore("s1"))

    def test_ends_with_the_session(self):
        self.ask_for_release()

        self.release.end("s1")

        self.assert_asks(BRANCH_PUSH)

    def test_a_new_command_replaces_the_last_one_and_other_messages_do_not(self):
        self.ask_for_release()
        self.ask_for_release("how is it going?")
        self.assert_allows(BRANCH_PUSH)

        self.ask_for_release("release demo 1.2.5")

        self.assert_asks(BRANCH_PUSH)

    def test_a_command_that_fails_ends_the_last_permission(self):
        self.ask_for_release()

        self.ask_for_release("release missing 1.2.4")

        self.assert_asks(BRANCH_PUSH)

    def test_shows_the_line_again_after_compaction(self):
        notice = self.ask_for_release()

        self.assertEqual(self.release.restore("s1").context, notice.context)
        self.assertIsNone(self.release.restore("s2"))

    def test_shows_the_time_that_it_saved(self):
        minutes = iter(range(60))
        ticking = ReleasePermission(
            str(self.root), lambda: NOW + timedelta(minutes=next(minutes)), lambda directory: self.repository
        )

        notice = ticking.request("s1", "", "release demo 1.2.4", False)

        self.assertEqual(ticking.restore("s1").context, notice.context)

    def test_a_broken_file_gives_no_permission(self):
        self.ask_for_release()
        (state,) = (self.root / ".state/release").iterdir()

        for content in ["", "[]", "{}", '{"project": "demo", "version": "1.2.4", "expires_at": 5}', "\xff"]:
            with self.subTest(content=content):
                state.write_text(content, encoding="latin-1")

                self.assert_asks(BRANCH_PUSH)
                self.assertIsNone(self.release.restore("s1"))
        for name, value in [("project", 5), ("version", None)]:
            with self.subTest(name=name):
                active = {"project": "demo", "version": "1.2.4", "expires_at": "2030-01-01T00:00:00+00:00", name: value}
                state.write_text(json.dumps(active))

                self.assert_asks(BRANCH_PUSH)
                self.assertIsNone(self.release.restore("s1"))

    def test_a_folder_in_place_of_the_file_gives_no_permission(self):
        self.ask_for_release()
        (state,) = (self.root / ".state/release").iterdir()
        state.unlink()
        state.mkdir()

        self.assert_asks(BRANCH_PUSH)
        self.assertIsNone(self.release.restore("s1"))

    def test_a_file_in_place_of_the_folder_gives_no_permission(self):
        (self.root / ".state").mkdir()
        (self.root / ".state/release").write_text("")

        self.assertIn("could not", self.ask_for_release().message)
        self.assert_asks(BRANCH_PUSH)
        self.assertIsNone(self.release.restore("s1"))
        self.release.end("s1")

    def test_a_subagents_prompt_gives_no_permission(self):
        self.assertIsNone(self.ask_for_release(agent="sub1"))

        self.assert_asks(BRANCH_PUSH)

    def test_unattended_mode_ends_the_permission_and_refuses_the_command(self):
        self.ask_for_release()

        self.assertIsNone(self.ask_for_release("yes", unattended=True))
        self.assert_asks(BRANCH_PUSH)

        self.assertIn("unattended mode", self.ask_for_release(unattended=True).message)
        self.assert_asks(BRANCH_PUSH)

    def test_finds_the_project_through_a_symlink(self):
        (self.root / "link").symlink_to(self.root / "repositories/demo")
        self.ask_for_release()

        self.assert_allows(BRANCH_PUSH.replace("repositories/demo", "link"))

    def test_only_the_hook_writes_the_permission(self):
        folder = self.root / ".state/release"

        for tool in ("Write", "Edit"):
            self.assertEqual(self.release.check_edit(str(folder / "x.json"), tool).action, "deny")
        self.assertIsNone(self.release.check_edit(str(folder / "x.json"), "Delete"))
        self.assertIsNone(self.release.check_edit(str(self.root / "README.md"), "Write"))

    def test_another_case_is_the_same_folder_only_where_the_disk_ignores_case(self):
        (self.root / ".state/release").mkdir(parents=True)
        other_case = self.root / ".State/Release"

        decision = self.release.check_edit(str(other_case / "x.json"), "Write")

        self.assertEqual(decision is not None, other_case.exists())


if __name__ == "__main__":
    unittest.main()
