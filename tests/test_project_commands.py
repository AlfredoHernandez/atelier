import re
import unittest

from support import REPO_ROOT

REQUIRED_FIELDS = ["Platform", "Build", "Fast tests", "Slow tests", "Format", "Tickets", "CI"]


def project_commands(agents_text):
    section = re.search(r"^## Project commands\n(.*?)(?=^## |\Z)", agents_text, re.DOTALL | re.MULTILINE)
    if not section:
        return {}
    return dict(re.findall(r"^- ([A-Za-z ]+): (.+)$", section.group(1), re.MULTILINE))


def ci_test_command(workflow_text):
    match = re.search(r"- name: Tests\n\s+run: (.+)", workflow_text)
    return match.group(1).strip() if match else None


class ProjectCommandsTests(unittest.TestCase):
    def setUp(self):
        self.commands = project_commands((REPO_ROOT / "AGENTS.md").read_text())

    def test_atelier_declares_every_command_that_a_clone_in_the_registry_needs(self):
        self.assertEqual([field for field in REQUIRED_FIELDS if field not in self.commands], [])

    def test_the_fast_tests_of_a_clone_are_the_tests_that_ci_runs(self):
        ci_command = ci_test_command((REPO_ROOT / ".github/workflows/ci.yml").read_text())

        self.assertIsNotNone(ci_command)
        self.assertEqual(self.commands.get("Fast tests"), f"`{ci_command}`")

    def test_reads_only_the_fields_of_the_project_commands_section(self):
        text = "## Project commands\n\n- Build: none\n- Fast tests: `make test`\n\n## Other\n\n- Format: `x`\n"

        self.assertEqual(project_commands(text), {"Build": "none", "Fast tests": "`make test`"})


if __name__ == "__main__":
    unittest.main()
