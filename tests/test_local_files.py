import subprocess
import unittest

from support import WorkspaceTestCase

LOCAL_FILES = [
    "config/rules.local.md",
    "config/roles.local.json",
    "config/roles.local.json.a1b2c3",
    "config/repositories.local.json",
    "config/installed-agents.local.json",
    "config/installed-agents.local.json.AbC123",
    "config/open.local.json",
    "config/open.local.json.Xy12Z9",
    "config/swift.local.swiftformat",
]
SHARED_FILES = [
    "config/roles.json",
    "config/repositories.template.json",
    "config/swift/.swiftformat",
    "config/swift/.swift-version",
    "AGENTS.md",
]


class LocalFilesTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install(".gitignore")
        self.git("init", "-q", str(self.root))

    def is_ignored(self, path):
        command = ["git", "-C", str(self.root), "check-ignore", "-q", path]
        return subprocess.run(command, env=self.env).returncode == 0

    def test_git_ignores_the_users_local_files(self):
        for path in LOCAL_FILES:
            with self.subTest(path=path):
                self.assertTrue(self.is_ignored(path))

    def test_git_keeps_the_shared_files(self):
        for path in SHARED_FILES:
            with self.subTest(path=path):
                self.assertFalse(self.is_ignored(path))


if __name__ == "__main__":
    unittest.main()
