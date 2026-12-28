import unittest

import hooks_support  # noqa: F401
from atelier_hooks.skipped_hooks import check_skipped_hooks


class SkippedHooksTests(unittest.TestCase):
    def test_denies_a_commit_or_a_push_that_skips_the_project_hooks(self):
        for command in [
            "git commit --no-verify -m 'Fix the list'",
            "git commit -n -m 'Fix the list'",
            "git commit -nm 'Fix the list'",
            "git commit -anm 'Fix the list'",
            "git commit -m 'Fix the list' -n",
            "git commit --no-veri -m 'Fix the list'",
            "git commit --amend --no-edit -n",
            "git -C repositories/demo commit -n -m 'Fix the list'",
            "git -c user.name=x commit -n -m 'Fix the list'",
            "cd repositories/demo && git commit -n -m 'Fix the list'",
            "sudo git commit -n -m 'Fix the list'",
            "bash -c 'git commit -n -m x'",
            "git add -- a.txt && git commit -qn -m 'Fix the list'",
            "git push --no-verify origin feature/x",
            "git -C repositories/demo push -u --no-verify origin feature/x:refs/heads/feature/x",
            "git commit $'--no-verify' -m x",
        ]:
            with self.subTest(command=command):
                decision = check_skipped_hooks(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "deny")
                self.assertIn("Fix what the hook reports", decision.reason)

    def test_allows_commits_and_pushes_that_run_the_hooks(self):
        for command in [
            "git commit -m 'Fix the list'",
            "git commit -m 'use -n'",
            "git commit -m -n",
            "git commit -am 'never pass --no-verify'",
            "git commit --message '-n' --author 'n <n@example.com>'",
            "git commit -F -n",
            "git commit -uno -m 'Fix the list'",
            "git commit -Snoah -m 'Fix the list'",
            "git commit --no-edit --amend",
            "git commit -m 'Fix the list' -- -n",
            "git push -n origin feature/x",
            "git push --dry-run origin feature/x",
            "git push -o --no-verify origin feature/x",
            "git clean -n",
            "git log -n 3",
            "echo git commit --no-verify",
            "grep -rn -- --no-verify docs",
        ]:
            with self.subTest(command=command):
                self.assertIsNone(check_skipped_hooks(command))

    def test_denies_a_commit_whose_option_is_in_a_variable_of_the_same_command(self):
        for command in [
            "F=-n; git commit $F -m x",
            'FLAGS="--no-verify"; git commit $FLAGS -m x',
            "git commit ${SKIP:---no-verify} -m x",
            "F=--no-verify; git push $F origin feature/x",
        ]:
            with self.subTest(command=command):
                decision = check_skipped_hooks(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "deny")
                self.assertIn("literally", decision.reason)

    def test_allows_a_commit_with_a_variable_that_the_command_does_not_set_to_an_option(self):
        for command in [
            'git commit -m "$MESSAGE"',
            'git commit -F "$FILE"',
            'TITLE="-n is wrong"; git commit -m "$TITLE"',
            'git push -u origin "$BRANCH"',
        ]:
            with self.subTest(command=command):
                self.assertIsNone(check_skipped_hooks(command))

    def test_denies_a_skipped_hook_in_a_command_that_it_cannot_parse(self):
        for command in [
            "git commit --no-verify -m 'unclosed",
            "git commit -n -m 'unclosed",
            "git push --no-verify origin 'unclosed",
            "git commit {-n,-q} -m x",
        ]:
            with self.subTest(command=command):
                decision = check_skipped_hooks(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "deny")

    def test_a_commit_hidden_by_braces_gets_the_answer_about_literal_options(self):
        for command in [
            "git commit {-n,-q} -m x",
            "git commit src/{a,b}.py -m 'Drop the -n flag'",
            "git push {--no-verify,-q} origin feature/x",
        ]:
            with self.subTest(command=command):
                decision = check_skipped_hooks(command)

                self.assertEqual(decision.action, "deny")
                self.assertIn("literally", decision.reason)
                self.assertNotIn("--no-verify", decision.reason)

    def test_allows_a_commit_hidden_by_braces_with_no_word_that_could_skip_the_hooks(self):
        for command in [
            "git commit src/{a,b}.py -m x",
            "git commit src/{a,b}.py -uno -m x",
            "git commit src/{a,b}.py -Snoah -m x",
            "git push origin feature/{a,b} -n",
        ]:
            with self.subTest(command=command):
                self.assertIsNone(check_skipped_hooks(command))

    def test_reads_a_long_command_that_it_cannot_parse(self):
        many_commits = "echo '" + "git commit " * 2000

        self.assertIsNone(check_skipped_hooks(many_commits))
        self.assertEqual(check_skipped_hooks(many_commits + "-n").action, "deny")
        self.assertEqual(check_skipped_hooks(many_commits + "; git push --no-verify").action, "deny")

    def test_allows_a_command_that_it_cannot_parse_and_that_skips_no_hook(self):
        for command in [
            "git commit -m 'unclosed",
            "git push -n origin 'unclosed",
            "echo 'unclosed --no-verify",
        ]:
            with self.subTest(command=command):
                self.assertIsNone(check_skipped_hooks(command))


if __name__ == "__main__":
    unittest.main()
