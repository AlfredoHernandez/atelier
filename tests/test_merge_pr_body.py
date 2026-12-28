import subprocess
import unittest

from support import WorkspaceTestCase

SCRIPT = "merge-pr-body.py"
START = "<!-- atelier:start -->"
END = "<!-- atelier:end -->"


class MergePrBodyTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/" + SCRIPT)

    def merge(self, current, generated):
        current_file = self.tmp / "current.md"
        generated_file = self.tmp / "generated.md"
        current_file.write_text(current)
        generated_file.write_text(generated)
        return self.run_script(SCRIPT, str(current_file), str(generated_file))

    def assert_body(self, result, expected):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, expected)

    def assert_refused(self, result):
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def test_wraps_the_text_of_a_new_pr_in_markers(self):
        result = self.merge("", "## Why\nFaster.\n")

        self.assert_body(result, f"{START}\n## Why\nFaster.\n{END}\n")

    def test_replaces_only_the_text_between_the_markers(self):
        current = f"![before](a.png)\n\n{START}\n## Why\nOld.\n{END}\n\nReviewer note: check iPad.\n"

        result = self.merge(current, "## Why\nNew.\n")

        self.assert_body(result, f"![before](a.png)\n\n{START}\n## Why\nNew.\n{END}\n\nReviewer note: check iPad.\n")

    def test_keeps_a_ticked_checklist_outside_the_markers(self):
        current = f"{START}\nOld.\n{END}\n- [x] Tested on device\n"

        result = self.merge(current, "New.\n")

        self.assert_body(result, f"{START}\nNew.\n{END}\n- [x] Tested on device\n")

    def test_adds_a_missing_final_newline_to_the_generated_text(self):
        result = self.merge(f"{START}\nOld.\n{END}\n", "New.")

        self.assert_body(result, f"{START}\nNew.\n{END}\n")

    def test_reads_the_markers_in_a_body_that_github_saved_with_windows_line_ends(self):
        current = f"Note.\r\n{START}\r\nOld.\r\n{END}\r\n"

        result = self.merge(current, "New.\n")

        self.assert_body(result, f"Note.\n{START}\nNew.\n{END}\n")

    def test_accepts_generated_text_that_names_the_markers_inside_a_line(self):
        generated = f"Wraps text between `{START}` and `{END}`.\n"

        result = self.merge("", generated)

        self.assert_body(result, f"{START}\n{generated}{END}\n")

    def test_keeps_a_note_outside_the_markers_that_names_a_marker_inside_a_line(self):
        current = f"{START}\nOld.\n{END}\nIs `{END}` hidden?\n"

        result = self.merge(current, "New.\n")

        self.assert_body(result, f"{START}\nNew.\n{END}\nIs `{END}` hidden?\n")

    def test_gives_the_same_body_when_run_again_on_the_body_that_gh_prints(self):
        first = self.merge(f"Note.\n\n{START}\nOld.\n{END}\n\nAfter.\n", "New.\n").stdout

        second = self.merge(first + "\n", "New.\n")

        self.assert_body(second, first)

    def test_wraps_a_new_pr_without_a_warning_when_gh_prints_an_empty_body(self):
        result = self.merge("\n", "New.\n")

        self.assert_body(result, f"{START}\nNew.\n{END}\n")
        self.assertEqual(result.stderr, "")

    def test_replaces_a_body_without_markers_and_warns_that_edits_could_be_lost(self):
        result = self.merge("Text written before markers existed.\n", "New.\n")

        self.assert_body(result, f"{START}\nNew.\n{END}\n")
        self.assertIn("no Atelier markers", result.stderr)

    def test_refuses_a_body_with_a_start_marker_and_no_end_marker(self):
        result = self.merge(f"{START}\nOld.\n", "New.\n")

        self.assert_refused(result)
        self.assertIn("markers", result.stderr)

    def test_refuses_a_body_with_the_end_marker_before_the_start_marker(self):
        self.assert_refused(self.merge(f"{END}\nOld.\n{START}\n", "New.\n"))

    def test_refuses_a_body_with_two_marked_parts(self):
        self.assert_refused(self.merge(f"{START}\nA\n{END}\n{START}\nB\n{END}\n", "New.\n"))

    def test_refuses_generated_text_that_already_has_markers(self):
        self.assert_refused(self.merge("", f"{START}\nNew.\n{END}\n"))

    def test_refuses_a_missing_input_file(self):
        result = self.run_script(SCRIPT, str(self.tmp / "missing.md"), str(self.tmp / "missing.md"))

        self.assert_refused(result)
        self.assertIn("cannot read", result.stderr)

    def test_refuses_a_body_that_is_not_utf8(self):
        current_file = self.tmp / "current.md"
        generated_file = self.tmp / "generated.md"
        current_file.write_bytes(f"{START}\nOld.\n{END}\ncaf".encode() + b"\xe9\n")
        generated_file.write_text("New.\n")

        result = self.run_script(SCRIPT, str(current_file), str(generated_file))

        self.assert_refused(result)
        self.assertIn("is not UTF-8", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_refuses_an_empty_generated_text(self):
        for generated in ("", "\n", " \n\t\n"):
            with self.subTest(generated=generated):
                result = self.merge(f"Note.\n{START}\nOld.\n{END}\n", generated)

                self.assert_refused(result)
                self.assertIn("empty", result.stderr)

    def test_prints_utf8_whatever_the_encoding_of_the_terminal_is(self):
        self.env["PYTHONIOENCODING"] = "ascii"
        current_file = self.tmp / "current.md"
        generated_file = self.tmp / "generated.md"
        current_file.write_text("", encoding="utf-8")
        generated_file.write_text("Café.\n", encoding="utf-8")

        result = subprocess.run(
            [str(self.root / "scripts" / SCRIPT), str(current_file), str(generated_file)],
            env=self.env,
            capture_output=True,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.decode("utf-8"), f"{START}\nCafé.\n{END}\n")

    def test_refuses_a_wrong_number_of_arguments(self):
        result = self.run_script(SCRIPT)

        self.assert_refused(result)
        self.assertIn("usage", result.stderr)


if __name__ == "__main__":
    unittest.main()
