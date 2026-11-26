import json
import unittest

from install_support import InstallFixture

QUESTION = "Which one should open Atelier by default?"


class FavoriteFixture(InstallFixture):
    chooses_favorite = False

    @property
    def favorite_path(self):
        return self.root / "config/open.local.json"

    def favorite(self):
        return json.loads(self.favorite_path.read_text())["favorite"]


class FavoriteTests(FavoriteFixture):
    def test_saves_the_given_name_and_can_change_it(self):
        for name in ["cursor", "cursor-agent", "claude-desktop", "claude"]:
            with self.subTest(name=name):
                result = self.setup_with("--favorite", name)

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.favorite(), name)

    def test_rejects_an_unknown_name(self):
        result = self.setup_with("--favorite", "vim")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("usage:", result.stderr)
        self.assertFalse(self.favorite_path.exists())

    def test_without_a_name_it_asks_in_a_terminal(self):
        self.install_agents()
        self.setup_with("--favorite", "claude")

        result = self.setup_in_terminal("cursor\n", "--favorite")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(QUESTION, result.stdout)
        self.assertEqual(self.favorite(), "cursor")

    def test_without_a_name_or_a_terminal_it_fails(self):
        result = self.setup_with("--favorite", answers="cursor\n")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("./setup.sh --favorite <", result.stderr)
        self.assertFalse(self.favorite_path.exists())
        self.assertFalse((self.root / ".claude").exists())

    def test_rejects_extra_or_mixed_options(self):
        for arguments in [
            ["--favorite", "claude", "extra"],
            ["--favorite", "--install-command"],
            ["--choose", "--favorite"],
        ]:
            with self.subTest(arguments=arguments):
                result = self.setup_with(*arguments)

                self.assertNotEqual(result.returncode, 0)
                self.assertIn("usage:", result.stderr)
                self.assertFalse((self.root / ".claude").exists())

    def test_setup_asks_in_a_terminal_when_there_is_no_favorite(self):
        self.install_agents()

        result = self.setup_in_terminal("cursor-agent\n")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(QUESTION, result.stdout)
        self.assertEqual(self.favorite(), "cursor-agent")

    def test_an_empty_or_unknown_answer_saves_nothing(self):
        self.install_agents()
        for typed in ["\x04", "\n", "vim\n"]:
            with self.subTest(typed=typed):
                result = self.setup_in_terminal(typed)

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertFalse(self.favorite_path.exists())

    def test_setup_does_not_ask_again(self):
        self.install_agents()
        self.setup_with("--favorite", "cursor")

        result = self.setup_in_terminal("claude\n")

        self.assertNotIn(QUESTION, result.stdout)
        self.assertEqual(self.favorite(), "cursor")

    def test_setup_without_a_terminal_explains_how_to_choose(self):
        result = self.setup_with(answers="cursor\n")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("./setup.sh --favorite", result.stdout)
        self.assertFalse(self.favorite_path.exists())

    def test_does_not_write_through_a_symlink(self):
        self.favorite_path.parent.mkdir(exist_ok=True)
        self.favorite_path.symlink_to(self.tmp / "outside.json")

        self.setup_with("--favorite", "cursor")

        self.assertFalse((self.tmp / "outside.json").exists())
        self.assertEqual(self.favorite(), "cursor")


if __name__ == "__main__":
    unittest.main()
