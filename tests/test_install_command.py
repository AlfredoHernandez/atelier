import os
import unittest

from install_support import InstallFixture


class CommandFixture(InstallFixture):
    @property
    def command(self):
        return self.home / ".local/bin/atelier"

    @property
    def command_target(self):
        return str(self.root / "scripts/atelier.sh")

    def link_the_old_command(self):
        self.command.parent.mkdir(parents=True)
        self.command.symlink_to(self.root / "scripts/open.sh")

    def install_command(self):
        result = self.setup_with("--install-command")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def uninstall_command(self):
        result = self.setup_with("--uninstall-command")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result


class InstallCommandTests(CommandFixture):
    def test_plain_setup_does_not_install_it_but_says_how(self):
        result = self.setup_with()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.command.is_symlink())
        self.assertIn("./setup.sh --install-command", result.stdout)

    def test_creates_a_link_in_local_bin_and_can_run_twice(self):
        self.install_command()

        result = self.install_command()

        self.assertEqual(os.readlink(self.command), self.command_target)
        self.assertNotIn("warning: ~/.local/bin/atelier", result.stderr)

    def test_never_replaces_what_is_already_there(self):
        self.command.parent.mkdir(parents=True)
        self.command.write_text("mine\n")

        result = self.setup_with("--install-command")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.command.read_text(), "mine\n")
        self.assertIn("~/.local/bin/atelier already exists", result.stderr)

    def test_keeps_a_link_to_another_place(self):
        self.command.parent.mkdir(parents=True)
        self.command.symlink_to(self.tmp / "other")

        result = self.setup_with("--install-command")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(os.readlink(self.command), str(self.tmp / "other"))

    def test_warns_when_local_bin_is_not_in_the_path(self):
        result = self.install_command()

        self.assertIn("is not in your PATH", result.stderr)

    def test_does_not_warn_when_local_bin_is_in_the_path(self):
        self.env["PATH"] = os.pathsep.join([self.env["PATH"], str(self.command.parent)])

        result = self.install_command()

        self.assertNotIn("is not in your PATH", result.stderr)

    def test_uninstall_removes_the_link(self):
        self.install_command()

        self.uninstall_command()

        self.assertFalse(self.command.is_symlink())

    def test_uninstall_keeps_what_is_not_ours(self):
        self.command.parent.mkdir(parents=True)
        self.command.symlink_to(self.tmp / "other")

        result = self.uninstall_command()

        self.assertTrue(self.command.is_symlink())
        self.assertIn("not removing it", result.stderr)

    def test_plain_setup_moves_the_old_link_to_the_new_command(self):
        self.link_the_old_command()

        result = self.setup_with()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(os.readlink(self.command), self.command_target)
        self.assertIn("Command updated", result.stdout)

    def test_plain_setup_keeps_an_old_link_of_another_atelier(self):
        other = str(self.tmp / "other-atelier/scripts/open.sh")
        self.command.parent.mkdir(parents=True)
        self.command.symlink_to(other)

        result = self.setup_with()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(os.readlink(self.command), other)

    def test_install_moves_the_old_link_to_the_new_command(self):
        self.link_the_old_command()

        self.install_command()

        self.assertEqual(os.readlink(self.command), self.command_target)

    def test_uninstall_removes_the_old_link(self):
        self.link_the_old_command()

        self.uninstall_command()

        self.assertFalse(self.command.is_symlink())

    def test_uninstall_without_an_install_does_nothing(self):
        self.uninstall_command()

        self.assertEqual(list(self.home.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
