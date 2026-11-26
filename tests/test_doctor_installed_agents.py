import json
import unittest

import test_doctor

AGENT = "---\nname: babysit\ndescription: Test\n---\n"


class DoctorInstalledAgentsTests(test_doctor.DoctorFixture):
    def setUp(self):
        super().setUp()
        self.write("agents/babysit.md", AGENT)
        result = self.run_script("../setup.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.link = self.home / ".claude/agents/babysit.md"

    def install_agents(self):
        record = {"root": str(self.root), "agents": ["babysit"]}
        self.write("config/installed-agents.local.json", json.dumps(record))
        self.link.parent.mkdir(parents=True)
        self.link.symlink_to(self.root / "agents/babysit.md")

    def test_says_nothing_about_the_home_folder_when_nothing_was_installed(self):
        self.link.parent.mkdir(parents=True)
        self.link.write_text("mine")

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_accepts_the_installed_links(self):
        self.install_agents()

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_reports_a_copy_where_a_link_was_installed(self):
        self.install_agents()
        self.link.unlink()
        self.link.write_text(AGENT)

        self.assert_reports("babysit.md is a copy")

    def test_reports_an_installed_link_that_is_missing(self):
        self.install_agents()
        self.link.unlink()

        self.assert_reports("babysit.md is missing")

    def test_reports_a_link_that_points_somewhere_else(self):
        self.install_agents()
        self.link.unlink()
        self.link.symlink_to("/nowhere/babysit.md")

        self.assert_reports("babysit.md does not point to this Atelier")

    def test_reports_a_link_to_an_agent_that_atelier_no_longer_has(self):
        self.install_agents()
        (self.root / "agents/babysit.md").unlink()

        self.assert_reports("babysit.md is a broken link")

    def test_reports_a_record_that_is_not_valid(self):
        cases = [
            "not json",
            '{"root": "/a", "agents": ["../escape"]}',
            '{"root": "/a", "agents": "babysit"}',
            '{"agents": ["babysit"]}',
        ]
        for content in cases:
            with self.subTest(content=content):
                self.write("config/installed-agents.local.json", content)

                self.assert_reports("installed-agents.local.json is not valid")


if __name__ == "__main__":
    unittest.main()
