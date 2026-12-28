import os
import subprocess
import unittest
from unittest import mock

import hooks_support  # noqa: F401
from atelier_hooks.local_work import check_local_work
from atelier_hooks.repository import GitRepository, git_repository_in
from support import WorkspaceTestCase


class StubRepository:
    def __init__(self, changes=False, new_files_in=(), unsaved_branches=(), folders=(), files=(), stash=False):
        self._changes, self._new_files_in, self._stash = changes, new_files_in, stash
        self._unsaved_branches, self._folders, self._files = set(unsaved_branches), folders, files

    def loses_changes(self, source, paths):
        return self._changes or source in self._new_files_in

    def loses_commits_without(self, branches):
        return bool(self._unsaved_branches & set(branches))

    def has_stash(self):
        return self._stash

    def is_folder(self, path):
        return path in self._folders

    def is_file(self, path):
        return path in self._files


CLEAN = StubRepository(folders=("docs",))
DIRTY = StubRepository(changes=True, unsaved_branches=("local",), folders=("docs",), files=("[id].py",), stash=True)

WHOLE_FOLDERS = (
    "git checkout -- .",
    "git checkout .",
    "git checkout HEAD -- .",
    "git checkout -q main -- docs/",
    "git checkout -- docs",
    "git checkout -- '*.py'",
    "git checkout --pathspec-from-file=list",
    "git restore .",
    "git restore ./",
    "git restore :/",
    "git restore ':(top)docs'",
    "git restore docs",
    "git restore -SW .",
    "git restore --staged --worktree .",
    "git restore --source=HEAD~1 .",
    "git restore -s HEAD a.py docs",
    "git restore -sSTAGING .",
    'git restore -- "$files"',
    "git restore $(git diff --name-only)",
    "git diff --name-only | xargs git restore",
    "git diff --name-only | xargs git restore a.py",
    "git diff --name-only | xargs -I{} git restore -- {}",
    "git diff --name-only | xargs git checkout",
    "git diff --name-only | xargs git checkout HEAD --",
    "git diff --name-only | xargs -n 1 git checkout HEAD -- a.py",
    "git diff --name-only | sudo xargs env git checkout --",
    "git restore --pathspec-from-file=list",
    "ls && git restore .",
)
FORCED_SWITCH = (
    "git checkout -f",
    "git checkout --force main",
    "git checkout -qf main",
    "git switch -f main",
    "git switch --force main",
    "git switch --discard-changes main",
    "git switch -f -c new main",
    "git checkout -f main --",
)


class LocalWorkTests(unittest.TestCase):
    def check(self, command, repository):
        return check_local_work(command, lambda directories: repository)

    def assert_action(self, action, repository, *commands):
        for command in commands:
            with self.subTest(command=command):
                decision = self.check(command, repository)

                self.assertEqual(decision.action if decision else None, action)

    def assert_rejects_with(self, form, command, repository_in):
        with self.subTest(command=command):
            decision = check_local_work(command, repository_in)

            self.assertEqual(decision.action if decision else None, "deny")
            self.assertIn(form, decision.reason)

    def test_rejects_discarding_whole_folders_with_changes(self):
        self.assert_action("deny", DIRTY, *WHOLE_FOLDERS)

    def test_the_rejection_gives_the_form_that_names_the_files(self):
        form = "`git -C <absolute-path> restore -- <file>...`"

        self.assert_rejects_with(form, "git restore .", lambda directories: DIRTY)

    def test_allows_discarding_whole_folders_when_nothing_changed(self):
        self.assert_action(None, CLEAN, *WHOLE_FOLDERS)

    def test_rejects_taking_a_folder_from_a_commit_that_has_a_new_file(self):
        repository = StubRepository(new_files_in=("other",), folders=("docs",))

        self.assert_action(
            "deny",
            repository,
            "git checkout other -- .",
            "git checkout other docs",
            "git restore -s other .",
            "git restore --source=other docs",
            "git restore -sother .",
        )
        self.assert_action(None, repository, "git checkout main -- .", "git restore .")

    def test_allows_commands_that_discard_no_change_or_only_named_files(self):
        self.assert_action(
            None,
            DIRTY,
            "git restore a.py src/b.py",
            "git restore --source HEAD --staged --worktree -- a.py b.py",
            "git restore -- '[id].py'",
            "git checkout -- a.py",
            "git checkout -f -- a.py",
            "git checkout main --",
            "git checkout --",
            "git checkout -b new docs",
            "git checkout a.py",
            "git restore --staged .",
            "git restore -S docs",
            "git checkout main",
            'git checkout "$branch"',
            "git checkout -",
            "git checkout @{-1}",
            "git checkout -b docs",
            "git checkout -qb docs",
            "git checkout -bfix",
            "git checkout -q -B docs origin/main",
            "git switch main",
            "git switch -c feature/x",
            "git switch -cfoo",
            "git status",
        )

    def test_rejects_a_switch_with_a_variable_that_holds_an_option(self):
        for command in (
            "git checkout ${FORCE:--f} main",
            "FORCE=-f; git checkout $FORCE main",
            'FORCE="--discard-changes"; git switch "$FORCE" main',
            "FORCE=--force; git checkout ${FORCE}",
        ):
            self.assert_rejects_with("literally", command, lambda directories: DIRTY)

    def test_allows_a_switch_to_the_branch_in_a_variable(self):
        self.assert_action(
            None,
            DIRTY,
            "git checkout $branch",
            'branch=fix/x; git checkout "$branch"',
            "git switch ${BRANCH:-main}",
            "LEVEL=-1; git checkout $branch",
            "MSG='- wip'; git stash push -m \"$MSG\"",
            'NAME=-old; git checkout -b "$NAME"',
            'tar -cf x --file=- a; git checkout "$file"',
        )

    def test_asks_before_a_forced_switch_that_discards_changes(self):
        self.assert_action("ask", DIRTY, *FORCED_SWITCH)

    def test_asks_before_a_forced_switch_to_a_branch_that_has_a_new_file(self):
        repository = StubRepository(new_files_in=("other",))

        self.assert_action("ask", repository, "git checkout -f other", "git switch -f other", "git switch -f -c new other")
        self.assert_action(None, repository, "git checkout -f main", "git checkout -f")

    def test_allows_a_forced_switch_when_nothing_changed(self):
        self.assert_action(None, CLEAN, *FORCED_SWITCH)

    def test_asks_before_deleting_saved_changes(self):
        self.assert_action("ask", DIRTY, "git stash drop", "git stash drop -q stash@{1}", "git stash clear")

    def test_allows_the_other_stash_commands(self):
        self.assert_action(None, CLEAN, "git stash drop", "git stash clear")
        self.assert_action(
            None, DIRTY, "git stash", "git stash pop", "git stash push -m drop", "git stash list", "git stash push -- clear"
        )

    def test_asks_before_deleting_a_branch_whose_commits_are_nowhere_else(self):
        self.assert_action(
            "ask",
            DIRTY,
            "git branch -D local",
            "git branch -D saved local",
            "git branch -d -f local",
            "git branch -df local",
            "git branch --delete --force local",
            "git branch -d local || git branch -D local",
            "git push origin x; git branch -D -- local",
        )

    def test_allows_deleting_a_branch_whose_commits_are_elsewhere(self):
        self.assert_action(None, DIRTY, "git branch -D saved", "git branch -d local", "git branch -Dq saved other")

    def test_allows_deleting_a_remote_tracking_branch(self):
        self.assert_action(None, DIRTY, "git branch -D -r origin/local", "git branch -rD origin/local")

    def test_rejects_deleting_branches_that_only_the_shell_knows(self):
        for command in (
            "git branch -D",
            "git branch --merged | xargs git branch -D",
            "git branch --merged | xargs git branch -D saved",
            "git branch --merged | xargs -I{} git branch -D {}",
            'git branch -D "$name"',
            "git branch -D $(git branch --list 'x*')",
            "git branch -D @{-1}",
        ):
            self.assert_rejects_with("`git -C <absolute-path> branch -D <branch>...`", command, lambda directories: CLEAN)

    def test_rejects_what_it_cannot_check_with_the_form_that_it_can(self):
        for command in (
            'git -C "$repo" branch -D x',
            "cd new && git switch -f main",
            "git -C missing restore .",
            "git -C missing stash drop",
        ):
            with self.subTest(command=command):
                decision = check_local_work(command)

                self.assertEqual(decision.action if decision else None, "deny")
                self.assertIn("git -C <absolute-path>", decision.reason)

    def test_changes_in_a_start_folder_that_a_cd_may_not_leave_are_never_a_question(self):
        def only_the_start_folder_has_work(directories):
            return CLEAN if directories else DIRTY

        for command in (
            "(cd other && ls); git restore .",
            "cd other; git checkout -f main",
            "cd other; git branch -D local",
            "cd other; git stash drop",
        ):
            self.assert_rejects_with("git -C <absolute-path>", command, only_the_start_folder_has_work)
        self.assertIsNone(check_local_work("git -C other restore .", only_the_start_folder_has_work))

    def test_follows_every_way_to_change_the_folder(self):
        def only_the_other_folder_has_work(directories):
            return DIRTY if directories == ["other"] else CLEAN

        for command in (
            "cd other && git branch -D local",
            "cd -- other && git branch -D local",
            "cd -P other && git branch -D local",
            "pushd other && git branch -D local",
            "builtin cd other && git branch -D local",
            "{ cd other; git branch -D local; }",
            "if cd other; then git branch -D local; fi",
            "X=1 cd other && git branch -D local",
        ):
            with self.subTest(command=command):
                decision = check_local_work(command, only_the_other_folder_has_work)

                self.assertEqual(decision.action if decision else None, "ask")

    def test_a_folder_of_the_start_folder_counts_when_a_cd_may_not_have_run(self):
        start = StubRepository(changes=True, folders=("docs",))

        decision = check_local_work("cd other; git restore docs", lambda directories: StubRepository() if directories else start)

        self.assertEqual(decision.action if decision else None, "deny")

    def test_an_error_in_the_repository_is_not_a_command_that_cannot_be_parsed(self):
        repository = mock.Mock(loses_commits_without=mock.Mock(side_effect=ValueError))

        with self.assertRaises(ValueError):
            self.check("git branch -D x", repository)

    def test_another_git_folder_in_the_options_cannot_be_checked(self):
        self.assert_action("deny", CLEAN, "git --git-dir=/x/.git branch -D saved", "git --work-tree /x restore .")
        self.assert_action(None, CLEAN, "git --no-pager -c color.ui=never branch -D saved")

    def test_rejects_a_command_that_can_lose_work_and_cannot_be_parsed(self):
        for command in (
            "git restore {docs,src}",
            "git checkout -- {docs,src}",
            "git checkout . {docs,src}",
            "git checkout -f {main,}",
            "git switch --discard-changes {main,}",
            "git stash drop {0,}",
            "git branch -D {a,b}",
            "git branch -df {a,b}",
            "git branch --delete --force {a,b}",
            'git restore docs "unclosed',
        ):
            self.assert_rejects_with("in a command of its own", command, lambda directories: CLEAN)

    def test_braces_in_one_git_command_do_not_hide_what_another_loses(self):
        self.assert_action("ask", DIRTY, "git add {a,b} && git checkout -f main")
        self.assert_action(None, CLEAN, "git add {a,b} && git checkout -f main")

    def test_a_part_that_cannot_be_parsed_does_not_mix_two_commands(self):
        self.assert_action(
            None,
            DIRTY,
            "git add {a,b} && git checkout main && rm -f x",
            "git add {a,b}; git branch --list | grep -D skip x",
            "git add {a,b}\ngit checkout main\ncp -f a .",
        )

    def test_the_strictest_answer_wins(self):
        self.assert_action("deny", DIRTY, "git stash drop && git restore .")


class GitRepositoryWorkTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.clone = self.tmp / "clone"
        self.git("clone", "-q", self.make_remote(files={"first": "first\n"}), str(self.clone))
        self.repository = GitRepository(str(self.clone))

    def in_clone(self, *arguments):
        return self.git("-C", str(self.clone), *arguments)

    def commit(self, name, content="content\n"):
        (self.clone / name).write_text(content)
        self.in_clone("add", "--", name)
        self.in_clone("commit", "-q", "-m", name)

    def make_branch(self, branch, *files, content="content\n"):
        self.in_clone("switch", "-q", "-c", branch, "main")
        for name in files:
            self.commit(name, content)
        self.in_clone("switch", "-q", "main")

    def squash_merge(self, branch):
        self.in_clone("merge", "-q", "--squash", branch)
        self.in_clone("commit", "-q", "-m", "squash")

    def assert_loses_commits(self, expected, *branches):
        self.assertIs(self.repository.loses_commits_without(list(branches)), expected)

    def test_sees_changes_only_in_the_paths_of_the_command(self):
        (self.clone / "docs").mkdir()
        self.commit("docs/page")
        self.assertIs(self.repository.loses_changes("", []), False)

        (self.clone / "first").write_text("changed")

        self.assertIs(self.repository.loses_changes("", []), True)
        self.assertIs(self.repository.loses_changes("", ["first"]), True)
        self.assertIs(self.repository.loses_changes("", ["docs"]), False)

    def test_a_new_file_is_lost_only_if_the_source_has_it(self):
        self.make_branch("other", "second")
        (self.clone / "third").write_text("mine")
        self.assertIs(self.repository.loses_changes("other", []), False)

        (self.clone / "second").write_text("mine")

        self.assertIs(self.repository.loses_changes("other", []), True)
        self.assertIs(self.repository.loses_changes("other", ["third"]), False)
        self.assertIs(self.repository.loses_changes("main", []), False)
        self.assertIs(self.repository.loses_changes("", []), False)
        self.assertIs(self.repository.loses_changes("not-a-commit", ["first"]), False)

    def test_a_new_file_is_lost_wherever_the_command_runs(self):
        (self.clone / "docs").mkdir()
        self.commit("docs/page")
        self.make_branch("other", "second")
        (self.clone / "second").write_text("mine")

        repository = GitRepository(str(self.clone / "docs"))

        self.assertIs(repository.loses_changes("other", []), True)
        self.assertIs(repository.loses_changes("other", ["."]), False)

    def test_a_new_file_is_lost_to_a_name_that_takes_its_place(self):
        (self.clone / ".git/info/exclude").write_text("ignored\n")
        self.make_branch("other", "ignored-not", "folder")
        self.in_clone("switch", "-q", "other")
        (self.clone / "nested").mkdir()
        self.commit("nested/file")
        (self.clone / "ignored").write_text("theirs")
        self.in_clone("add", "-f", "ignored")
        self.in_clone("commit", "-q", "-m", "ignored")
        self.in_clone("switch", "-q", "main")

        for name in ("folder/file", "nested", "ignored"):
            with self.subTest(name=name):
                path = self.clone / name
                path.parent.mkdir(exist_ok=True)
                path.write_text("mine")

                self.assertIs(self.repository.loses_changes("other", []), True)

                path.unlink()
        self.assertIs(self.repository.loses_changes("other", []), False)

    def test_a_new_link_to_a_folder_is_one_file(self):
        self.make_branch("other")
        self.in_clone("switch", "-q", "other")
        (self.clone / "nested").mkdir()
        self.commit("nested/file")
        self.in_clone("switch", "-q", "main")
        (self.tmp / "elsewhere").mkdir()
        (self.clone / "nested").symlink_to(self.tmp / "elsewhere")

        self.assertIs(self.repository.loses_changes("other", []), True)

    def test_the_disk_says_whether_the_letter_case_matters(self):
        self.make_branch("other", "Second")
        (self.clone / "second").write_text("mine")

        self.assertIs(self.repository.loses_changes("other", []), (self.clone / "Second").exists())

    def test_what_git_already_has_is_not_a_new_file(self):
        (self.clone / "docs").mkdir()
        self.commit("docs/page")
        self.make_branch("other")
        self.in_clone("switch", "-q", "other")
        self.in_clone("mv", "first", "First")
        self.in_clone("rm", "-q", "docs/page")
        self.in_clone("commit", "-q", "-m", "rename")
        self.commit("docs")
        self.in_clone("switch", "-q", "main")

        self.assertIs(self.repository.loses_changes("other", []), False)

    def test_does_not_list_the_new_files_of_the_folder(self):
        self.make_branch("other", "second")
        (self.clone / "second").write_text("mine")
        run = subprocess.run

        def run_without_the_slow_list(command, **options):
            if "--others" in command:
                raise subprocess.TimeoutExpired(command, 5)
            return run(command, **options)

        with mock.patch("subprocess.run", run_without_the_slow_list):
            self.assertIs(self.repository.loses_changes("other", []), True)

    def test_a_folder_without_changes_can_be_restored(self):
        (self.clone / "docs").mkdir()
        self.commit("docs/page")
        (self.clone / "first").write_text("changed")

        self.assertIsNone(check_local_work("git restore docs", lambda directories: self.repository))

    def test_a_branch_that_is_only_on_the_remote_can_be_the_source(self):
        self.make_branch("other", "second")
        self.in_clone("push", "-q", "origin", "other")
        self.in_clone("branch", "-D", "other")
        (self.clone / "second").write_text("mine")

        self.assertIs(self.repository.loses_changes("other", []), True)

    def test_a_forced_switch_to_something_unknown_is_unknown(self):
        self.assertIs(self.repository.loses_changes("$branch", []), None)
        self.assertIs(self.repository.loses_changes("first", []), False)

    def test_changes_in_a_submodule_stay(self):
        source = self.make_remote("module")
        self.in_clone("-c", "protocol.file.allow=always", "submodule", "add", "-q", source, "module")
        self.in_clone("commit", "-q", "-m", "module")
        (self.clone / "module/README.md").write_text("changed")

        self.assertIs(self.repository.loses_changes("", []), False)

    def test_a_deleted_file_with_an_odd_name_is_still_one_file(self):
        (self.clone / "[id]").mkdir()
        (self.clone / "i").mkdir()
        self.commit("i/a$b")
        self.commit("[id]/a$b")
        (self.clone / "[id]/a$b").unlink()

        self.assertTrue(self.repository.is_file("[id]/a$b"))
        self.assertFalse(self.repository.is_file("[id]"))
        self.assertFalse(self.repository.is_file("[f]irst"))
        self.assertIsNone(check_local_work("git restore -- '[id]/a$b'", lambda directories: self.repository))

    def test_the_previous_branch_can_be_the_source(self):
        self.make_branch("other", "second")
        (self.clone / "second").write_text("mine")

        self.assertIs(self.repository.loses_changes("-", []), True)

    def test_sees_the_stash(self):
        self.assertIs(self.repository.has_stash(), False)

        (self.clone / "first").write_text("changed")
        self.in_clone("stash")

        self.assertIs(self.repository.has_stash(), True)

    def test_a_missing_folder_is_unknown_and_one_without_git_has_nothing_to_lose(self):
        outside = self.tmp / "outside"
        outside.mkdir()

        for folder, expected in ((self.tmp / "missing", None), (outside, False)):
            with self.subTest(folder=folder.name):
                repository = GitRepository(str(folder))

                self.assertIs(repository.loses_changes("", []), expected)
                self.assertIs(repository.loses_commits_without(["x"]), expected)
                self.assertIs(repository.has_stash(), expected)

    def test_a_git_that_does_not_finish_is_unknown(self):
        self.make_branch("feature/x", "second")
        self.commit("later")
        self.in_clone("push", "-q", "origin", "main")
        (self.clone / "first").write_text("changed")
        run = subprocess.run

        for slow in ("rev-parse", "status", "for-each-ref", "rev-list", "merge-tree"):

            def run_with_one_slow_command(command, **options):
                if slow in command:
                    raise subprocess.TimeoutExpired(command, 5)
                return run(command, **options)

            with self.subTest(slow=slow), mock.patch("subprocess.run", run_with_one_slow_command):
                if slow in ("rev-parse", "status"):
                    self.assertIs(self.repository.loses_changes("", []), None)
                if slow != "status":
                    self.assert_loses_commits(None, "feature/x")

    def test_a_name_that_no_program_can_get_is_unknown(self):
        for name in ("a\0b", "\ud800"):
            with self.subTest(name=ascii(name)):
                self.assertIs(self.repository.loses_changes(name, []), None)
                self.assertIs(self.repository.loses_changes("", [name]), None)
                self.assertFalse(self.repository.is_file(name))
                self.assertFalse(self.repository.is_folder(name))

    def test_commits_that_are_only_in_the_branch_are_lost(self):
        self.make_branch("feature/x", "second")

        self.assert_loses_commits(True, "feature/x")

    def test_commits_on_the_remote_are_not_lost(self):
        self.make_branch("feature/x", "second")
        self.in_clone("push", "-q", "origin", "feature/x")

        self.assert_loses_commits(False, "feature/x")

    def test_commits_in_a_tag_are_not_lost(self):
        self.make_branch("feature/x", "second")
        self.in_clone("tag", "saved", "feature/x")

        self.assert_loses_commits(False, "feature/x")

    def test_commits_in_another_branch_are_lost_only_if_it_goes_too(self):
        self.make_branch("feature/x", "second")
        self.in_clone("branch", "copy", "feature/x")

        self.assert_loses_commits(False, "feature/x")
        self.assert_loses_commits(True, "feature/x", "copy")

    @unittest.skipUnless(os.path.exists(__file__.upper()), "needs a disk that ignores the letter case")
    def test_a_branch_named_in_another_letter_case_is_not_its_own_copy(self):
        self.make_branch("feature/x", "second")

        self.assert_loses_commits(True, "Feature/X")

    def test_a_squash_merged_branch_is_not_lost_after_later_merges_change_the_same_lines(self):
        self.commit("notes", "end\n")
        self.make_branch("feature/x", "notes", content="x\nend\n")
        self.squash_merge("feature/x")
        self.commit("notes", "y\nx\nend\n")
        self.commit("notes", "y\nz\nend\n")
        self.in_clone("push", "-q", "origin", "main")

        self.assert_loses_commits(False, "feature/x")

    def test_a_commit_made_after_the_squash_merge_is_lost(self):
        self.make_branch("feature/x", "second")
        self.squash_merge("feature/x")
        self.in_clone("push", "-q", "origin", "main")
        self.in_clone("switch", "-q", "feature/x")
        self.commit("after")

        self.assert_loses_commits(True, "feature/x")

    def test_a_commit_that_undoes_part_of_the_squash_merge_is_lost(self):
        self.make_branch("feature/x", "second", "third")
        self.squash_merge("feature/x")
        self.in_clone("push", "-q", "origin", "main")
        self.in_clone("switch", "-q", "feature/x")
        self.in_clone("rm", "-q", "third")
        self.in_clone("commit", "-q", "-m", "undo")

        self.assert_loses_commits(True, "feature/x")

    def test_a_file_that_the_branch_added_and_removed_is_lost(self):
        self.make_branch("feature/x", "second")
        self.in_clone("switch", "-q", "feature/x")
        self.in_clone("rm", "-q", "second")
        self.in_clone("commit", "-q", "-m", "remove")
        self.in_clone("switch", "-q", "main")
        self.commit("earlier")
        self.in_clone("push", "-q", "origin", "main")
        self.assert_loses_commits(True, "feature/x")

        self.in_clone("switch", "-q", "feature/x")
        self.in_clone("merge", "-q", "--no-edit", "main")

        self.assert_loses_commits(True, "feature/x")

    def test_a_setting_that_shows_signatures_does_not_change_the_answer(self):
        self.make_branch("feature/x", "second")
        self.squash_merge("feature/x")
        self.in_clone("push", "-q", "origin", "main")
        self.in_clone("config", "log.showSignature", "true")

        self.assert_loses_commits(False, "feature/x")

    def test_a_branch_that_conflicts_with_the_remote_is_lost(self):
        self.make_branch("feature/x", "second")
        self.commit("second", "other\n")
        self.in_clone("push", "-q", "origin", "main")

        self.assert_loses_commits(True, "feature/x")

    def test_without_the_default_branch_of_the_remote_a_squash_merged_branch_is_lost(self):
        self.make_branch("feature/x", "second")
        self.squash_merge("feature/x")
        self.in_clone("push", "-q", "origin", "main")
        self.in_clone("remote", "set-head", "origin", "--delete")

        self.assert_loses_commits(True, "feature/x")

    def test_a_branch_that_does_not_exist_loses_nothing(self):
        self.assert_loses_commits(False, "missing")

    def test_the_folder_comes_from_the_command(self):
        (self.clone / "docs").mkdir()
        self.commit("docs/page")
        (self.clone / "docs/page").write_text("changed")
        repository_in = git_repository_in(str(self.tmp))

        with mock.patch.dict(os.environ, HOME=str(self.tmp)):
            for command in ("git -C clone restore .", "git -C clone restore docs", "git -C ~/clone restore ."):
                with self.subTest(command=command):
                    decision = check_local_work(command, repository_in)

                    self.assertEqual(decision.action if decision else None, "deny")
        self.assertIsNone(check_local_work("git restore .", repository_in))
        self.assertIsNone(check_local_work("git -C clone restore docs/page", repository_in))


if __name__ == "__main__":
    unittest.main()
