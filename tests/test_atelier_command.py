import subprocess
import unittest

from support import WorkspaceTestCase

SUBCOMMANDS = {
    "open": "scripts/open.sh",
    "add-project": "scripts/add-project.sh",
    "update": "update.sh",
    "doctor": "scripts/doctor.sh",
    "setup": "setup.sh",
    "friction": "scripts/friction-report.py",
    "backup": "scripts/backup.py",
    "check-project": "scripts/check-project-commands.py",
}


class AtelierCommandTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/atelier.sh", "scripts/lib.sh", "scripts/favorite.sh")
        self.calls = self.tmp / "calls"
        for target in SUBCOMMANDS.values():
            self.add_fake(target)

    def add_fake(self, relative):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            '#!/bin/sh\n{ printf "%s|%s|" "' + relative + '" "$(pwd -P)"; '
            'for argument; do printf "[%s]" "$argument"; done; echo; } >>"' + str(self.calls) + '"\n'
        )
        path.chmod(0o755)

    def called(self):
        return self.calls.read_text().splitlines() if self.calls.exists() else []

    def run_atelier(self, *arguments):
        return self.run_script("atelier.sh", *arguments)

    def test_each_subcommand_runs_its_script_with_the_rest_of_the_arguments(self):
        for subcommand, target in SUBCOMMANDS.items():
            with self.subTest(subcommand=subcommand):
                self.calls.unlink(missing_ok=True)

                result = self.run_atelier(subcommand, "one", "two words")

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.called(), ["|".join([target, str(self.tmp), "[one][two words]"])])

    def test_without_arguments_it_opens_the_favorite(self):
        result = self.run_atelier()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.called(), ["|".join(["scripts/open.sh", str(self.tmp), ""])])

    def test_an_opener_name_still_opens_that_tool(self):
        for opener in ["claude", "claude-desktop", "cursor", "cursor-agent"]:
            with self.subTest(opener=opener):
                self.calls.unlink(missing_ok=True)

                result = self.run_atelier(opener)

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.called(), ["|".join(["scripts/open.sh", str(self.tmp), "[" + opener + "]"])])

    def test_help_lists_the_subcommands_and_runs_nothing(self):
        for flag in ["help", "-h", "--help"]:
            with self.subTest(flag=flag):
                result = self.run_atelier(flag)

                self.assertEqual(result.returncode, 0, result.stderr)
                for subcommand in SUBCOMMANDS:
                    self.assertIn(subcommand, result.stdout)
                self.assertEqual(self.called(), [])

    def test_an_unknown_subcommand_fails_with_the_usage(self):
        result = self.run_atelier("deploy")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unknown command 'deploy'", result.stderr)
        self.assertIn("usage:", result.stderr)
        self.assertEqual(self.called(), [])

    def test_works_through_links_from_another_folder(self):
        first = self.tmp / "first"
        first.symlink_to(self.root / "scripts/atelier.sh")
        relative = self.tmp / "links" / "atelier"
        relative.parent.mkdir()
        relative.symlink_to("../first")

        result = subprocess.run(
            [str(relative), "doctor"], cwd=str(self.home), env=self.env, capture_output=True, text=True
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.called(), ["|".join(["scripts/doctor.sh", str(self.home), ""])])


if __name__ == "__main__":
    unittest.main()
