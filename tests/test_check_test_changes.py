import unittest

from support import WorkspaceTestCase

SCRIPT = "check-test-changes.py"


class CheckTestChangesTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/" + SCRIPT)
        self.project = self.tmp / "project"
        self.git("init", "-q", "-b", "main", str(self.project))

    def write(self, path, content):
        target = self.project / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    def commit(self, files, message="Change"):
        for path, content in files.items():
            if content is None:
                self.git("-C", str(self.project), "rm", "-q", path)
            else:
                self.write(path, content)
                self.git("-C", str(self.project), "add", path)
        self.git("-C", str(self.project), "commit", "-q", "-m", message)

    def branch_with(self, base_files, branch_files):
        self.commit(base_files, "Base")
        self.git("-C", str(self.project), "switch", "-q", "-c", "task")
        self.commit(branch_files)

    def check(self, base="main"):
        return self.run_script(SCRIPT, str(self.project), base)

    def assert_finding(self, result, *parts):
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        line = next((line for line in result.stdout.splitlines() if all(part in line for part in parts)), None)
        self.assertIsNotNone(line, result.stdout)

    def assert_clean(self, result):
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_passes_a_new_test_with_no_risky_lines(self):
        self.branch_with(
            {"README.md": "demo\n"},
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun adds() {\n  assertThat(cart.total).isEqualTo(2)\n}\n"},
        )

        self.assert_clean(self.check())

    def test_flags_a_real_sleep_added_to_a_kotlin_test(self):
        self.branch_with(
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun adds() {\n}\n"},
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun adds() {\n  Thread.sleep(100)\n}\n"},
        )

        self.assert_finding(self.check(), "app/src/test/kotlin/CartTest.kt:3", "sleep")

    def test_flags_a_real_sleep_added_to_a_swift_test(self):
        self.branch_with(
            {"README.md": "demo\n"},
            {"App MXTests/CartTests.swift": "@Test func adds() async throws {\n  try await Task.sleep(for: .seconds(1))\n}\n"},
        )

        self.assert_finding(self.check(), "App MXTests/CartTests.swift:2", "sleep")

    def test_ignores_a_sleep_in_app_code(self):
        self.branch_with(
            {"README.md": "demo\n"},
            {"app/src/main/kotlin/Poller.kt": "fun poll() {\n  Thread.sleep(100)\n}\n"},
        )

        self.assert_clean(self.check())

    def test_ignores_a_sleep_that_was_already_there(self):
        self.branch_with(
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun adds() {\n  Thread.sleep(100)\n}\n"},
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun adds() {\n  Thread.sleep(100)\n  assertTrue(done)\n}\n"},
        )

        self.assert_clean(self.check())

    def test_ignores_a_sleep_in_a_comment(self):
        self.branch_with(
            {"README.md": "demo\n"},
            {"AppTests/CartTests.swift": "@Test func adds() {\n  // no sleep(1) here\n  #expect(total == 2)\n}\n"},
        )

        self.assert_clean(self.check())

    def test_flags_a_real_clock_in_a_test(self):
        self.branch_with(
            {"README.md": "demo\n"},
            {"AppTests/ReportTests.swift": "@Test func age() {\n  let now = Date()\n  #expect(age(now) == 0)\n}\n"},
        )

        self.assert_finding(self.check(), "AppTests/ReportTests.swift:2", "clock")

    def test_flags_a_skipped_test(self):
        self.branch_with(
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun adds() {\n  assertTrue(done)\n}\n"},
            {"app/src/test/kotlin/CartTest.kt": "@Ignore\n@Test\nfun adds() {\n  assertTrue(done)\n}\n"},
        )

        self.assert_finding(self.check(), "app/src/test/kotlin/CartTest.kt:1", "skip")

    def test_flags_a_removed_test(self):
        self.branch_with(
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun adds() {\n  assertTrue(a)\n}\n\n@Test\nfun removes() {\n  assertTrue(b)\n}\n"},
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun adds() {\n  assertTrue(a)\n}\n"},
        )

        self.assert_finding(self.check(), "app/src/test/kotlin/CartTest.kt", "1 fewer test")

    def test_flags_a_deleted_test_file(self):
        self.branch_with(
            {"AppTests/CartTests.swift": "func testAdds() {\n  XCTAssertTrue(a)\n}\n"},
            {"AppTests/CartTests.swift": None},
        )

        self.assert_finding(self.check(), "AppTests/CartTests.swift", "1 fewer test")

    def test_passes_a_renamed_test(self):
        self.branch_with(
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun adds() {\n  assertTrue(a)\n}\n"},
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun `adds an item`() {\n  assertTrue(a)\n}\n"},
        )

        self.assert_clean(self.check())

    def test_flags_a_removed_assertion(self):
        self.branch_with(
            {"AppTests/CartTests.swift": "@Test func adds() {\n  #expect(a)\n  #expect(b)\n}\n"},
            {"AppTests/CartTests.swift": "@Test func adds() {\n  #expect(a)\n}\n"},
        )

        self.assert_finding(self.check(), "AppTests/CartTests.swift", "1 fewer assertion")

    def test_fails_on_an_unknown_base(self):
        self.commit({"README.md": "demo\n"})

        result = self.check("no-such-branch")

        self.assertEqual(result.returncode, 2)
        self.assertIn("no-such-branch", result.stderr)


if __name__ == "__main__":
    unittest.main()
