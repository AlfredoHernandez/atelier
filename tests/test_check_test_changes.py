import subprocess
import sys
import unittest

from support import WorkspaceTestCase

SCRIPT = "check-test-changes.py"


class CheckTestChangesTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/" + SCRIPT, "scripts/branch_diff.py")
        self.project = self.tmp / "project"
        self.git("init", "-q", "-b", "main", str(self.project))

    def write(self, path, content):
        target = self.project / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content)

    def commit(self, files, message="Change", moves=()):
        for old, new in moves:
            (self.project / new).parent.mkdir(parents=True, exist_ok=True)
            self.git("-C", str(self.project), "mv", old, new)
        for path, content in files.items():
            if content is None:
                self.git("-C", str(self.project), "rm", "-q", path)
            else:
                self.write(path, content)
                self.git("-C", str(self.project), "add", path)
        self.git("-C", str(self.project), "commit", "-q", "-m", message)

    def branch_with(self, base_files, branch_files, moves=()):
        self.commit(base_files, "Base")
        self.git("-C", str(self.project), "switch", "-q", "-c", "task")
        self.commit(branch_files, moves=moves)

    def added_test_lines(self, path, *lines):
        self.branch_with({"README.md": "demo\n"}, {path: "".join(line + "\n" for line in lines)})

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

        self.assert_finding(self.check(), "app/src/test/kotlin/CartTest.kt:3", "real sleep")

    def test_flags_a_real_sleep_added_to_a_swift_test(self):
        self.branch_with(
            {"README.md": "demo\n"},
            {"App UITests/CartTests.swift": "@Test func adds() async throws {\n  try await Task.sleep(for: .seconds(1))\n}\n"},
        )

        self.assert_finding(self.check(), "App UITests/CartTests.swift:2", "real sleep")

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

    def test_passes_a_renamed_test_function(self):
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

    def test_ignores_virtual_time_and_fake_clocks(self):
        self.added_test_lines(
            "app/src/test/kotlin/PollerTest.kt",
            "@Test",
            "fun polls() = runTest {",
            "  delay(1000)",
            "  assertTrue(done)",
            "}",
            "override suspend fun sleep(ms: Long) {}",
        )
        self.assert_clean(self.check())

    def test_ignores_fake_clocks_and_view_modifiers_in_swift(self):
        self.added_test_lines(
            "AppTests/TimelineTests.swift",
            "@Test func ticks() async throws {",
            "  try await clock.sleep(for: .seconds(1))",
            "  let view = MyView().disabled(true)",
            "  #expect(view != nil)",
            "}",
            "func sleep(for interval: TimeInterval) async throws {}",
        )
        self.assert_clean(self.check())

    def test_flags_each_way_to_skip_a_test(self):
        self.added_test_lines(
            "AppTests/CartTests.swift",
            "@Test func adds() throws {",
            "  try XCTSkipIf(true)",
            "}",
            '@Test(.disabled("flaky")) func removes() {}',
        )
        result = self.check()
        self.assert_finding(result, "AppTests/CartTests.swift:2", "skipped test")
        self.assert_finding(result, "AppTests/CartTests.swift:4", "skipped test")

    def test_flags_junit_5_disabled_annotations(self):
        self.added_test_lines(
            "app/src/test/kotlin/CartTest.kt",
            "@DisabledOnOs(OS.MAC)",
            "@Test",
            "fun adds() {}",
        )
        self.assert_finding(self.check(), "app/src/test/kotlin/CartTest.kt:1", "skipped test")

    def test_flags_more_real_clocks(self):
        self.added_test_lines(
            "app/src/test/kotlin/ReportTest.kt",
            "val now = Clock.System.now()",
            "val boot = SystemClock.elapsedRealtime()",
        )
        result = self.check()
        self.assert_finding(result, "ReportTest.kt:1", "real clock")
        self.assert_finding(result, "ReportTest.kt:2", "real clock")

    def test_flags_more_real_clocks_in_swift(self):
        self.added_test_lines("AppTests/ReportTests.swift", "let clock = ContinuousClock()", "let start = DispatchTime.now()")
        result = self.check()
        self.assert_finding(result, "ReportTests.swift:1", "real clock")
        self.assert_finding(result, "ReportTests.swift:2", "real clock")

    def test_checks_test_kits_and_other_test_source_sets(self):
        files = [
            "core/domain-testkit/src/main/kotlin/FakeStore.kt",
            "app/src/testDebug/kotlin/Fakes.kt",
            "shared/src/commonTest/kotlin/Fakes.kt",
            "Domain/Sources/DomainTestKit/FakeStore.swift",
            "core/test-utils/src/main/kotlin/Fakes.kt",
            "core/test_helpers/src/main/kotlin/Fakes.kt",
        ]
        self.branch_with({"README.md": "demo\n"}, {path: "fun wait() {\n  Thread.sleep(10)\n}\n" for path in files})
        result = self.check()
        for path in files:
            self.assert_finding(result, path + ":2", "real sleep")

    def test_passes_a_test_file_moved_and_edited(self):
        self.branch_with(
            {"AppTests/CartTests.swift": "@Test func adds() {\n  #expect(a)\n}\n\n@Test func removes() {\n  #expect(b)\n}\n"},
            {"AppTests/Cart/CartTests.swift": "@Test func adds() {\n  #expect(a)\n}\n\n@Test func removes() {\n  #expect(b == true)\n}\n"},
            moves=[("AppTests/CartTests.swift", "AppTests/Cart/CartTests.swift")],
        )
        self.assert_clean(self.check())

    def test_flags_a_file_that_lost_tests_and_names_the_gain_elsewhere(self):
        self.branch_with(
            {"AppTests/CartTests.swift": "@Test func adds() {\n  #expect(a)\n}\n\n@Test func removes() {\n  #expect(b)\n}\n"},
            {
                "AppTests/CartTests.swift": "@Test func adds() {\n  #expect(a)\n}\n",
                "AppTests/CartRemovalTests.swift": "@Test func removes() {\n  #expect(b)\n}\n",
            },
        )
        self.assert_finding(self.check(), "AppTests/CartTests.swift: 1 fewer test", "1 added in other test files")

    def test_flags_a_removed_test_when_another_file_adds_tests(self):
        self.branch_with(
            {"AppTests/CartTests.swift": "@Test func adds() {\n  #expect(a)\n}\n\n@Test func removes() {\n  #expect(b)\n}\n"},
            {
                "AppTests/CartTests.swift": "@Test func adds() {\n  #expect(a)\n}\n",
                "AppTests/LoginTests.swift": "@Test func logs() {\n  #expect(c)\n  #expect(d)\n}\n\n@Test func fails() {\n  #expect(e)\n}\n",
            },
        )
        result = self.check()
        self.assert_finding(result, "AppTests/CartTests.swift: 1 fewer test")
        self.assert_finding(result, "AppTests/CartTests.swift: 1 fewer assertion")

    def test_passes_a_swift_test_that_drops_the_test_prefix(self):
        self.branch_with(
            {"AppTests/CartTests.swift": "@Test func testAdds() {\n  #expect(a)\n}\n"},
            {"AppTests/CartTests.swift": "@Test func adds() {\n  #expect(a)\n}\n"},
        )
        self.assert_clean(self.check())

    def test_flags_a_test_lost_while_moving_to_swift_testing(self):
        self.branch_with(
            {"AppTests/CartTests.swift": "func testAdds() {\n  XCTAssert(a)\n}\n\nfunc testRemoves() {\n  XCTAssert(b)\n}\n"},
            {"AppTests/CartTests.swift": "@Test func testAdds() {\n  #expect(a)\n  #expect(b)\n}\n"},
        )
        self.assert_finding(self.check(), "AppTests/CartTests.swift: 1 fewer test")

    def test_accepts_the_project_path_written_in_another_case(self):
        self.commit({"README.md": "demo\n"})
        other_case = self.project.parent / self.project.name.upper()
        if not other_case.exists():
            self.skipTest("the file system is case-sensitive")

        self.assert_clean(self.run_script(SCRIPT, str(other_case), "main"))

    def test_ignores_app_folders_whose_names_start_with_test(self):
        self.added_test_lines("app/src/main/kotlin/com/shop/testimonials/Clock.kt", "val now = System.currentTimeMillis()")
        self.commit({"feature/contest-ui/src/main/kotlin/Clock.kt": "val now = System.currentTimeMillis()\n"})
        self.assert_clean(self.check())

    def test_ignores_an_app_folder_whose_name_ends_with_test(self):
        self.added_test_lines("App/SpeedTest/Meter.swift", "let now = Date()")
        self.assert_clean(self.check())

    def test_flags_a_test_file_renamed_to_a_name_that_is_not_source(self):
        self.branch_with(
            {"AppTests/CartTests.swift": "@Test func adds() {\n  #expect(a)\n}\n"},
            {},
            moves=[("AppTests/CartTests.swift", "AppTests/CartTests.swift.disabled")],
        )
        self.assert_finding(self.check(), "AppTests/CartTests.swift: moved to AppTests/CartTests.swift.disabled")

    def test_flags_a_test_file_moved_out_of_the_tests(self):
        self.branch_with(
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun adds() {\n  assertTrue(a)\n}\n"},
            {},
            moves=[("app/src/test/kotlin/CartTest.kt", "app/src/old/kotlin/CartChecks.kt")],
        )
        self.assert_finding(self.check(), "app/src/test/kotlin/CartTest.kt: moved to app/src/old/kotlin/CartChecks.kt")

    def test_flags_a_test_file_moved_out_of_the_tests_and_edited(self):
        self.branch_with(
            {"AppTests/CartTests.swift": "@Test func adds() {\n  #expect(a)\n}\n\n@Test func removes() {\n  #expect(b)\n}\n"},
            {"Old/Cart.swift": "@Test func adds() {\n  #expect(a)\n}\n\n@Test func removes() {\n  #expect(b == true)\n}\n"},
            moves=[("AppTests/CartTests.swift", "Old/Cart.swift")],
        )
        self.assert_finding(self.check(), "AppTests/CartTests.swift: moved to Old/Cart.swift")

    def test_flags_tests_that_expect_to_fail(self):
        self.added_test_lines(
            "AppTests/CartTests.swift",
            "func testAdds() {",
            '  XCTExpectFailure("flaky")',
            "}",
            "@Test func removes() {",
            '  withKnownIssue("flaky") {',
            "  }",
            "}",
        )
        result = self.check()
        self.assert_finding(result, "AppTests/CartTests.swift:2", "expected failure")
        self.assert_finding(result, "AppTests/CartTests.swift:5", "expected failure")

    def test_flags_a_trait_that_skips_a_test_on_its_own_line(self):
        self.added_test_lines(
            "AppTests/CartTests.swift",
            "@Test(",
            '  .disabled("flaky")',
            ") func adds() {}",
            "@Test(.enabled(if: false)) func removes() {}",
            "@Test(",
            "  .disabled(if: onCI)",
            ") func pays() {}",
        )
        result = self.check()
        self.assert_finding(result, "AppTests/CartTests.swift:2", "skipped test")
        self.assert_finding(result, "AppTests/CartTests.swift:4", "skipped test")
        self.assert_finding(result, "AppTests/CartTests.swift:6", "skipped test")

    def test_ignores_a_view_modifier_on_its_own_line(self):
        self.added_test_lines(
            "AppTests/ViewTests.swift",
            "@Test func shows() {",
            "  let view = MyView()",
            "    .disabled(isLoading)",
            "  #expect(view != nil)",
            "}",
        )
        self.assert_clean(self.check())

    def test_flags_an_ignore_annotation_with_its_package(self):
        self.added_test_lines("app/src/test/kotlin/CartTest.kt", "@org.junit.Ignore", "@Test", "fun adds() {}")
        self.assert_finding(self.check(), "app/src/test/kotlin/CartTest.kt:1", "skipped test")

    def test_flags_a_removed_parameterized_test_with_a_kotest_assertion(self):
        kept = "@Test\nfun adds() {\n  total shouldBe 2\n}\n"
        self.branch_with(
            {"app/src/test/kotlin/CartTest.kt": kept + "\n@ParameterizedTest\nfun removes(n: Int) {\n  n shouldBe 1\n}\n"},
            {"app/src/test/kotlin/CartTest.kt": kept},
        )
        result = self.check()
        self.assert_finding(result, "app/src/test/kotlin/CartTest.kt", "1 fewer test")
        self.assert_finding(result, "app/src/test/kotlin/CartTest.kt", "1 fewer assertion")

    def test_a_test_named_should_is_not_an_assertion(self):
        self.branch_with(
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun adds() {\n  assertEquals(2, total)\n}\n"},
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun shouldAdd() {\n  total\n}\n"},
        )
        self.assert_finding(self.check(), "app/src/test/kotlin/CartTest.kt", "1 fewer assertion")

    def test_passes_a_renamed_test_named_should(self):
        self.branch_with(
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun shouldAdd() {\n  assertEquals(2, total)\n}\n"},
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun addsAnItem() {\n  assertEquals(2, total)\n}\n"},
        )
        self.assert_clean(self.check())

    def test_passes_a_removed_property_named_should(self):
        self.branch_with(
            {"AppTests/CartTests.swift": "@Test func adds() {\n  sut.shouldReload = true\n  sut.shouldBeHidden = true\n  #expect(a)\n}\n"},
            {"AppTests/CartTests.swift": "@Test func adds() {\n  #expect(a)\n}\n"},
        )
        self.assert_clean(self.check())

    def test_flags_removed_kotest_assertions(self):
        kept = "@Test\nfun adds() {\n"
        removed = "  total shouldBe 2\n  items.shouldBeEmpty()\n  name shouldNotBe null\n  shouldThrow<Error> { pay() }\n"
        self.branch_with(
            {"app/src/test/kotlin/CartTest.kt": kept + removed + "}\n"},
            {"app/src/test/kotlin/CartTest.kt": kept + "}\n"},
        )
        self.assert_finding(self.check(), "app/src/test/kotlin/CartTest.kt", "4 fewer assertions")

    def test_ignores_a_delay_in_a_fake_below_a_test_in_real_time(self):
        self.added_test_lines(
            "app/src/test/kotlin/PollerTest.kt",
            "@Test",
            "fun waits() = runBlocking {",
            "  assertTrue(poller.start())",
            "}",
            "class SlowApi : Api {",
            "  override suspend fun load() {",
            "    delay(100)",
            "  }",
            "}",
        )
        self.assert_clean(self.check())

    def test_ignores_a_delay_added_far_below_a_test_in_real_time(self):
        lines = ["@Test", "fun waits() {", "  assertTrue(a)", "}", *[f"val line{n} = {n}" for n in range(20)], "val last = 1"]
        changed = list(lines)
        changed[1] = "fun waits() = runBlocking {"
        changed[-1] = "val pause = suspend { delay(100) }"
        path = "app/src/test/kotlin/PollerTest.kt"
        self.branch_with({path: "\n".join(lines) + "\n"}, {path: "\n".join(changed) + "\n"})
        self.assert_clean(self.check())

    def test_flags_a_delay_in_real_time_below_a_comment(self):
        self.added_test_lines(
            "app/src/test/kotlin/PollerTest.kt",
            "@Test",
            "fun waits() = runBlocking {",
            "  poller.start()",
            "  // wait for the server",
            "  delay(3000)",
            "}",
        )
        self.assert_finding(self.check(), "app/src/test/kotlin/PollerTest.kt:5", "real sleep")

    def test_flags_a_kotest_spec_moved_out_of_the_tests(self):
        spec = 'class CartSpec : StringSpec({\n  "adds" {\n    total shouldBe 2\n  }\n})\n'
        self.branch_with(
            {"app/src/test/kotlin/CartSpec.kt": spec},
            {},
            moves=[("app/src/test/kotlin/CartSpec.kt", "app/src/main/kotlin/CartSpec.kt")],
        )
        self.assert_finding(self.check(), "app/src/test/kotlin/CartSpec.kt: moved to app/src/main/kotlin/CartSpec.kt")

    def test_tests_in_their_own_folder_do_not_make_the_folder_above_a_test_folder(self):
        self.branch_with(
            {"README.md": "demo\n"},
            {
                "SpeedTest/SpeedTestTests/MeterTests.swift": "@Test func runs() {\n  #expect(a)\n}\n",
                "SpeedTest/SpeedTest/Meter.swift": "let now = Date()\n",
            },
        )
        self.assertNotIn("Meter.swift", self.check().stdout)

    def test_passes_a_file_with_no_tests_moved_out_of_the_tests(self):
        self.branch_with(
            {"AppTests/Fixtures.swift": "let sample = Cart(items: [])\nlet other = Cart(items: [1])\n"},
            {},
            moves=[("AppTests/Fixtures.swift", "App/Preview/Fixtures.swift")],
        )
        self.assert_clean(self.check())

    def test_checks_a_folder_whose_name_ends_with_test_when_it_holds_tests(self):
        self.branch_with(
            {"README.md": "demo\n"},
            {
                "MyAppTest/CartTest.kt": "@Test\nfun adds() {\n  assertTrue(a)\n}\n",
                "MyAppTest/support/Waiter.kt": "fun pause() {\n  Thread.sleep(10)\n}\n",
            },
        )
        self.assert_finding(self.check(), "MyAppTest/support/Waiter.kt:2", "real sleep")

    def test_checks_a_folder_whose_name_ends_with_test_when_the_branch_deletes_its_tests(self):
        self.branch_with(
            {"MyAppTest/CartTest.kt": "val a = 1\n", "MyAppTest/Waiter.kt": "fun pause() {\n}\n"},
            {"MyAppTest/CartTest.kt": None, "MyAppTest/Waiter.kt": "fun pause() {\n  Thread.sleep(10)\n}\n"},
        )
        self.assert_finding(self.check(), "MyAppTest/Waiter.kt:2", "real sleep")

    def test_a_feature_file_named_like_its_folder_does_not_make_it_a_test_folder(self):
        self.branch_with(
            {"README.md": "demo\n"},
            {"App/SpeedTest/SpeedTest.swift": "struct SpeedTest {}\n", "App/SpeedTest/Meter.swift": "let now = Date()\n"},
        )
        self.assertNotIn("Meter.swift", self.check().stdout)

    def test_flags_more_real_sleeps(self):
        self.added_test_lines(
            "AppTests/CartTests.swift",
            "try await Task<Never, Never>.sleep(nanoseconds: 1_000)",
            "RunLoop.current.run(until: deadline)",
            "RunLoop.main.run(until: deadline)",
        )
        result = self.check()
        for number in (1, 2, 3):
            self.assert_finding(result, f"AppTests/CartTests.swift:{number}", "real sleep")

    def test_flags_a_delay_in_real_time(self):
        self.added_test_lines(
            "app/src/test/kotlin/PollerTest.kt",
            "@Test",
            "fun polls() = runBlocking { delay(3000) }",
            "@Test",
            "fun waits() = runBlocking {",
            "  poller.start()",
            "  delay(3000)",
            "}",
            "@Test",
            "fun skips() = runTest {",
            "  delay(3000)",
            "}",
        )
        result = self.check()
        self.assert_finding(result, "app/src/test/kotlin/PollerTest.kt:2", "real sleep")
        self.assert_finding(result, "app/src/test/kotlin/PollerTest.kt:6", "real sleep")
        self.assertNotIn("PollerTest.kt:10", result.stdout)

    def test_fails_on_a_folder_inside_another_repo(self):
        (self.project / "sub").mkdir()
        self.commit({"README.md": "demo\n"})

        result = self.run_script(SCRIPT, str(self.project / "sub"), "main")

        self.assertEqual(result.returncode, 2)
        self.assertIn("not the root of a git repository", result.stderr)

    def test_fails_when_git_cannot_run(self):
        self.commit({"README.md": "demo\n"})
        bin_folder = self.tmp / "bin"
        bin_folder.mkdir()
        (bin_folder / "python3").symlink_to(sys.executable)

        result = subprocess.run(
            [str(self.root / "scripts" / SCRIPT), str(self.project), "main"],
            env=dict(self.env, PATH=str(bin_folder)),
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_flags_a_removed_assertion_on_errors(self):
        self.branch_with(
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun fails() {\n  assertFailsWith<Error> { cart.pay() }\n}\n"},
            {"app/src/test/kotlin/CartTest.kt": "@Test\nfun fails() {\n  cart.pay()\n}\n"},
        )
        self.assert_finding(self.check(), "app/src/test/kotlin/CartTest.kt", "1 fewer assertion")

    def test_reports_the_line_of_a_later_hunk(self):
        before = "".join(f"val line{n} = {n}\n" for n in range(1, 21))
        after = before.replace("val line2 = 2\n", "").replace("val line15 = 15\n", "val line15 = 15\nThread.sleep(5)\n")
        self.branch_with({"app/src/test/kotlin/LinesTest.kt": before}, {"app/src/test/kotlin/LinesTest.kt": after})
        self.assert_finding(self.check(), "app/src/test/kotlin/LinesTest.kt:15", "real sleep")

    def test_reads_lines_that_look_like_file_headers(self):
        self.added_test_lines("AppTests/TextTests.swift", 'let text = """', "++ header", '"""', "sleep(2)")
        self.assert_finding(self.check(), "AppTests/TextTests.swift:4", "real sleep")

    def test_checks_a_project_that_drops_diff_prefixes(self):
        self.git("-C", str(self.project), "config", "diff.noprefix", "true")
        self.added_test_lines("AppTests/CartTests.swift", "sleep(1)")
        self.assert_finding(self.check(), "AppTests/CartTests.swift:1", "real sleep")

    def test_reads_files_that_are_not_utf8(self):
        self.branch_with(
            {"README.md": "demo\n"},
            {"app/src/main/res/raw/notes.properties": b"caf\xe9\n", "app/src/test/kotlin/CartTest.kt": "Thread.sleep(1)\n"},
        )
        self.assert_finding(self.check(), "app/src/test/kotlin/CartTest.kt:1", "real sleep")

    def test_fails_on_a_folder_that_is_not_a_git_repo(self):
        result = self.run_script(SCRIPT, str(self.tmp / "missing"), "main")

        self.assertEqual(result.returncode, 2)
        self.assertIn("not the root of a git repository", result.stderr)

    def test_fails_on_an_unknown_base(self):
        self.commit({"README.md": "demo\n"})

        result = self.check("no-such-branch")

        self.assertEqual(result.returncode, 2)
        self.assertIn("no-such-branch", result.stderr)


if __name__ == "__main__":
    unittest.main()
