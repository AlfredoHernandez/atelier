import os
import unittest

import hooks_support  # noqa: F401
from atelier_hooks.git_safety import check_git_safety
from atelier_hooks.local_work import check_local_work
from atelier_hooks.paths import temporary_check
from atelier_hooks.publishing import check_publishing
from atelier_hooks.repository import git_repository_in
from support import WorkspaceTestCase

REAL_REMOTE = "https://example.invalid/demo.git"


class QuestionTests(WorkspaceTestCase):
    is_temporary = None

    def setUp(self):
        super().setUp()
        self.real, self.test_repository = self.clone("real"), self.clone("test")
        self.git("-C", str(self.real), "remote", "set-url", "origin", REAL_REMOTE)

    def clone(self, name):
        folder = self.tmp / name
        self.git("clone", "-q", self.make_remote(name + "-source", files={"a": "a\n"}), str(folder))
        return folder

    def action(self, check, command, cwd=None):
        repository_in = git_repository_in(str(cwd or self.tmp), self.is_temporary or (lambda path: False))
        decision = check(command, repository_in=repository_in)
        return decision.action if decision else None

    def assert_action(self, action, check, *commands, cwd=None):
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(self.action(check, command, cwd), action)


class PushQuestionTests(QuestionTests):
    def test_a_push_to_a_local_folder_gets_no_question(self):
        self.assert_action(
            None,
            check_publishing,
            "git push",
            "git push -q origin main",
            "git push origin HEAD:main --tags",
            "git push origin --delete x",
            "git push -o ci.skip origin main",
            "git push {} main".format(self.tmp / "other.git"),
            "git push ../other.git main",
            "git push file://{} main".format(self.tmp / "other.git"),
            "git commit -qam x && git push -q",
            cwd=self.test_repository,
        )
        self.assert_action(None, check_publishing, "git -C {} push".format(self.test_repository))

    def test_a_push_to_a_real_remote_still_asks(self):
        self.assert_action(
            "ask",
            check_publishing,
            "git push",
            "git push origin main",
            "git push origin v1",
            "git push git@example.invalid:me/demo.git main",
            "git push example.invalid:demo.git main",
            "git push https://example.invalid/r.git main",
            "git push ext::helper main",
            "git push -o ci.skip origin main",
            "git push --repo={} main".format(REAL_REMOTE),
            "git status && git push origin main",
            cwd=self.real,
        )
        self.assert_action(
            "ask",
            check_publishing,
            "git -C {} push origin main".format(self.real),
            "cd {} && git push origin main".format(self.real),
        )

    def test_a_push_url_decides_where_the_push_goes(self):
        self.git("-C", str(self.test_repository), "remote", "set-url", "--push", "origin", REAL_REMOTE)

        self.assert_action("ask", check_publishing, "git push", "git push origin main", cwd=self.test_repository)

    def test_a_rewritten_url_decides_where_the_push_goes(self):
        source = self.git("-C", str(self.test_repository), "remote", "get-url", "origin")
        self.git("-C", str(self.test_repository), "config", "url.{}.pushInsteadOf".format(REAL_REMOTE), source)

        self.assert_action(
            "ask", check_publishing, "git push", "git push origin main", "git push {} main".format(source), cwd=self.test_repository
        )

    def test_a_push_without_a_remote_asks_if_any_remote_is_real(self):
        self.git("-C", str(self.test_repository), "remote", "add", "other", REAL_REMOTE)

        self.assert_action("ask", check_publishing, "git push", cwd=self.test_repository)
        self.assert_action(None, check_publishing, "git push origin main", cwd=self.test_repository)

    def test_every_address_of_a_remote_counts(self):
        self.git("-C", str(self.test_repository), "remote", "set-url", "--add", "origin", REAL_REMOTE)

        self.assert_action("ask", check_publishing, "git push origin main", cwd=self.test_repository)

    def test_a_push_without_a_remote_asks_if_a_branch_has_a_real_address(self):
        self.git("-C", str(self.test_repository), "config", "branch.main.pushRemote", REAL_REMOTE)

        self.assert_action("ask", check_publishing, "git push", cwd=self.test_repository)

    def test_rejects_a_push_that_it_cannot_see(self):
        self.assert_action(
            "deny",
            check_publishing,
            'git -C "$R" push -q origin main',
            "git -C $(pwd) push origin main",
            "cd $R && git push -q",
            "cd - && git push",
            "git -C missing push",
            "git init -q new && git -C new push {} main".format(self.tmp / "other.git"),
            "git push origin $(git branch --show-current)",
            "git $c origin main",
            "git --git-dir=x/.git push origin main",
            "echo main | xargs git push origin",
            "git push origin {main,other}",
            "git pu{sh,ll} origin main",
            'git push origin "unclosed',
            cwd=self.test_repository,
        )

    def test_rejects_a_push_when_the_command_can_change_its_remote(self):
        self.assert_action(
            "deny",
            check_publishing,
            "git remote set-url origin {} && git push".format(REAL_REMOTE),
            "git config remote.origin.url {}; git push".format(REAL_REMOTE),
            "GIT_DIR=../real/.git git push origin main",
            "export GIT_DIR=../real/.git; git push origin main",
            cwd=self.test_repository,
        )
        self.assert_action("ask", check_publishing, "git -c a.b=c push origin main", cwd=self.test_repository)

    def test_rejects_a_local_push_after_a_cd_that_may_fail_in_a_real_repository(self):
        self.assert_action("deny", check_publishing, "cd {}; git push".format(self.test_repository), cwd=self.real)

    def test_a_task_branch_push_still_gets_its_form(self):
        self.git("-C", str(self.real), "branch", "feature/x")

        self.assert_action(None, check_publishing, "git push -u origin feature/x:refs/heads/feature/x", cwd=self.real)
        self.assert_action("deny", check_publishing, "git push -u origin feature/x | tail -1", cwd=self.real)
        self.assert_action("ask", check_publishing, "git push origin feature/y:refs/heads/feature/y", cwd=self.real)
        self.assert_action("deny", check_publishing, "git -C missing push origin feature/x:refs/heads/feature/x")

    def test_the_rejection_gives_a_form_that_the_hook_can_check(self):
        decision = check_publishing('git -C "$R" push', repository_in=git_repository_in(str(self.tmp)))

        self.assertIn("`git -C <absolute-path> push <remote> <branch>`", decision.reason)

    def test_text_with_the_word_push_gets_no_answer(self):
        self.assert_action(
            None,
            check_publishing,
            "git grep -oE '.{0,140}(push|pull).{0,160}' main",
            'git log --format="{a,b}" --grep push',
            "git log --grep \\{push,pull\\}",
            "mkdir {a,b} && git status && echo push",
            "git add {a,b}\nlist.push(x)",
            "echo ${name,,} git push",
            "git show ${name,,} && git log --grep push",
            cwd=self.real,
        )

    def test_a_brace_in_another_program_does_not_hide_a_push(self):
        self.assert_action("ask", check_publishing, "mkdir -p {a,b} && git push origin main", cwd=self.real)
        self.assert_action("deny", check_publishing, "{git,push,origin,main}", cwd=self.real)


class LostWorkQuestionTests(QuestionTests):
    def test_a_reset_that_loses_nothing_gets_no_question(self):
        self.assert_action(
            None,
            check_git_safety,
            "git reset --hard",
            "git reset --hard HEAD",
            "git reset -q --hard origin/main",
            cwd=self.real,
        )

    def test_a_reset_that_loses_changes_asks(self):
        (self.real / "a").write_text("changed")

        self.assert_action("ask", check_git_safety, "git reset --hard", "git reset --hard origin/main", cwd=self.real)

    def test_a_reset_that_leaves_a_commit_in_no_branch_asks(self):
        (self.real / "a").write_text("mine")
        self.git("-C", str(self.real), "commit", "-qam", "mine")

        self.assert_action("ask", check_git_safety, "git reset --hard HEAD~1", "git reset --hard origin/main", cwd=self.real)
        self.assert_action(None, check_git_safety, "git reset --hard", cwd=self.real)

        self.git("-C", str(self.real), "branch", "saved")

        self.assert_action(None, check_git_safety, "git reset --hard HEAD~1", cwd=self.real)

    def test_a_reset_after_a_squash_merge_gets_no_question(self):
        in_test = ["-C", str(self.test_repository)]
        for text in ("one", "two"):
            (self.test_repository / "a").write_text(text)
            self.git(*in_test, "commit", "-qam", text)
        self.git(*in_test, "switch", "-q", "-c", "merge", "origin/main")
        self.git(*in_test, "merge", "-q", "--squash", "main")
        self.git(*in_test, "commit", "-qm", "squash")
        self.git(*in_test, "push", "-q", "origin", "merge:main")
        self.git(*in_test, "switch", "-q", "main")
        self.git(*in_test, "branch", "-qD", "merge")

        self.assert_action(None, check_git_safety, "git reset --hard origin/main", cwd=self.test_repository)

    def test_a_clean_that_git_does_not_understand_is_rejected(self):
        self.assert_action("deny", check_git_safety, "git clean -f --not-an-option", cwd=self.real)

    def test_a_clean_asks_only_when_it_deletes_something(self):
        self.assert_action(None, check_git_safety, "git clean -f", "git clean -fdx", "git clean -fdq", cwd=self.real)

        (self.real / "new").write_text("mine")

        self.assert_action(
            "ask", check_git_safety, "git clean -f", "git clean -qfd", "git clean -f --quiet", "git clean -f new", cwd=self.real
        )
        self.assert_action(None, check_git_safety, "git clean -f -e new", "git clean -fq a", cwd=self.real)

    def test_rejects_what_it_cannot_see(self):
        self.assert_action(
            "deny",
            check_git_safety,
            'git -C "$R" reset --hard',
            "cd $R && git clean -fd",
            "git reset --hard $commit",
            "git reset --hard missing",
            "git clean -f $folder",
            "git log --format=%H | xargs git reset --hard",
            "git -C missing reset --hard",
            "git --git-dir=x/.git reset --hard",
            "git add {a,b} && git reset --hard",
            'git push --force "unclosed',
            "git add -A src/{a,b}",
            cwd=self.real,
        )


class TemporaryRepositoryTests(QuestionTests):
    def setUp(self):
        super().setUp()
        self.is_temporary = temporary_check(str(self.root), [str(self.tmp / "temporary"), str(self.root)])
        self.temporary = self.tmp / "temporary/test"
        self.git("clone", "-q", str(self.tmp / "sources/test-source"), str(self.temporary))
        self.lose_everything(self.temporary)

    def lose_everything(self, folder):
        (folder / "a").write_text("changed")
        (folder / "new").write_text("mine")
        self.git("-C", str(folder), "commit", "-q", "--allow-empty", "-m", "mine")

    def test_nothing_is_lost_in_a_repository_in_the_temporary_folder(self):
        self.assert_action(None, check_git_safety, "git reset --hard HEAD~1", "git clean -fd", cwd=self.temporary)
        self.assert_action(None, check_local_work, "git checkout -f main", "git restore .", cwd=self.temporary)

    def test_a_repository_that_the_command_creates_there_has_nothing_to_lose(self):
        new = self.tmp / "temporary/new"

        self.assert_action(None, check_git_safety, "git clone -q x {0} && git -C {0} reset --hard HEAD~1".format(new))

    def test_a_folder_that_only_the_shell_knows_is_not_temporary(self):
        self.assert_action(
            "deny", check_git_safety, 'git -C "$R" reset --hard', "cd - && git reset --hard", cwd=self.temporary
        )

    def test_a_worktree_there_of_a_repository_elsewhere_can_lose_work(self):
        worktree = self.tmp / "temporary/worktree"
        self.git("-C", str(self.real), "worktree", "add", "-q", "-b", "x", str(worktree))
        self.lose_everything(worktree)

        self.assert_action("ask", check_git_safety, "git reset --hard", cwd=worktree)

    def test_the_atelier_folder_is_never_temporary(self):
        project = self.root / "repositories/demo"
        project.parent.mkdir()
        self.git("clone", "-q", str(self.tmp / "sources/test-source"), str(project))
        self.lose_everything(project)

        self.assert_action("ask", check_git_safety, "git reset --hard", cwd=project)

    def test_a_push_from_there_to_a_real_remote_still_asks(self):
        self.git("-C", str(self.temporary), "remote", "set-url", "origin", REAL_REMOTE)

        self.assert_action("ask", check_publishing, "git push origin main", cwd=self.temporary)

    def test_the_folders_of_the_system_are_temporary(self):
        is_temporary = temporary_check("/somewhere/atelier")

        self.assertTrue(is_temporary(os.path.realpath("/tmp/x")))
        self.assertTrue(is_temporary(str(self.tmp)))
        self.assertFalse(is_temporary("/somewhere/else"))
        self.assertFalse(is_temporary(os.path.realpath("/tmp")))


if __name__ == "__main__":
    unittest.main()
