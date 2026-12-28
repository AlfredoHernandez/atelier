import unittest

import hooks_support  # noqa: F401
from atelier_hooks.publishing import check_publishing


class FakeRepository:
    def __init__(self, branches):
        self.branches = branches

    def is_branch(self, name):
        return name in self.branches

    def sends_elsewhere(self, destination):
        return True


class PublishingTests(unittest.TestCase):
    repository = FakeRepository(set())

    def check(self, command):
        return check_publishing(command, lambda directories: self.repository)

    def with_repository(self, branches=("feature/x",)):
        self.repository = FakeRepository(set(branches))

    def assert_asks(self, *commands):
        for command in commands:
            with self.subTest(command=command):
                decision = self.check(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "ask")

    def assert_allows(self, *commands):
        for command in commands:
            with self.subTest(command=command):
                self.assertIsNone(self.check(command))

    def assert_corrects(self, *commands, refspecs="feature/x:refs/heads/feature/x"):
        for command in commands:
            with self.subTest(command=command):
                decision = self.check(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "deny")
                self.assertIn("push -u origin {}`".format(refspecs), decision.reason)

    def assert_rejects(self, *commands):
        for command in commands:
            with self.subTest(command=command):
                decision = self.check(command)

                self.assertEqual(decision.action if decision else None, "deny")
                self.assertIn("Write the push in full", decision.reason)

    def test_asks_before_a_push_to_another_computer(self):
        self.assert_asks(
            "git push",
            "git push -u origin feature/x:refs/heads/feature/x",
            "git -C repositories/demo push origin feature/x:refs/heads/feature/x",
            "git push --follow-tags",
            "git push origin --delete feature/x",
            "git add -- a && git commit -m x && git push",
            'bash -c "git push"',
        )

    def test_asks_before_a_push_behind_a_command_that_runs_another(self):
        self.assert_asks(
            "nice git push origin main",
            "nice -n 10 git push origin main",
            "nice -10 git push origin main",
            "noglob git push origin main",
            "caffeinate git push origin main",
            "caffeinate -i -t 60 git push origin main",
            "builtin command git push origin main",
            "nice --adjustment 5 git push origin main",
            "env -u GIT_DIR git push origin main",
            "env --unset GIT_DIR git push origin main",
            "env -u GIT_DIR A=1 nice git push origin main",
        )

    def test_rejects_a_push_that_braces_spell(self):
        self.assert_rejects("git pu{sh,ll} origin main", "git p{ull,ush}")
        self.assert_allows("git add src/pu{sh,ll}.py", "mkdir pu{sh,ll}", "git {status,log}")

    def test_allows_creating_a_pr(self):
        self.assert_allows(
            "gh pr create --fill",
            "gh pr new",
            '(cd repositories/demo && gh pr create --title "$(cat /tmp/title)" --body-file /tmp/body)',
            "gh -R owner/name pr create",
            "gh pr --repo owner/name create",
            "gh --repo=owner/name pr create",
            "GH_TOKEN=x /opt/homebrew/bin/gh pr create",
            "sudo gh pr create",
            'echo "$(gh pr create --fill)"',
            "zsh -lc 'git status && gh pr create'",
        )

    def test_allows_pushing_a_task_branch_to_the_same_name_on_origin(self):
        self.with_repository(branches=["feature/x", "feat/v", "fix/y", "chore/z", "docs/w"])

        self.assert_allows(
            "git push -u origin feat/v:refs/heads/feat/v",
            "git push -u origin feature/x:refs/heads/feature/x",
            "git push --set-upstream origin fix/y:refs/heads/fix/y",
            "git -C repositories/demo push origin chore/z:refs/heads/chore/z",
            "git push origin refs/heads/docs/w:refs/heads/docs/w",
            "git push origin feature/x:refs/heads/feature/x fix/y:refs/heads/fix/y",
        )

    def test_corrects_a_task_branch_push_whose_destination_git_config_could_pick(self):
        self.with_repository()

        self.assert_corrects(
            "git push -u origin feature/x",
            "git push origin feature/x",
            "git push origin refs/heads/feature/x",
            "git push origin feature/x:feature/x",
        )

    def test_corrects_a_quiet_task_branch_push(self):
        self.with_repository()

        self.assert_corrects(
            "git push -q origin feature/x:refs/heads/feature/x",
            "git push --quiet -u origin feature/x",
        )

    def test_corrects_a_task_branch_push_with_redirected_output(self):
        self.with_repository()

        self.assert_corrects(
            "git push -u origin feature/x:refs/heads/feature/x 2>&1 | tail -2",
            "git push -u origin feature/x:refs/heads/feature/x 2>/dev/null",
            "git push -u origin feature/x:refs/heads/feature/x > /tmp/push.log",
        )

    def test_a_correction_keeps_a_hash_in_the_branch_name(self):
        self.with_repository()

        self.assert_corrects("git push origin fix/a#1", refspecs="fix/a#1:refs/heads/fix/a#1")

    def test_corrects_every_task_branch_of_a_push(self):
        self.with_repository(branches=["feature/x", "fix/y"])

        self.assert_corrects(
            "git push origin feature/x fix/y",
            "git push origin feature/x && git push origin fix/y",
            refspecs="feature/x:refs/heads/feature/x fix/y:refs/heads/fix/y",
        )

    def test_corrects_pushes_of_two_repositories_with_one_push_for_each(self):
        self.with_repository(branches=["feature/x", "fix/y"])

        same_branch = self.check("git -C /ios push origin feature/x && git -C /android push origin feature/x")
        other_branch = self.check("git -C /ios push origin feature/x && git -C /android push origin fix/y")

        self.assertEqual(same_branch.reason.count("push -u origin feature/x:refs/heads/feature/x`"), 2)
        self.assertIn("push -u origin feature/x:refs/heads/feature/x`", other_branch.reason)
        self.assertIn("push -u origin fix/y:refs/heads/fix/y`", other_branch.reason)

    def test_corrects_the_full_form_with_quotes_or_shell_characters_it_does_not_need(self):
        self.with_repository()

        self.assert_corrects(
            'git -C "/tmp/demo" push -u origin feature/x:refs/heads/feature/x',
            'git push -u origin "feature/x:refs/heads/feature/x"',
            "git push -u origin feature/x:refs/heads/feature/x;",
            "(git push -u origin feature/x:refs/heads/feature/x)",
        )

    def test_allows_the_full_form_with_a_line_break_after_it(self):
        self.with_repository()

        self.assert_allows("git push -u origin feature/x:refs/heads/feature/x\n")

    def test_does_not_allow_a_character_that_the_shell_keeps_in_the_refspec(self):
        self.with_repository()

        self.assertIsNotNone(self.check("git push -u origin feature/x:refs/heads/feature/x\r"))

    def test_a_correction_does_not_give_the_permission_of_the_user(self):
        self.with_repository()

        reason = self.check("git push -u origin feature/x 2>&1 | tail").reason

        self.assertNotIn("needs no permission", reason)
        self.assertIn("In a supervised session, only with the user's permission for this push", reason)
        self.assertIn("or in a `babysit` run that they asked for", reason)

    def test_a_correction_keeps_the_order_of_the_commands(self):
        self.with_repository()

        reason = self.check("git push -u origin feature/x && gh pr create --fill").reason

        self.assertIn("in the same order", reason)
        self.assertIn("stop if one fails", reason)

    def test_asks_when_a_task_branch_goes_with_a_ref_whose_name_is_a_number(self):
        self.with_repository()

        self.assert_asks("git push origin feature/x 2026", "git push origin feature/x 2026 && git status")

    def test_asks_when_a_push_that_needs_permission_runs_with_a_task_branch_push(self):
        self.with_repository(branches=["feature/x", "main"])

        self.assert_asks(
            "git push origin feature/x && git push origin main",
            "git push origin feature/x && git push origin v0.5.0",
            "git push origin feature/x && git push",
            "git push origin feature/x main",
            "git push origin feature/x && git push origin --delete feature/x",
            "git push origin feature/x > /tmp/log main",
            "git push origin feature/x 2>/dev/null --delete",
        )
        self.assert_rejects("git push origin feature/x $(git push origin main)")

    def test_asks_before_pushing_main_when_a_substitution_or_a_redirection_splits_the_command(self):
        self.with_repository(branches=["main"])

        self.assert_asks(
            "git -C $(pwd) push origin main",
            "git -C $(git rev-parse --show-toplevel) push origin main",
            "2>/dev/null git push origin main",
            "git 2>/dev/null push origin main",
        )
        self.assert_rejects('echo "$(git -C $(pwd) push origin main)"')

    def test_corrects_a_task_branch_push_after_a_commit_whose_message_has_an_apostrophe(self):
        self.with_repository()

        self.assert_corrects(
            "git commit -m \"$(cat <<'EOF'\nDon't block\nEOF\n)\" && git push -u origin feature/x 2>&1 | tail -3 && echo 'done'"
        )

    def test_corrects_a_task_branch_push_whose_folder_is_a_substitution(self):
        self.with_repository()

        self.assert_corrects("git -C $(pwd) push -u origin feature/x:refs/heads/feature/x")

    def test_asks_instead_of_correcting_the_full_form_again(self):
        self.with_repository()

        self.assert_asks(
            "git -C '/tmp/my projects/demo' push -u origin feature/x:refs/heads/feature/x",
            "git -C ~/demo push -u origin feature/x:refs/heads/feature/x",
            "git push -u origin feature/missing:refs/heads/feature/missing",
        )

    def test_corrects_a_task_branch_push_that_runs_with_other_commands(self):
        self.with_repository()

        self.assert_corrects(
            'bash -c "git push origin feature/x:refs/heads/feature/x"',
            "git add -- a && git commit -m x && git push -u origin feature/x:refs/heads/feature/x",
            "cd -P ../other && git push origin feature/x:refs/heads/feature/x",
            "pushd ../other && git push origin feature/x:refs/heads/feature/x",
            "{ cd ../other; } && git push origin feature/x:refs/heads/feature/x",
            "builtin cd ../other; git push origin feature/x:refs/heads/feature/x",
            "export GIT_DIR=../other/.git; git push origin feature/x:refs/heads/feature/x",
            "git config remote.origin.push x && git push origin feature/x:refs/heads/feature/x",
        )

    def test_rejects_a_refspec_that_the_shell_could_change(self):
        self.with_repository()

        self.assert_rejects(
            "git push origin feature/x:refs/heads/feature/x${IFS}main",
            "git push origin $(echo feature/x):refs/heads/feature/x",
            'git push origin "feature/$(date +%s)"',
        )

    def test_rejects_a_git_subcommand_that_is_a_variable(self):
        self.assert_rejects(
            "p=push; git $p origin main",
            "git `echo push` origin main",
            "p='push --delete'; git $p origin feature/x",
            "for c in fetch log; do git $c origin feature/x; done",
        )

    def test_asks_when_a_word_hides_more_of_the_command_from_the_hook(self):
        self.with_repository(branches=["feature/x", "feature/y"])

        self.assert_asks(
            "git push origin feature/x:refs/heads/feature/x#x main",
            "git push origin feature/x:refs/heads/feature/x#x +main",
            "git --attr-source HEAD push origin main",
            "git status # x\ngit push origin main",
            "git status#x; git push origin main",
            "echo '<<EOF'\ngit push origin main\nEOF",
            'echo "<<EOF"\ngit push origin main\nEOF',
        )
        self.assert_rejects("git push origin feature/{x,y}:refs/heads/feature/{x,y}", "git {push,origin} main")

    def test_a_push_option_is_not_a_dry_run(self):
        self.assert_asks("git push -on origin main", "git push -o n origin main")

    def test_asks_before_pushing_a_branch_that_is_not_a_task_branch(self):
        self.with_repository(branches=["main", "develop", "release/0.5.0", "gh-pages", "feature/x"])

        self.assert_asks(
            "git push origin main",
            "git push origin develop",
            "git push origin gh-pages",
            "git push -u origin release/0.5.0",
            "git push origin feature/x:refs/heads/feature/x main:refs/heads/main",
        )

    def test_asks_before_sending_a_task_branch_to_another_name(self):
        self.with_repository()

        self.assert_asks(
            "git push origin feature/x:main",
            "git push origin feature/x:heads/main",
            "git push origin feature/x:refs/heads/main",
            "git push origin feature/x:refs/tags/x",
            "git push origin :feature/x",
            "git push origin HEAD:feature/x",
        )

    def test_asks_before_pushing_what_is_not_a_local_branch(self):
        self.with_repository()

        self.assert_asks(
            "git push origin v0.5.0",
            "git push origin HEAD",
            "git push origin @",
            "git push origin 'feature/*'",
            "git push origin refs/tags/feature/x",
        )

    def test_asks_before_a_push_with_other_options_or_no_branch(self):
        self.with_repository()

        self.assert_asks(
            "git push",
            "git push origin",
            "git push --tags origin feature/x",
            "git push --all origin",
            "git push --mirror origin",
            "git push --follow-tags origin feature/x",
            "git push --no-verify origin feature/x",
            "git push -o ci.skip origin feature/x",
            "git push origin --delete feature/x",
            "git push origin +feature/x",
        )

    def test_asks_before_pushing_to_a_remote_other_than_origin(self):
        self.with_repository()

        self.assert_asks(
            "git push fork feature/x",
            "git push https://example.invalid/r.git feature/x",
            "git push ../other feature/x",
        )

    def test_asks_when_git_options_could_change_the_push(self):
        self.with_repository()

        self.assert_asks(
            "git -c push.followTags=true push origin feature/x",
            "git -c remote.origin.url=https://example.invalid/r.git push origin feature/x",
        )
        self.assert_rejects(
            "git --git-dir=../other/.git push origin feature/x", "git --work-tree ../other push origin feature/x"
        )

    def test_corrects_a_task_branch_push_with_something_before_git(self):
        self.with_repository()

        self.assert_corrects(
            "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=push.followTags GIT_CONFIG_VALUE_0=true git push origin feature/x",
            "GIT_DIR=../other/.git git push origin feature/x",
            "env git push origin feature/x",
            "sudo git push origin feature/x",
        )

    def test_corrects_a_task_branch_push_after_a_cd(self):
        self.with_repository()

        self.assert_corrects(
            "cd repositories/demo && git push origin feature/x",
            "(cd ../other) && git push origin feature/x",
            "true || cd ../other; git push origin feature/x",
        )

    def test_asks_even_for_a_dry_run_because_its_flag_can_be_a_value(self):
        self.assert_asks(
            "git push --dry-run",
            "git push -n origin x",
            "git push -o -n origin main",
            "git push origin main -- -n",
            "git push --push-option --dry-run origin main",
        )

    def test_allows_other_commands(self):
        self.assert_allows(
            "git status",
            "git fetch origin",
            "git stash push -m x",
            "gh pr view 3",
            "gh pr list --head create",
            "gh issue create",
            "gh label create x",
            "gh -R owner/name pr checks",
            "gh",
        )

    def test_ignores_text_that_only_mentions_a_command(self):
        self.assert_allows(
            'echo "git push"',
            "grep 'gh pr create' skills",
            'git commit -m "Ask before git push and gh pr create"',
            "git commit -F - <<'EOF'\nAsk before git push\n\ngh pr create too\nEOF",
            "ls # gh pr create",
        )

    def test_rejects_a_publishing_command_that_cannot_be_parsed(self):
        self.assert_rejects('git push origin "unclosed', 'git \\\n push origin "unclosed')

    def test_allows_other_commands_that_cannot_be_parsed(self):
        self.assert_allows('git status "unclosed', 'gh pr view "unclosed', 'gh pr create --title "unclosed')

    def test_explains_which_command_needs_permission(self):
        self.assertIn("'git push'", self.check("git push").reason)


if __name__ == "__main__":
    unittest.main()
