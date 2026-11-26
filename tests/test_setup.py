import os
import unittest

from support import WorkspaceTestCase

LINKS = {
    ".claude/skills": "../skills",
    ".cursor/skills": "../skills",
    ".claude/rules/swift.md": "../../rules/swift.md",
    ".cursor/rules/swift.mdc": "../../rules/swift.md",
}


class SetupTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts", "setup.sh", "config/repositories.template.json")
        (self.root / "rules").mkdir()
        (self.root / "rules/swift.md").write_text("# Swift\n")
        (self.root / "skills").mkdir()

    def setup_workspace(self):
        return self.run_script("../setup.sh")

    def test_creates_the_local_folders_registry_and_links(self):
        result = self.setup_workspace()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.root / "repositories").is_dir())
        self.assertTrue((self.root / "memories/knowledge").is_dir())
        self.assertEqual(self.read_registry(), [])
        for link, target in LINKS.items():
            with self.subTest(link=link):
                self.assertEqual(os.readlink(self.root / link), target)

    def test_can_run_twice(self):
        self.setup_workspace()

        result = self.setup_workspace()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertFalse((self.root / "skills/skills").exists())

    def test_keeps_an_existing_registry(self):
        self.write_registry([{"name": "mine"}])

        self.setup_workspace()

        self.assertEqual(self.read_registry(), [{"name": "mine"}])

    def test_does_not_write_through_a_dangling_registry_symlink(self):
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        self.registry_path.symlink_to(self.tmp / "outside.json")

        self.setup_workspace()

        self.assertFalse((self.tmp / "outside.json").exists())

    def test_warns_and_keeps_files_that_are_in_the_way(self):
        (self.root / ".claude/skills").mkdir(parents=True)
        (self.root / ".cursor/rules").mkdir(parents=True)
        (self.root / ".cursor/rules/swift.mdc").write_text("mine")
        (self.root / ".cursor/skills").symlink_to("elsewhere")

        result = self.setup_workspace()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / ".claude/skills").is_symlink())
        self.assertEqual((self.root / ".cursor/rules/swift.mdc").read_text(), "mine")
        self.assertEqual(os.readlink(self.root / ".cursor/skills"), "elsewhere")
        for path in [".claude/skills", ".cursor/rules/swift.mdc", ".cursor/skills"]:
            self.assertIn(path, result.stderr)


if __name__ == "__main__":
    unittest.main()
