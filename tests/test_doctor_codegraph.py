import unittest

from test_doctor import DoctorFixture


class DoctorCodegraphTests(DoctorFixture):
    def index(self, name):
        project = self.root / "repositories" / name
        (project / ".codegraph").mkdir()
        (project / ".codegraph/.gitignore").write_text("*\n!.gitignore\n")
        with open(project / ".git/info/exclude", "a") as exclude:
            exclude.write(".codegraph/\n")

    def test_says_codegraph_is_optional_when_it_is_not_installed(self):
        self.set_codegraph_installed(False)

        result = self.assert_healthy()

        self.assertIn("CodeGraph: not installed (optional)", result.stdout)

    def test_lists_indexed_projects(self):
        self.set_codegraph_installed(True)
        self.add_project(files={"AGENTS.md": "# Demo\n"})
        self.index("demo")

        result = self.assert_healthy()

        self.assertIn("CodeGraph: indexed: demo", result.stdout)
        self.assertNotIn("not indexed", result.stdout)

    def test_tells_how_to_index_a_project_without_an_index(self):
        self.set_codegraph_installed(True)
        self.add_project(files={"AGENTS.md": "# Demo\n"})

        result = self.assert_healthy()

        self.assertIn("CodeGraph: not indexed: demo; to index one: codegraph init repositories/<name>", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_skips_a_project_that_is_not_cloned(self):
        self.set_codegraph_installed(True)
        self.write_registry([{"name": "gone", "remote": "x", "path": "repositories/gone", "default_branch": "main"}])

        result = self.doctor()

        self.assertNotIn("gone", result.stdout)

    def test_lists_indexed_and_not_indexed_projects_together(self):
        self.set_codegraph_installed(True)
        for name in ["one", "two", "three"]:
            self.add_project_named(name)
        self.index("one")
        self.index("three")

        result = self.assert_healthy()

        self.assertIn("CodeGraph: indexed: one, three\n", result.stdout)
        self.assertIn("CodeGraph: not indexed: two;", result.stdout)

    def test_warns_when_an_index_is_not_ignored_by_git(self):
        self.set_codegraph_installed(True)
        self.add_project(files={"AGENTS.md": "# Demo\n"})
        (self.root / "repositories/demo/.git/info/exclude").write_text("")
        (self.root / "repositories/demo/.codegraph").mkdir()
        (self.root / "repositories/demo/.codegraph/.gitignore").write_text("*\n!.gitignore\n")

        result = self.assert_healthy()

        self.assertIn("demo: .codegraph/ is not ignored", result.stderr)

    def add_project_named(self, name):
        remote = self.make_remote(name, files={"AGENTS.md": "# Demo\n"})
        result = self.run_script("add-project.sh", remote)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
