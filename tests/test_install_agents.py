import os
import subprocess
import unittest

from install_support import AGENTS, InstallFixture

QUESTION = "Install Atelier's agents for all your projects?"


class AskToInstallTests(InstallFixture):
    def test_asks_in_a_terminal_and_explains_where(self):
        result = self.setup_in_terminal("n\n")

        self.assertIn(QUESTION, result.stdout)
        self.assertIn("~/.claude/agents", result.stdout)

    def test_changes_nothing_in_the_home_folder_unless_the_answer_is_yes(self):
        for typed in ["\x04", "\n", "n\n", "maybe\n", "yess\n"]:
            with self.subTest(typed=typed):
                result = self.setup_in_terminal(typed)

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(list(self.home.iterdir()), [])
                self.assertFalse(self.record_path.exists())

    def test_installs_on_yes(self):
        for typed in ["y\n", "YES\n"]:
            with self.subTest(typed=typed):
                result = self.setup_in_terminal(typed)

                self.assertEqual(result.returncode, 0, result.stderr)
                for name in AGENTS:
                    self.assert_linked(name)
                self.setup_with("--uninstall-agents")

    def test_does_not_ask_when_every_agent_is_installed(self):
        self.install_agents()

        result = self.setup_in_terminal("n\n")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(QUESTION, result.stdout)

    def test_asks_again_for_a_new_agent(self):
        self.install_agents()
        self.add_agent("swift-docs")

        result = self.setup_in_terminal("y\n")

        self.assertIn(QUESTION, result.stdout)
        self.assert_linked("swift-docs")
        self.assertEqual(self.recorded(), AGENTS + ["swift-docs"])

    def test_without_a_terminal_it_does_not_ask_or_install(self):
        result = self.setup_with(answers="y\n")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(QUESTION, result.stdout)
        self.assertIn("./setup.sh --install-agents", result.stdout)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_without_a_terminal_it_does_not_wait_for_input(self):
        process = subprocess.Popen(
            [str(self.root / "setup.sh")],
            env=self.env,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.addCleanup(process.stdin.close)
        self.addCleanup(process.kill)

        self.assertEqual(process.wait(timeout=60), 0)


class InstallAgentsTests(InstallFixture):
    def test_links_every_agent_and_records_them(self):
        self.install_agents()

        for name in AGENTS:
            self.assert_linked(name)
        self.assertEqual(self.recorded(), AGENTS)

    def test_never_replaces_what_is_already_there(self):
        self.write_home_file("babysit")
        (self.home_agents / "code-review.md").symlink_to("elsewhere")

        result = self.setup_with("--install-agents")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.home_file("babysit").read_text(), "mine\n")
        self.assertEqual(os.readlink(self.home_file("code-review")), "elsewhere")
        for name in AGENTS:
            self.assertIn(name + ".md", result.stderr)
        self.assertFalse(self.record_path.exists())

    def test_does_not_write_into_atelier_when_the_home_folder_points_to_it(self):
        self.home_agents.parent.mkdir(parents=True)
        self.home_agents.symlink_to(self.root / "agents")

        result = self.setup_with("--install-agents")

        self.assertEqual(result.returncode, 0, result.stderr)
        for name in AGENTS:
            self.assertFalse((self.root / "agents" / (name + ".md")).is_symlink())

    def test_repairs_its_links_after_atelier_moved(self):
        self.install_agents()
        moved = self.tmp / "moved"
        self.root.rename(moved)
        self.root = moved

        self.install_agents()

        for name in AGENTS:
            self.assert_linked(name)

    def test_keeps_a_broken_link_that_it_did_not_create(self):
        self.home_agents.mkdir(parents=True)
        self.home_file("babysit").symlink_to("/nowhere/agents/babysit.md")

        self.setup_with("--install-agents")

        self.assertEqual(os.readlink(self.home_file("babysit")), "/nowhere/agents/babysit.md")

    def test_says_so_and_records_nothing_when_a_link_cannot_be_created(self):
        self.home_agents.parent.mkdir(parents=True)
        self.home_agents.symlink_to(self.tmp / "unmounted/agents")

        result = self.setup_with("--install-agents")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("Agent installed", result.stdout)
        self.assertIn("could not create ~/.claude/agents/babysit.md", result.stderr)
        self.assertFalse(self.record_path.exists())

    def test_ignores_files_whose_name_is_not_an_agent_name(self):
        for name in ["two words", "*", "My_Agent"]:
            self.add_agent(name)
        (self.tmp / "notes").write_text("a file in the folder setup runs from\n")

        self.install_agents()

        self.assertEqual(sorted(path.name for path in self.home_agents.iterdir()), ["babysit.md", "code-review.md"])
        self.assertEqual(self.recorded(), AGENTS)
        self.assertEqual(self.setup_with("--uninstall-agents").returncode, 0)

    def test_forgets_an_agent_that_is_gone_from_atelier_and_from_the_home_folder(self):
        self.install_agents()
        (self.root / "agents/babysit.md").unlink()
        self.home_file("babysit").unlink()

        self.install_agents()

        self.assertEqual(self.recorded(), ["code-review"])

    def test_keeps_a_users_broken_link_that_replaced_an_installed_one(self):
        for option in ["--install-agents", "--uninstall-agents"]:
            with self.subTest(option=option):
                self.install_agents()
                self.home_file("babysit").unlink()
                self.home_file("babysit").symlink_to("/old-dotfiles/agents/babysit.md")

                self.assertEqual(self.setup_with(option).returncode, 0)

                self.assertEqual(os.readlink(self.home_file("babysit")), "/old-dotfiles/agents/babysit.md")
                self.home_file("babysit").unlink()

    def test_refuses_a_record_that_is_not_valid(self):
        self.record_path.parent.mkdir(parents=True, exist_ok=True)
        self.record_path.write_text("not json")

        result = self.setup_with("--install-agents")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.record_path.read_text(), "not json")
        self.assertFalse(self.home_agents.exists())


class UninstallAgentsTests(InstallFixture):
    def uninstall(self):
        result = self.setup_with("--uninstall-agents")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def test_says_which_links_it_removed(self):
        self.install_agents()

        self.assertIn("Agent removed: ~/.claude/agents/babysit.md\n", self.uninstall().stdout)

    def test_removes_its_broken_links_after_atelier_moved(self):
        self.install_agents()
        moved = self.tmp / "moved"
        self.root.rename(moved)
        self.root = moved

        self.uninstall()

        self.assertEqual(list(self.home_agents.iterdir()), [])

    def test_removes_its_links_and_the_record(self):
        self.install_agents()

        self.uninstall()

        self.assertEqual(list(self.home_agents.iterdir()), [])
        self.assertFalse(self.record_path.exists())
        for name in AGENTS:
            self.assertTrue((self.root / "agents" / (name + ".md")).is_file())

    def test_removes_the_link_of_an_agent_that_atelier_no_longer_has(self):
        self.install_agents()
        (self.root / "agents/babysit.md").unlink()

        self.uninstall()

        self.assertFalse(self.home_file("babysit").is_symlink())

    def test_keeps_everything_that_does_not_point_to_atelier(self):
        self.install_agents()
        self.home_file("babysit").unlink()
        self.write_home_file("babysit")
        self.home_file("code-review").unlink()
        self.home_file("code-review").symlink_to("elsewhere")
        self.write_home_file("other")

        self.uninstall()

        self.assertEqual(self.home_file("babysit").read_text(), "mine\n")
        self.assertEqual(os.readlink(self.home_file("code-review")), "elsewhere")
        self.assertTrue(self.home_file("other").is_file())

    def test_does_nothing_else_when_nothing_is_installed(self):
        self.uninstall()

        self.assertEqual(list(self.home.iterdir()), [])
        self.assertFalse((self.root / "repositories").exists())


if __name__ == "__main__":
    unittest.main()
