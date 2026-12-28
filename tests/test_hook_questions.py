import os
import unittest
from unittest import mock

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
            "git push .. main",
            "git push file://{} main".format(self.tmp / "other.git"),
            "git commit -qam x && git push -q",
            "git fetch && git push origin main && git push origin v1",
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
        self.assert_action(
            "deny",
            check_publishing,
            "gh repo fork --remote && git push origin main",
            "rm -rf x && git clone {} x && git push origin main".format(REAL_REMOTE),
            "python3 publish.py; git push origin main",
            "cd ../real && out=$(git push origin main 2>&1); echo $out",
            "./test; git push origin main",
            "env -C ../real git push origin main",
            "GIT_CONFIG_GLOBAL=x git push origin main",
            cwd=self.test_repository,
        )

    def test_a_git_option_can_change_the_remote(self):
        self.assert_action(
            "ask",
            check_publishing,
            "git -c remote.origin.pushurl={} push origin main".format(REAL_REMOTE),
            "git -c url.x.insteadOf=y push origin main",
            "git --config-env=remote.origin.url=X push origin main",
            cwd=self.test_repository,
        )
        self.assert_action(
            None,
            check_publishing,
            "git -c user.name=x push origin main",
            "git --no-pager push origin main",
            "GIT_CONFIG_GLOBAL=/dev/null git push origin main",
            cwd=self.test_repository,
        )

    def test_rejects_a_push_to_a_destination_that_git_does_not_know(self):
        self.git("-C", str(self.test_repository), "remote", "add", "prod", REAL_REMOTE)
        self.git("-C", str(self.test_repository), "config", "remotes.all", "origin prod")

        self.assert_action("deny", check_publishing, "git push all main", "git push missing main", cwd=self.test_repository)

    def test_rejects_a_push_of_a_repository_with_no_remote(self):
        self.git("-C", str(self.test_repository), "remote", "remove", "origin")

        self.assert_action("deny", check_publishing, "git push", "git push -u origin main", cwd=self.test_repository)

    def test_the_value_of_an_option_is_not_the_destination(self):
        self.git("-C", str(self.test_repository), "remote", "add", "prod", REAL_REMOTE)

        self.assert_action(
            "ask",
            check_publishing,
            "git push --push-opt origin prod main",
            "git push -oo prod main",
            "git push --rep={} main".format(REAL_REMOTE),
            cwd=self.test_repository,
        )

    def test_a_name_with_the_word_config_does_not_hide_the_remote(self):
        folder = self.clone("config")

        self.assert_action(
            None, check_publishing, "git -C {} push origin main".format(folder), "git -C {} push origin HEAD:config-push".format(folder)
        )

    def test_a_brace_in_one_git_command_does_not_hide_the_push_of_another(self):
        self.assert_action(
            "deny",
            check_publishing,
            'git add {a,b} && git -C "$(x || pwd)" push origin main',
            'git -c x.y="a|b" push origin {main,dev}',
            "git -C {.,push} origin main",
            cwd=self.real,
        )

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
            "git reset --hard {HEAD,main}",
            'git add {a,b} && git -C "$(x || pwd)" reset --hard',
            'git push --force "unclosed',
            "git add -A src/{a,b}",
            "env -C ../other git reset --hard",
            "env -i -C ../other git clean -fd",
            "env -u HOME -C ../other git clean -fd",
            "GIT_DIR=../other/.git GIT_WORK_TREE=../other git reset --hard",
            "git -c core.workTree=../other reset --hard",
            "git clean -f log{1..2}.txt",
            "git clean -f ~/new",
            "git clean -f --qui",
            cwd=self.real,
        )

    def test_the_check_of_a_clean_deletes_nothing(self):
        (self.real / "new").write_text("mine")

        self.assert_action("deny", check_git_safety, "git clean -f --no-dry-run", "git clean -f --no-dry", cwd=self.real)
        self.assertTrue((self.real / "new").exists())

    def test_rejects_a_command_whose_earlier_part_can_change_what_is_lost(self):
        self.assert_action(
            "deny",
            check_git_safety,
            "git switch x && git reset --hard origin/main",
            "echo $(git switch x) && git reset --hard origin/main",
            "git stash pop && git reset --hard",
            "git reset -q && git clean -fd",
            "git branch -D saved && git reset --hard HEAD",
            "python3 x.py; git clean -fd",
            "bin/test && git clean -fd",
            "git fetch -q && git reset --hard origin/main",
            cwd=self.real,
        )
        self.assert_action(
            None,
            check_git_safety,
            "git fetch -q origin && git status && git clean -fd",
            "git status && git reset --hard origin/main",
            "/bin/echo x && git clean -fd && git reset --hard",
            "git reset --hard && python3 x.py",
            cwd=self.real,
        )

    def test_rejects_a_command_whose_output_the_shell_keeps(self):
        self.assert_action(
            "deny",
            check_git_safety,
            "cd ../other && out=$(git reset --hard 2>&1)",
            'cd ../other && echo "$(git clean -fd)"',
            "cat <<EOF\n$(git reset --hard)\nEOF",
            cwd=self.real,
        )
        self.assert_action("deny", check_local_work, "cd ../other && out=$(git checkout -f main)", cwd=self.real)

    def test_a_reset_to_a_revision_with_braces_is_checked(self):
        self.assert_action(None, check_git_safety, "git reset --hard @{u}", "git reset --hard 'HEAD@{0}'", cwd=self.real)

        (self.real / "a").write_text("changed")

        self.assert_action("ask", check_git_safety, "git reset --hard @{u}", cwd=self.real)

    def test_a_folder_with_no_repository_has_nothing_to_lose(self):
        folder = self.tmp / "plain"
        folder.mkdir()

        self.assert_action(None, check_git_safety, "git reset --hard", "git clean -f", cwd=folder)

    def test_a_reset_in_a_repository_with_no_commits_asks_only_if_files_are_staged(self):
        folder = self.tmp / "empty"
        self.git("init", "-q", str(folder))
        self.assert_action(None, check_git_safety, "git reset --hard", cwd=folder)

        (folder / "new").write_text("mine")
        self.git("-C", str(folder), "add", "new")
        (folder / "inner").mkdir()

        self.assert_action("ask", check_git_safety, "git reset --hard", cwd=folder)
        self.assert_action("ask", check_git_safety, "git reset --hard", cwd=folder / "inner")

    def test_the_first_reset_to_a_remote_asks_if_it_overwrites_a_file(self):
        folder = self.tmp / "connected"
        self.git("init", "-q", str(folder))
        self.git("-C", str(folder), "fetch", "-q", str(self.test_repository), "main:refs/remotes/origin/main")
        self.assert_action(None, check_git_safety, "git reset --hard origin/main", cwd=folder)

        (folder / "a").write_text("mine")

        self.assert_action("ask", check_git_safety, "git reset --hard origin/main", cwd=folder)

    def test_a_tag_with_the_name_of_the_branch_does_not_hide_its_commits(self):
        in_real = ["-C", str(self.real)]
        self.git(*in_real, "tag", "x")
        self.git(*in_real, "switch", "-q", "-c", "x")
        self.git(*in_real, "commit", "-q", "--allow-empty", "-m", "mine")

        self.assert_action("ask", check_git_safety, "git reset --hard HEAD~1", cwd=self.real)

    def test_a_branch_opened_with_another_letter_case_does_not_hide_its_commits(self):
        in_real = ["-C", str(self.real)]
        self.git(*in_real, "switch", "-q", "-c", "Topic")
        self.git(*in_real, "commit", "-q", "--allow-empty", "-m", "mine")
        self.git(*in_real, "symbolic-ref", "HEAD", "refs/heads/TOPIC")
        if not (self.real / ".git/refs/heads/TOPIC").exists():
            self.skipTest("this disk does not ignore the letter case")

        self.assert_action("ask", check_git_safety, "git reset --hard HEAD~1", cwd=self.real)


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

    def test_an_earlier_part_of_the_command_does_not_matter_there(self):
        self.assert_action(None, check_git_safety, "python3 x.py; git switch x; git reset --hard", cwd=self.temporary)

    def test_an_earlier_part_matters_if_a_cd_to_there_can_fail_in_a_real_repository(self):
        command = "cd {}; git switch x; git reset --hard origin/main".format(self.temporary)

        self.assert_action("deny", check_git_safety, command, cwd=self.real)
        self.assert_action(None, check_git_safety, command, cwd=self.temporary)

    def test_rejects_a_folder_there_that_the_command_replaces(self):
        self.assert_action(
            "deny",
            check_git_safety,
            "rm -rf {1} && git -C {0} worktree add {1} x && git -C {1} reset --hard".format(self.real, self.temporary),
            "rm -rf {1} && ln -s {0} {1} && git -C {1} reset --hard".format(self.real, self.temporary),
            "rm -rf {1} && mv {0} {1} && git -C {1} clean -fd".format(self.real, self.temporary),
        )

    def test_rejects_a_folder_there_that_does_not_exist_yet(self):
        new = self.tmp / "temporary/new"

        self.assert_action(
            "deny",
            check_git_safety,
            "git -C {0} worktree add {1} x && git -C {1} reset --hard origin/main".format(self.real, new),
            "ln -s {0} {1} && git -C {1} reset --hard".format(self.real, new),
            "git clone -q x {0} && git -C {0} reset --hard".format(new),
        )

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

    def test_a_system_without_a_folder_to_write_in_does_not_stop_the_check(self):
        def no_folder():
            raise FileNotFoundError("No usable temporary directory found")

        with mock.patch("tempfile.gettempdir", no_folder), mock.patch.dict(os.environ, {"TMPDIR": "/elsewhere/tmp"}):
            is_temporary = temporary_check("/somewhere/atelier")

        self.assertTrue(is_temporary(os.path.realpath("/tmp/x")))
        self.assertTrue(is_temporary("/elsewhere/tmp/x"))
        self.assertFalse(is_temporary("/somewhere/else"))

    def test_without_that_folder_and_its_variable_only_tmp_is_temporary(self):
        with mock.patch("tempfile.gettempdir", side_effect=FileNotFoundError), mock.patch.dict(os.environ):
            os.environ.pop("TMPDIR", None)
            is_temporary = temporary_check("/somewhere/atelier")

        self.assertTrue(is_temporary(os.path.realpath("/tmp/x")))
        self.assertFalse(is_temporary("/elsewhere/tmp/x"))


if __name__ == "__main__":
    unittest.main()
