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

    def test_denies_an_admin_merge_it_cannot_parse(self):
        decision = check_admin_merge("gh pr merge 12 --admin 'unclosed")

        self.assertEqual(decision.action, "deny")


if __name__ == "__main__":
    unittest.main()
