import re
import unittest

from support import REPO_ROOT

REQUIRED_FIELDS = ["Platform", "Build", "Fast tests", "Slow tests", "Format", "Tickets", "CI"]


def project_commands(agents_text):
    section = re.search(r"^## Project commands\n(.*?)(?=^## |\Z)", agents_text, re.DOTALL | re.MULTILINE)
    if not section:
        return {}
    return dict(re.findall(r"^- ([A-Za-z ]+): (.+)$", section.group(1), re.MULTILINE))


def ci_command(step, workflow_text):
    match = re.search(rf"- name: {step}\n\s+run: (.+)", workflow_text)
    return match.group(1).strip() if match else None


class ProjectCommandsTests(unittest.TestCase):
    def setUp(self):
        self.commands = project_commands((REPO_ROOT / "AGENTS.md").read_text())

    def test_atelier_declares_every_command_that_a_clone_in_the_registry_needs(self):
        self.assertEqual([field for field in REQUIRED_FIELDS if field not in self.commands], [])

    def test_atelier_says_where_its_new_tickets_go(self):
        tracker, _, place = self.commands["Tickets"].partition(", ")

        self.assertNotEqual(tracker, "none")
        self.assertTrue(place.startswith("project "), self.commands["Tickets"])

    def test_reads_an_optional_line_with_a_yes_or_no_value(self):
        text = "## Project commands\n\n- Tickets: plane, project ABC\n- Ticket review: no\n"

        self.assertEqual(project_commands(text), {"Tickets": "plane, project ABC", "Ticket review": "no"})

    def test_ci_runs_the_fast_tests_and_the_checks_of_a_clone(self):
        workflow = (REPO_ROOT / ".github/workflows/ci.yml").read_text()

        for field, step in {"Fast tests": "Tests", "Checks": "Markdown links"}.items():
            with self.subTest(field):
                self.assertEqual(self.commands.get(field), f"`{ci_command(step, workflow)}`")

    def test_reads_only_the_fields_of_the_project_commands_section(self):
        text = "## Project commands\n\n- Build: none\n- Fast tests: `make test`\n\n## Other\n\n- Format: `x`\n"

        self.assertEqual(project_commands(text), {"Build": "none", "Fast tests": "`make test`"})


if __name__ == "__main__":
    unittest.main()
