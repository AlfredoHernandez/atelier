import unittest

import hooks_support  # noqa: F401
from atelier_hooks.admin_merge import check_admin_merge


class AdminMergeTests(unittest.TestCase):
    def test_denies_a_merge_that_bypasses_branch_protection(self):
        for command in [
            "gh pr merge 12 --admin",
            "gh pr merge --squash --admin 12",
            "gh -R owner/repo pr merge 12 --admin",
            "cd repositories/demo && gh pr merge --admin",
            "bash -c 'gh pr merge 12 --admin'",
            "gh pr merge 12 --admin=true",
        ]:
            with self.subTest(command=command):
                decision = check_admin_merge(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "deny")
                self.assertIn("--admin", decision.reason)

    def test_allows_other_merges_and_commands(self):
        for command in [
            "gh pr merge 12 --squash",
            "gh pr view 12 --json state",
            "gh pr create --title admin --body-file body.md",
            "git merge --admin",
            "echo gh pr merge --admin",
            "gh pr merge 12 --squash -- --admin",
        ]:
            with self.subTest(command=command):
                self.assertIsNone(check_admin_merge(command))

    def test_a_variable_before_the_merge_does_not_hide_it(self):
        for command in [
            "gh pr $FLAGS merge 12 --admin",
            "gh $REPO_FLAG pr merge 12 --admin",
            'gh ${REPO:+-R "$REPO"} pr merge 12 --admin',
            "gh $(echo -R owner/repo) pr merge 12 --admin",
            "gh {-R,owner/repo} pr merge 12 --admin",
            "gh pr {-R,owner/repo} merge 12 --admin",
        ]:
            with self.subTest(command=command):
                decision = check_admin_merge(command)

                self.assertIsNotNone(decision)
                self.assertIn("--admin", decision.reason)

    def test_reads_the_option_written_as_an_ansi_c_quote(self):
        self.assertIn("--admin", check_admin_merge("gh pr merge 12 $'--admin'").reason)

    def test_denies_a_merge_with_a_word_that_could_be_the_option(self):
        for command in [
            'A=--admin; gh pr merge 12 "$A"',
            "gh pr merge 12 {--squash,--admin}",
            "gh pr merge 12 $FLAGS",
            "gh pr merge 12 --squash $(cat flags)",
            "gh pr merge 12 --squash --$MODE",
            'gh pr merge "$PR" --squash',
            "gh pr merge 12 -b -b $A",
            "gh pr merge 12 -sb text $A",
            "A=' --admin'; gh pr merge 12$A",
            "gh pr merge 12${A:+ --admin}",
            "gh pr -R owner/repo merge 12 $A",
        ]:
            with self.subTest(command=command):
                decision = check_admin_merge(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "deny")
                self.assertIn("literally", decision.reason)

    def test_allows_a_merge_with_a_variable_that_cannot_be_an_option(self):
        for command in [
            'gh pr merge 12 --squash --body "$(cat body.md)"',
            'gh pr merge 12 --squash --subject "$TITLE" -b "$BODY"',
            "gh pr merge 12 --squash --body=$BODY",
            'gh -R "$REPO" pr merge 12 --squash',
            'gh pr merge 12 --squash --repo "$REPO"',
            'gh pr merge 12 --squash -- "$BRANCH"',
            'gh pr view "$PR" --json state',
            "gh pr merge 12 --squash --body '{a,b}'",
            'gh pr list --label merge --search "$QUERY"',
            'gh pr create --base merge --title "$TITLE"',
            'gh pr merge 12 -sb "$BODY"',
            'gh pr merge 12 --squash --body --admin',
            'gh issue list --label pr --search merge "$QUERY"',
        ]:
            with self.subTest(command=command):
                self.assertIsNone(check_admin_merge(command))

    def test_denies_an_admin_merge_it_cannot_parse(self):
        decision = check_admin_merge("gh pr merge 12 --admin 'unclosed")

        self.assertEqual(decision.action, "deny")


if __name__ == "__main__":
    unittest.main()
