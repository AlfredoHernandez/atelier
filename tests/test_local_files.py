import subprocess
import unittest

from support import WorkspaceTestCase

LOCAL_FILES = [
    "config/rules.local.md",
    "config/roles.local.json",
    "config/roles.local.json.a1b2c3",
    "config/repositories.local.json",
]


class LocalFilesTests(WorkspaceTestCase):
    def test_git_ignores_the_users_local_files(self):
        self.install(".gitignore")
        self.git("init", "-q", str(self.root))

        for path in LOCAL_FILES:
            with self.subTest(path=path):
                result = subprocess.run(
                    ["git", "-C", str(self.root), "check-ignore", "-q", path], env=self.env
                )

                self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
