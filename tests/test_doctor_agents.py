import json
import unittest

import test_doctor
from support import REPO_ROOT

AGENT = """---
name: git-commit-messages
description: Writes commit messages
---

Body
"""


class DoctorAgentsTests(test_doctor.DoctorFixture):
    def define(self, content, file="git-commit-messages.md"):
        self.write("agents/" + file, content)

    def test_accepts_an_agent_of_a_known_role(self):
        self.define(AGENT)

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_accepts_the_agents_in_this_repository(self):
        self.install("agents")

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_this_repository_has_an_agent_for_every_role(self):
        roles = json.loads((REPO_ROOT / "config/roles.json").read_text())["roles"]

        agents = [path.stem for path in (REPO_ROOT / "agents").glob("*.md")]

        self.assertEqual(sorted(agents), sorted(roles))

    def test_reports_a_name_that_differs_from_the_file_name(self):
        self.define(AGENT.replace("name: git-commit-messages", "name: other"))

        self.assert_reports("'name' must match the file name")

    def test_reports_a_missing_description(self):
        self.define(AGENT.replace("description: Writes commit messages\n", ""))

        self.assert_reports("'description' is missing")

    def test_reports_an_agent_that_has_no_role(self):
        self.define(AGENT.replace("git-commit-messages", "unknown"), "unknown.md")

        self.assert_reports("agents/unknown.md: the file name must be a role from config/roles.json")

    def test_does_not_blame_the_agents_for_a_broken_role_catalog(self):
        self.define(AGENT)
        self.write("config/roles.json", "not json")

        result = self.doctor()

        self.assertIn("config/roles.json", result.stderr)
        self.assertNotIn("agents/", result.stderr)

    def test_reports_anything_else_in_the_agents_folder(self):
        for path in ["notes.txt", "mobile/git-commit-messages.md"]:
            with self.subTest(path=path):
                self.write("agents/" + path, AGENT)

                self.assert_reports("agents/" + path.split("/")[0])

                (self.root / "agents" / path).unlink()
                if "/" in path:
                    (self.root / "agents/mobile").rmdir()


if __name__ == "__main__":
    unittest.main()
