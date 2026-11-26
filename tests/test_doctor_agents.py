import unittest

import test_doctor

AGENT = """---
name: atelier-commit-message
description: Writes commit messages
---

Body
"""


class DoctorAgentsTests(test_doctor.DoctorFixture):
    def define(self, content, file="atelier-commit-message.md"):
        self.write("agents/" + file, content)

    def test_accepts_an_agent_of_a_known_role(self):
        self.define(AGENT)

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_accepts_the_agents_in_this_repository(self):
        self.install("agents")

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_reports_a_name_that_differs_from_the_file_name(self):
        self.define(AGENT.replace("name: atelier-commit-message", "name: other"))

        self.assert_reports("'name' must match the file name")

    def test_reports_a_missing_description(self):
        self.define(AGENT.replace("description: Writes commit messages\n", ""))

        self.assert_reports("'description' is missing")

    def test_reports_an_agent_that_is_not_the_default_of_a_role(self):
        for name in ["commit-message", "atelier-unknown"]:
            with self.subTest(name=name):
                self.define(AGENT.replace("atelier-commit-message", name), name + ".md")

                self.assert_reports("agents/" + name + ".md: the file name must be atelier-<role>")

                (self.root / "agents" / (name + ".md")).unlink()

    def test_reports_memory_kept_in_the_home_folder(self):
        self.define(AGENT.replace("description:", "memory: user\ndescription:"))

        self.assert_reports("memory")

    def test_accepts_memory_kept_in_the_project(self):
        self.define(AGENT.replace("description:", "memory: local\ndescription:"))

        self.assert_healthy()

    def test_reports_anything_else_in_the_agents_folder(self):
        for path in ["notes.txt", "mobile/atelier-commit-message.md"]:
            with self.subTest(path=path):
                self.write("agents/" + path, AGENT)

                self.assert_reports("agents/" + path.split("/")[0])

                (self.root / "agents" / path).unlink()
                if "/" in path:
                    (self.root / "agents/mobile").rmdir()


if __name__ == "__main__":
    unittest.main()
