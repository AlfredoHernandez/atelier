import unittest

from support import WorkspaceTestCase

SCRIPT = "check-debug-leftovers.py"


class CheckDebugLeftoversTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/" + SCRIPT, "scripts/branch_diff.py")
        self.project = self.tmp / "project"
        self.git("init", "-q", "-b", "main", str(self.project))

    def commit(self, files):
        for path, lines in files.items():
            target = self.project / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("".join(line + "\n" for line in lines))
            self.git("-C", str(self.project), "add", path)
        self.git("-C", str(self.project), "commit", "-q", "-m", "Change")

    def check_added(self, path, *lines, before=()):
        self.commit({"README.md": ["demo"], path: list(before)})
        self.git("-C", str(self.project), "switch", "-q", "-c", "task")
        self.commit({path: [*before, *lines]})
        return self.run_script(SCRIPT, str(self.project), "main")

    def assert_finding(self, result, line):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(result.stdout.splitlines(), [line])

    def assert_clean(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_reports_a_print_added_to_swift_code(self):
        result = self.check_added("App/Button.swift", '    print("tapped")')

        self.assert_finding(result, 'App/Button.swift:1: debug print: print("tapped")')

    def test_reports_a_debug_log_added_to_kotlin_code(self):
        result = self.check_added("app/src/main/java/A.kt", 'Log.d(TAG, "here")')

        self.assert_finding(result, 'app/src/main/java/A.kt:1: debug log: Log.d(TAG, "here")')

    def test_reports_a_view_that_prints_its_changes(self):
        result = self.check_added("App/View.swift", "let _ = Self._printChanges()")

        self.assert_finding(result, "App/View.swift:1: debug print: let _ = Self._printChanges()")

    def test_reports_every_form_of_debug_output_with_its_line(self):
        prints = [
            "println(a)", "debugPrint(a)", "dump(a)", 'NSLog("a")', "System.out.println(a);", "System.err.print(a);",
            "error.printStackTrace()", "Self._logChanges()",
        ]
        logs = ['Log.v(TAG, "a")', 'Timber.d("a")', 'Timber.v("a")']

        result = self.check_added("app/src/main/java/A.java", *prints, *logs, before=["class A {"])

        self.assertEqual(
            result.stdout.splitlines(),
            [
                f"app/src/main/java/A.java:{number}: {'debug print' if line in prints else 'debug log'}: {line}"
                for number, line in enumerate(prints + logs, start=2)
            ],
        )

    def test_reports_debug_output_behind_another_name(self):
        prints = ['Swift.print("a")', '.print("cart")']
        logs = ['Timber.tag("cart").d("a")', 'logger.debug("a")', 'self.appLogger.debug("a")']

        result = self.check_added("App/A.swift", *prints, *logs, before=["let a = cart"])

        self.assertEqual(
            result.stdout.splitlines(),
            [
                f"App/A.swift:{number}: {'debug print' if line in prints else 'debug log'}: {line}"
                for number, line in enumerate(prints + logs, start=2)
            ],
        )

    def test_reports_a_print_in_an_app_folder_whose_name_ends_with_test(self):
        result = self.check_added("App/SpeedTest/Meter.swift", 'print("fast")')

        self.assert_finding(result, 'App/SpeedTest/Meter.swift:1: debug print: print("fast")')

    def test_accepts_a_print_in_a_folder_whose_name_ends_with_test_and_holds_tests(self):
        self.commit({"MyAppTest/CartTest.swift": ["let a = 1"]})

        self.assert_clean(self.check_added("MyAppTest/Support/Dump.swift", 'print("x")'))

    def test_reports_a_print_in_the_app_when_its_tests_are_in_their_own_folder_next_to_it(self):
        self.commit({"SpeedTest/SpeedTestTests/MeterTests.swift": ["let a = 1"]})

        result = self.check_added("SpeedTest/SpeedTest/View.swift", 'print("fast")')

        self.assert_finding(result, 'SpeedTest/SpeedTest/View.swift:1: debug print: print("fast")')

    def test_accepts_logs_of_other_levels(self):
        self.assert_clean(self.check_added("App/A.swift", 'logger.info("a")', 'Timber.tag("cart").w("a")'))

    def test_accepts_logs_of_warnings_and_errors(self):
        self.assert_clean(self.check_added("app/src/main/java/A.kt", "Log.w(TAG, message)", "Log.e(TAG, message)"))

    def test_accepts_a_print_that_was_there_before(self):
        self.assert_clean(self.check_added("App/A.swift", "let a = 1", before=['print("old")']))

    def test_accepts_other_functions_with_a_similar_name(self):
        self.assert_clean(self.check_added("App/A.swift", "fingerprint(a)", "printer.print(page)"))

    def test_accepts_the_declaration_of_a_function_named_print(self):
        self.assert_clean(
            self.check_added("A.java", "func print(_ page: Page) {", "fun print(page: Page) {", "void print(Page page) {")
        )

    def test_accepts_a_print_in_a_test(self):
        self.assert_clean(self.check_added("AppTests/ATests.swift", 'print("x")'))

    def test_accepts_a_print_in_a_comment(self):
        self.assert_clean(self.check_added("App/A.swift", '// print("x")'))

    def test_cannot_run_with_an_unknown_base(self):
        self.commit({"README.md": ["demo"]})

        self.assertEqual(self.run_script(SCRIPT, str(self.project), "gone").returncode, 2)

    def test_cannot_run_without_a_base(self):
        self.assertEqual(self.run_script(SCRIPT, str(self.project)).returncode, 2)


if __name__ == "__main__":
    unittest.main()
