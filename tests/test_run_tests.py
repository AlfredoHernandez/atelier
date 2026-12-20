import unittest

from support import WorkspaceTestCase

SCRIPT = "run-tests.py"
PASSING = "import unittest\n\n\nclass {name}(unittest.TestCase):\n{tests}"
TEST = "    def test_{name}(self):\n        self.assertTrue({value})\n"


class RunTestsTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/" + SCRIPT)
        self.suite = self.tmp / "suite"
        self.suite.mkdir()

    def write_tests(self, module, **tests):
        body = "".join(TEST.format(name=name, value=value) for name, value in tests.items())
        (self.suite / f"test_{module}.py").write_text(PASSING.format(name=module.title(), tests=body))

    def run_tests(self, *args):
        return self.run_script(SCRIPT, "-s", str(self.suite), *args)

    def test_runs_every_test_of_every_file(self):
        self.write_tests("first", one=True, two=True, three=True)
        self.write_tests("second", four=True, five=True)

        result = self.run_tests("--jobs", "2")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Ran 5 tests", result.stdout)
        self.assertIn("OK", result.stdout)

    def test_fails_and_names_the_test_that_failed(self):
        self.write_tests("first", one=True, broken=False)
        self.write_tests("second", two=True)

        result = self.run_tests("--jobs", "2")

        self.assertEqual(result.returncode, 1)
        self.assertIn("test_broken", result.stderr)
        self.assertIn("FAILED", result.stdout)

    def test_fails_when_a_test_file_cannot_be_imported(self):
        self.write_tests("first", one=True)
        (self.suite / "test_broken.py").write_text("import a_module_that_does_not_exist\n")

        result = self.run_tests()

        self.assertEqual(result.returncode, 1)
        self.assertIn("a_module_that_does_not_exist", result.stderr)

    def test_fails_when_it_finds_no_tests(self):
        result = self.run_tests()

        self.assertEqual(result.returncode, 1)
        self.assertIn("Ran 0 tests", result.stdout)

    def test_runs_only_the_files_that_match_the_pattern(self):
        self.write_tests("first", one=True)
        self.write_tests("second", broken=False)

        result = self.run_tests("-p", "test_first.py")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Ran 1 test", result.stdout)

    def test_more_jobs_than_tests_still_runs_them_all(self):
        self.write_tests("first", one=True)

        result = self.run_tests("--jobs", "8")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Ran 1 test", result.stdout)

    def test_fails_when_a_job_stops_before_running_its_tests(self):
        self.write_tests("first", one=True)
        (self.suite / "test_exits.py").write_text(
            "import os\nimport unittest\n\n\n"
            "class Exits(unittest.TestCase):\n    def test_exits(self):\n        os._exit(0)\n"
        )

        result = self.run_tests("--jobs", "2")

        self.assertEqual(result.returncode, 1)
        self.assertIn("FAILED", result.stdout)
        self.assertIn("test_exits", result.stderr)

    def test_refuses_a_number_of_jobs_below_one(self):
        self.write_tests("first", one=True)

        for jobs in ("0", "-1"):
            result = self.run_tests("--jobs", jobs)

            self.assertEqual(result.returncode, 2, jobs)
            self.assertIn("--jobs", result.stderr)

    def test_runs_only_the_tests_that_are_named(self):
        self.write_tests("first", one=True, two=True)
        self.write_tests("second", three=True, broken=False)

        result = self.run_tests("test_first", "test_second.Second.test_three")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Ran 3 tests", result.stdout)

    def test_the_processes_that_tests_start_do_not_get_the_tests_folder_in_their_path(self):
        (self.suite / "test_environment.py").write_text(
            "import os\nimport unittest\n\n\n"
            "class Environment(unittest.TestCase):\n    def test_python_path(self):\n"
            "        self.assertNotIn('suite', os.environ.get('PYTHONPATH', ''))\n"
        )

        result = self.run_tests()

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_tests_can_import_helpers_next_to_them(self):
        (self.suite / "helper.py").write_text("VALUE = True\n")
        (self.suite / "test_uses_helper.py").write_text(
            "import unittest\n\nfrom helper import VALUE\n\n\n"
            "class UsesHelper(unittest.TestCase):\n    def test_it(self):\n        self.assertTrue(VALUE)\n"
        )

        result = self.run_tests()

        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
