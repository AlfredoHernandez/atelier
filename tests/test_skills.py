import json
import re
import unittest

from support import REPO_ROOT

V1_SKILLS = ["start-task", "commit", "build", "test", "format", "finish-feature", "device"]


def skill_folders():
    return [folder for folder in (REPO_ROOT / "skills").iterdir() if folder.is_dir()]


def instruction_files():
    return [folder / "SKILL.md" for folder in skill_folders()] + list((REPO_ROOT / "rules").glob("*.md"))


def mentions(pattern):
    return [
        (path.relative_to(REPO_ROOT).as_posix(), name)
        for path in instruction_files()
        for name in re.findall(pattern, path.read_text())
    ]


class SkillTests(unittest.TestCase):
    def setUp(self):
        self.skills = [folder.name for folder in skill_folders()]
        self.roles = json.loads((REPO_ROOT / "config/roles.json").read_text())["roles"]

    def test_atelier_skills_carry_the_prefix_that_avoids_clashes_with_personal_skills(self):
        self.assertTrue(self.skills)
        self.assertEqual([name for name in self.skills if not name.startswith("atelier-")], [])

    def test_every_skill_of_the_first_version_exists(self):
        self.assertEqual([name for name in V1_SKILLS if f"atelier-{name}" not in self.skills], [])

    def test_every_mentioned_skill_exists(self):
        found = mentions(r"`(atelier-[a-z-]+)`")

        self.assertTrue(found)
        self.assertEqual([item for item in found if item[1] not in self.skills], [])

    def test_every_requested_role_is_in_the_catalog(self):
        found = mentions(r"`([a-z-]+)` role")

        self.assertTrue(found)
        self.assertEqual([item for item in found if item[1] not in self.roles], [])

    def test_skills_and_rules_ask_for_roles_instead_of_agents(self):
        self.assertEqual([item for item in mentions(r"`([a-z-]+)` agent") if item[1] in self.roles], [])


if __name__ == "__main__":
    unittest.main()
