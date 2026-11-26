import json
import unittest

import test_doctor


class DoctorRolesTests(test_doctor.DoctorFixture):
    def choose(self, roles):
        self.write("config/roles.local.json", json.dumps({"roles": roles}))

    def define(self, path, content):
        target = self.home / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def assert_warns(self, text):
        self.assertIn(text, self.assert_healthy().stderr)

    def assert_silent(self):
        self.assertEqual(self.assert_healthy().stderr, "")

    def test_says_nothing_about_a_replacement_equal_to_the_default(self):
        self.choose({"code-review": "atelier-code-review"})

        self.assert_silent()

    def test_finds_an_agent_by_its_name_in_the_home_folders(self):
        for folder in [".claude/agents", ".cursor/agents/mobile"]:
            with self.subTest(folder=folder):
                self.define(folder + "/other-file.md", '---\nname: "my-reviewer"\n---\n')
                self.choose({"code-review": "my-reviewer"})

                self.assert_silent()

                (self.home / folder / "other-file.md").unlink()

    def test_finds_an_agent_without_a_name_by_its_file_name(self):
        self.define(".cursor/agents/my-reviewer.md", "---\ndescription: Reviews\n---\n")
        self.choose({"code-review": "my-reviewer"})

        self.assert_silent()

    def test_finds_an_agent_whose_name_line_has_extra_spaces_or_windows_line_ends(self):
        for content in ["---\nname: my-reviewer  \n---\n", "---\r\nname: my-reviewer\r\n---\r\n"]:
            with self.subTest(content=content):
                self.define(".claude/agents/other-file.md", content)
                self.choose({"code-review": "my-reviewer"})

                self.assert_silent()

    def test_finds_an_agent_inside_atelier(self):
        self.write("agents/atelier-swift-docs.md", "---\nname: atelier-swift-docs\ndescription: Docs\n---\n")
        self.choose({"code-review": "atelier-swift-docs"})

        self.assert_silent()

    def test_finds_a_skill_in_the_home_folders(self):
        for folder in [".claude/skills", ".cursor/skills", ".agents/skills"]:
            with self.subTest(folder=folder):
                self.define(folder + "/my-review/SKILL.md", "---\nname: my-review\n---\n")
                self.choose({"code-review": "my-review"})

                self.assert_silent()

                (self.home / folder / "my-review/SKILL.md").unlink()

    def test_finds_a_skill_in_a_linked_folder(self):
        self.define("elsewhere/my-review/SKILL.md", "---\nname: my-review\n---\n")
        (self.home / ".claude/skills").mkdir(parents=True)
        (self.home / ".claude/skills/my-review").symlink_to(self.home / "elsewhere/my-review")
        self.choose({"code-review": "my-review"})

        self.assert_silent()

    def test_warns_when_a_replacement_cannot_be_found(self):
        self.define(".claude/agents/notes.md", "my-reviewer is not an agent here\n")
        self.choose({"code-review": "my-reviewer"})

        self.assert_warns("my-reviewer")

    def test_does_not_count_a_file_without_frontmatter_as_an_agent(self):
        self.define(".claude/agents/my-reviewer.md", "# Notes\n")
        self.choose({"code-review": "my-reviewer"})

        self.assert_warns("my-reviewer")

    def test_warns_about_an_unknown_role(self):
        self.choose({"kotin-testing": "atelier-kotin-testing"})

        self.assert_warns("kotin-testing")

    def test_reports_a_roles_file_that_is_not_valid(self):
        invalid = [
            "not json",
            "[]",
            "{}",
            '{"roles": []}',
            '{"roles": {"code-review": 1}}',
            '{"roles": {"code-review": ""}}',
            '{"roles": {"code-review": "two\\nlines"}}',
            '{"roles": {}} {"roles": {}}',
        ]
        for content in invalid:
            with self.subTest(content=content):
                self.write("config/roles.local.json", content)

                self.assert_reports("roles.local.json")

    def test_reports_a_roles_file_that_is_a_broken_link(self):
        (self.root / "config/roles.local.json").symlink_to(self.tmp / "missing.json")

        self.assert_reports("roles.local.json")

    def test_reports_a_role_catalog_with_bad_or_repeated_names(self):
        for roles in [["two words"], ["*"], ["code-review", "code-review"]]:
            with self.subTest(roles=roles):
                self.write("config/roles.json", json.dumps({"roles": roles}))

                self.assert_reports("config/roles.json")

    def test_reports_a_missing_role_catalog(self):
        (self.root / "config/roles.json").unlink()

        self.assert_reports("config/roles.json")


if __name__ == "__main__":
    unittest.main()
