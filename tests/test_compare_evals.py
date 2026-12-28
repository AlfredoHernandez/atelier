import json
import unittest

from support import WorkspaceTestCase

SCRIPT = "compare-evals.py"
OUTCOMES = {
    "P": {"passed": True, "finished": True},
    "F": {"passed": False, "finished": True},
    "X": {"passed": False, "finished": False},
}


class CompareEvalsTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/" + SCRIPT)

    def results(self, folder, **marks_by_case):
        return self.raw_results(folder, [dict(OUTCOMES[mark], name=name) for name, marks in marks_by_case.items() for mark in marks])

    def raw_results(self, folder, cases):
        path = self.tmp / folder
        path.mkdir()
        (path / "results.json").write_text(json.dumps({"cases": cases}))
        return str(path)

    def compare(self, before, after):
        return self.run_script(SCRIPT, before, after)

    def lines(self, before, after):
        result = self.compare(self.results("before", **before), self.results("after", **after))
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.splitlines()

    def test_shows_only_the_cases_whose_pass_rate_changed(self):
        before = {"build": "PPPPP", "test": "FFFFF", "commit": "PPPPP"}
        after = {"build": "PPPPP", "test": "PPPPP", "commit": "FFFFF"}

        self.assertEqual(self.lines(before, after), ["worse  commit: 5 of 5 -> 0 of 5", "better test: 0 of 5 -> 5 of 5"])

    def test_says_when_a_change_may_be_chance(self):
        self.assertEqual(
            self.lines({"a": "PPP", "b": "PPPPP"}, {"a": "FFF", "b": "PPPFF"}),
            ["worse  a: 3 of 3 -> 0 of 3 (may be chance)", "worse  b: 5 of 5 -> 3 of 5 (may be chance)"],
        )

    def test_compares_each_mark_of_a_case_too(self):
        def runs(found):
            return [{"name": "review", "passed": False, "finished": True, "marks": {"finds bug": mark == "P"}} for mark in found]

        result = self.compare(self.raw_results("before", runs("FFFFF")), self.raw_results("after", runs("PPPPP")))

        self.assertEqual(result.stdout.splitlines(), ["better review: finds bug: 0 of 5 -> 5 of 5"])

    def test_says_when_nothing_changed(self):
        self.assertEqual(self.lines({"build": "PPF"}, {"build": "PFP"}), ["no pass rate changed"])

    def test_leaves_out_sessions_that_did_not_finish_and_counts_them(self):
        self.assertEqual(
            self.lines({"a": "PPP", "b": "PP"}, {"a": "PPX", "b": "XX"}),
            ["no pass rate changed", "after: a: 1 did not finish", "after: b: 2 did not finish", "only before: b"],
        )

    def test_names_the_cases_that_only_one_side_ran(self):
        self.assertEqual(
            self.lines({"build": "P", "old": "P"}, {"build": "P", "new": "P"}),
            ["no pass rate changed", "only before: old", "only after: new"],
        )

    def test_says_when_the_two_runs_share_no_case(self):
        self.assertEqual(self.lines({"a": "P"}, {"b": "P"}), ["no case ran on both sides", "only before: a", "only after: b"])

    def test_reads_results_from_before_sessions_were_marked_as_finished(self):
        before = self.raw_results("before", [{"name": "a", "passed": True}])

        self.assertEqual(self.compare(before, self.results("after", a="P")).stdout, "no pass rate changed\n")

    def test_cannot_compare_without_valid_results(self):
        valid = self.results("valid", a="P")
        for folder in [str(self.home), self.raw_results("broken", [{"name": "a", "passed": "yes"}])]:
            with self.subTest(folder):
                self.assertEqual(self.compare(valid, folder).returncode, 2)
        self.assertEqual(self.run_script(SCRIPT).returncode, 2)


if __name__ == "__main__":
    unittest.main()
