import unittest

from support import REPO_ROOT


class SkillNameTests(unittest.TestCase):
    def test_atelier_skills_carry_the_prefix_that_avoids_clashes_with_personal_skills(self):
        names = [folder.name for folder in (REPO_ROOT / "skills").iterdir() if folder.is_dir()]

        self.assertTrue(names)
        self.assertEqual([name for name in names if not name.startswith("atelier-")], [])


if __name__ == "__main__":
    unittest.main()
