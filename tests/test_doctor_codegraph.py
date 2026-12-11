import unittest

from test_doctor import DoctorFixture


class DoctorCodegraphTests(DoctorFixture):
    def index(self, name):
        (self.root / "repositories" / name / ".codegraph").mkdir()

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

        self.assertNotIn("CodeGraph: not indexed: gone", result.stdout)


if __name__ == "__main__":
    unittest.main()
