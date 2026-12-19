import json
import re
import unittest

from support import WorkspaceTestCase

SCRIPT = "friction-report.py"


def at(time, day="2030-01-10"):
    return f"{day}T{time}.000Z"


def tool_use(identifier, time, name="Bash", **fields):
    block = {"type": "tool_use", "id": identifier, "name": name, "input": {"command": "secret-command"}}
    return dict({"type": "assistant", "timestamp": time, "message": {"content": [block]}}, **fields)


def hook_answer(identifier, time, decision, reason):
    output = {"hookSpecificOutput": {"permissionDecision": decision, "permissionDecisionReason": reason}}
    attachment = {"type": "hook_success", "hookEvent": "PreToolUse", "toolUseID": identifier, "stdout": json.dumps(output)}
    return {"type": "attachment", "timestamp": time, "attachment": attachment}


def tool_result(identifier, time, text="done", **fields):
    block = {"type": "tool_result", "tool_use_id": identifier, "content": text}
    return dict({"type": "user", "timestamp": time, "message": {"content": [block]}}, **fields)


def hook_question(identifier, asked, answered, reason="Atelier: this push needs your permission."):
    return [
        tool_use(identifier, asked),
        hook_answer(identifier, asked, "ask", reason),
        tool_result(identifier, answered),
    ]


def hook_rejection(identifier, time, message, tool="Edit"):
    text = f"PreToolUse:{tool} hook error: {message}"
    return [tool_use(identifier, time, tool), tool_result(identifier, time, text, toolDenialKind="permission-rule")]


class FrictionReportTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/" + SCRIPT)
        self.logs = self.home / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(self.root))
        self.env.pop("CLAUDE_CONFIG_DIR", None)

    def write_log(self, rows, name="session.jsonl", folder=None):
        path = (folder or self.logs) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join((row if isinstance(row, str) else json.dumps(row)) + "\n" for row in rows))

    def report(self, *arguments):
        result = self.run_script(SCRIPT, *arguments)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.splitlines()

    def test_shows_how_long_the_hook_questions_waited(self):
        self.write_log(
            hook_question("a", at("10:00:00"), at("10:17:00")) + hook_question("b", at("11:00:00"), at("11:00:05"))
        )

        self.assertEqual(
            self.report(),
            [
                "Questions from hooks: 2, waited 17m 5s",
                "  2x  waited 17m 5s, longest 17m 0s  Atelier: this push needs your permission.",
            ],
        )

    def test_a_question_repeated_in_another_log_counts_once(self):
        question = hook_question("a", at("10:00:00"), at("10:01:00"))
        self.write_log(question)
        self.write_log(question[:2], "other.jsonl")

        self.assertEqual(self.report()[0], "Questions from hooks: 1, waited 1m 0s")

    def test_a_question_with_no_answer_is_counted_apart_from_the_wait(self):
        self.write_log(hook_question("a", at("10:00:00"), at("10:01:00")) + hook_question("b", at("10:05:00"), "")[:2])

        self.assertEqual(
            self.report(),
            [
                "Questions from hooks: 2, waited 1m 0s, 1 with no answer",
                "  2x  waited 1m 0s, longest 1m 0s, 1 with no answer  Atelier: this push needs your permission.",
            ],
        )

    def test_the_reason_with_the_longest_wait_comes_first(self):
        self.write_log(
            hook_question("a", at("10:00:00"), at("10:00:02"), "Atelier: short")
            + hook_question("b", at("10:01:00"), at("10:01:02"), "Atelier: short")
            + hook_question("c", at("10:02:00"), at("11:02:00"), "Atelier: long")
        )

        self.assertEqual([line.split()[-1] for line in self.report()[1:]], ["long", "short"])

    def test_a_hook_that_allows_is_not_friction(self):
        self.write_log(
            [tool_use("a", at("10:00:00")), hook_answer("a", at("10:00:00"), "allow", ""), tool_result("a", at("10:00:01"))]
        )

        self.assertEqual(self.report(), ["No friction found"])

    def test_groups_rejections_that_differ_only_in_project_branch_or_path(self):
        self.write_log(
            hook_rejection("a", at("10:00:00"), "Atelier: first read repositories/one/AGENTS.md, then retry.")
            + hook_rejection("b", at("10:01:00"), "Atelier: first read repositories/two/AGENTS.md, then retry.", "Write")
            + hook_rejection("c", at("10:02:00"), "Atelier: write it as `git -C /x push -u origin fix/a:refs/heads/fix/a`.")
            + hook_rejection("d", at("10:03:00"), "Atelier: write it as `git -C /y push -u origin fix/b:refs/heads/fix/b`.")
            + hook_rejection("e", at("10:04:00"), "Atelier: first read repositories/one/AGENTS.md, then retry.")
        )

        self.assertEqual(
            self.report(),
            [
                "Rejected by hooks: 5",
                "  3x  Atelier: first read repositories/<name>/AGENTS.md, then retry.",
                "  2x  Atelier: write it as `...`.",
            ],
        )

    def test_shows_what_claude_code_and_the_user_stopped_by_tool(self):
        self.write_log(
            [
                tool_use("a", at("10:00:00")),
                tool_result("a", at("10:00:01"), "denied", toolDenialKind="automode-blocked"),
                tool_use("b", at("10:01:00"), "Write"),
                tool_result("b", at("10:01:01"), "no", toolDenialKind="user-rejected"),
                tool_use("c", at("10:02:00")),
                tool_result("c", at("10:02:01"), "unavailable", toolDenialKind="automode-unavailable"),
                tool_use("d", at("10:03:00")),
                tool_result("d", at("10:03:01"), "a safety check", toolDenialKind="permission-rule"),
            ]
        )

        self.assertEqual(self.report(), ["Blocked by Claude Code: 3", "  3x  Bash", "Rejected by you: 1", "  1x  Write"])

    def test_a_hook_question_that_the_user_rejects_counts_once(self):
        rows = hook_question("a", at("10:00:00"), at("10:00:30"))
        rows[-1]["toolDenialKind"] = "user-rejected"
        self.write_log(rows)

        self.assertEqual(self.report()[0], "Questions from hooks: 1, waited 30s")
        self.assertEqual(len(self.report()), 2)

    def test_shows_how_long_the_questions_of_the_agent_waited(self):
        self.write_log([tool_use("a", at("10:00:00"), "AskUserQuestion"), tool_result("a", at("12:05:00"))])

        self.assertEqual(
            self.report(),
            ["Questions from the agent: 1, waited 2h 5m", "  1x  waited 2h 5m, longest 2h 5m  AskUserQuestion"],
        )

    def test_reads_the_logs_of_subagents(self):
        self.write_log(hook_rejection("a", at("10:00:00"), "Atelier: no."), "session/subagents/agent-1.jsonl")

        self.assertEqual(self.report(), ["Rejected by hooks: 1", "  1x  Atelier: no."])

    def test_since_leaves_out_what_happened_before_that_day(self):
        self.write_log(
            hook_rejection("a", at("23:59:59", "2030-01-09"), "Atelier: old.")
            + hook_rejection("b", at("00:00:00"), "Atelier: new.")
            + hook_question("c", at("23:00:00", "2030-01-09"), at("23:00:05", "2030-01-09"))
            + hook_question("d", at("10:00:00"), at("10:00:05"))
            + [tool_use("e", at("22:00:00", "2030-01-09"), "AskUserQuestion"), tool_use("f", at("11:00:00"), "AskUserQuestion")]
        )

        lines = self.report("--since", "2030-01-10")

        self.assertEqual(
            [line for line in lines if not line.startswith(" ")],
            ["Questions from hooks: 1, waited 5s", "Questions from the agent: 1, waited 0s, 1 with no answer", "Rejected by hooks: 1"],
        )
        self.assertIn("  1x  Atelier: new.", lines)

    def test_cuts_a_long_reason(self):
        self.write_log(hook_rejection("a", at("10:00:00"), "Atelier: " + "x" * 300))

        self.assertEqual(self.report()[1], "  1x  Atelier: " + "x" * 148 + "...")

    def test_does_not_print_the_commands(self):
        self.write_log(hook_question("a", at("10:00:00"), at("10:01:00")))

        self.assertNotIn("secret-command", "\n".join(self.report()))

    def test_does_not_print_the_reasons_of_other_hooks(self):
        self.write_log(
            hook_question("a", at("10:00:00"), at("10:01:00"), "run 'secret-command'?")
            + hook_rejection("b", at("10:02:00"), "do not run `secret-command`")
        )

        self.assertEqual(
            self.report(),
            [
                "Questions from hooks: 1, waited 1m 0s",
                "  1x  waited 1m 0s, longest 1m 0s  a hook that is not Atelier's",
                "Rejected by hooks: 1",
                "  1x  a hook that is not Atelier's",
            ],
        )

    def test_unexpected_types_do_not_stop_the_report(self):
        self.write_log(
            [
                tool_use(["a"], at("10:00:00")),
                tool_result({"a": 1}, at("10:00:01")),
                hook_answer(["a"], at("10:00:00"), "ask", "Atelier: no."),
                hook_answer("b", at("10:00:00"), "ask", 7),
                hook_answer("c", "2030-01-10T10:00:00", "ask", "Atelier: no zone."),
                tool_result("c", at("10:00:01")),
                tool_use("d", at("10:00:00"), None),
                tool_result("d", at("10:00:01"), toolDenialKind="user-rejected"),
                tool_use("e", at("10:00:00")),
                tool_result("e", at("10:00:01"), toolDenialKind="user-rejected"),
            ]
        )

        self.assertIn("Rejected by you: 2", self.report())

    def test_fails_when_a_log_cannot_be_read(self):
        (self.logs / "folder.jsonl").mkdir(parents=True)

        result = self.run_script(SCRIPT)

        self.assertEqual(result.returncode, 2)
        self.assertIn("folder.jsonl", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_skips_lines_that_it_does_not_understand(self):
        unknown = [
            "not json",
            "[]",
            {"type": "user", "message": None},
            {"message": {"content": ["text", {"type": "tool_result"}, {"type": "tool_use"}]}},
            {"timestamp": "soon", "attachment": {"type": "hook_success", "toolUseID": "x", "stdout": "plain text"}},
            {"timestamp": at("10:00:00"), "attachment": {"type": "hook_success", "toolUseID": "y", "stdout": "[1]"}},
            tool_result("z", None, [{"type": "text", "text": "x"}], toolDenialKind="permission-rule"),
        ]
        self.write_log(unknown + hook_rejection("a", at("10:00:00"), "Atelier: no."))

        self.assertEqual(self.report(), ["Rejected by hooks: 1", "  1x  Atelier: no."])

    def test_reads_another_folder_when_it_is_given(self):
        other = self.tmp / "other logs"
        self.write_log(hook_rejection("a", at("10:00:00"), "Atelier: no."), folder=other)

        self.assertEqual(self.report(str(other)), ["Rejected by hooks: 1", "  1x  Atelier: no."])

    def test_uses_the_configuration_folder_of_claude_code(self):
        self.env["CLAUDE_CONFIG_DIR"] = str(self.tmp / "config")
        self.write_log(
            hook_rejection("a", at("10:00:00"), "Atelier: no."), folder=self.tmp / "config" / "projects" / self.logs.name
        )

        self.assertEqual(self.report()[0], "Rejected by hooks: 1")

    def test_fails_when_there_are_no_logs(self):
        result = self.run_script(SCRIPT)

        self.assertEqual(result.returncode, 2)
        self.assertIn(str(self.logs), result.stderr)

    def test_rejects_wrong_arguments(self):
        self.write_log([])
        for arguments in (["--since", "yesterday"], ["--since"], ["one", "two"]):
            with self.subTest(arguments=arguments):
                self.assertEqual(self.run_script(SCRIPT, *arguments).returncode, 2)


if __name__ == "__main__":
    unittest.main()
