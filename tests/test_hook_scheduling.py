import unittest

import hooks_support  # noqa: F401
from atelier_hooks.scheduling import check_scheduled_prompt


class ScheduledPromptTests(unittest.TestCase):
    def test_rejects_a_scheduled_prompt_that_the_hooks_would_read_as_the_release_command(self):
        for prompt in ("release demo patch", "  Release demo 1.2.3.\n", "release demo v2.0.0"):
            with self.subTest(prompt=prompt):
                decision = check_scheduled_prompt(prompt)

                self.assertEqual(decision.action, "deny")
                self.assertIn("only the user", decision.reason)

    def test_rejects_a_scheduled_prompt_that_the_hooks_would_read_as_the_user_s_yes(self):
        for prompt in ("yes", "Sí.", " ok!\n", "dale"):
            with self.subTest(prompt=prompt):
                self.assertEqual(check_scheduled_prompt(prompt).action, "deny")

    def test_allows_other_scheduled_prompts(self):
        for prompt in ("", "check the deploy", "/babysit 12", "yes, check the release of demo", "<<autonomous-loop-dynamic>>"):
            with self.subTest(prompt=prompt):
                self.assertIsNone(check_scheduled_prompt(prompt))


if __name__ == "__main__":
    unittest.main()
