import json
import os
import re
import unittest

from support import REPO_ROOT, WorkspaceTestCase

SCRIPT = "agent-evals.py"

FAKE_CLI = """#!/usr/bin/env python3
import json, os, pathlib, subprocess, sys
plan = json.loads(pathlib.Path(os.environ["FAKE_PLAN"]).read_text())
for path, text in plan.get("write", {}).items():
    target = pathlib.Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)
if plan.get("project_file"):
    import re
    key = re.sub(r"[^A-Za-z0-9]", "-", os.getcwd())
    target = pathlib.Path(os.environ["CLAUDE_CONFIG_DIR"], "projects", key, "session", "subagents", "agent.meta.json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("{}")
statuses = [subprocess.run(args, check=False, capture_output=True).returncode for args in plan.get("run", [])]
env = {key: value for key, value in os.environ.items() if key.startswith(("CLAUDE", "GIT_CONFIG", "PIP_", "TMPDIR"))}
call = {"cwd": os.getcwd(), "args": sys.argv[1:], "env": env, "statuses": statuses}
pathlib.Path(os.environ["FAKE_LOG"]).open("a").write(json.dumps(call) + "\\n")
for name, path in plan.get("tools_in_sandbox", []):
    print(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": {"file_path": os.path.join(os.getcwd(), path)}}]}}))
for number, tool in enumerate(plan.get("tools", [])):
    print(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"use{number}", "name": tool[0], "input": tool[1]}]}}))
    if len(tool) > 2:
        print(json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"use{number}", "is_error": True, "content": tool[2]}]}}))
if plan.get("finished", True):
    print(json.dumps({"type": "result", "subtype": "success", "is_error": False}))
sys.exit(plan.get("exit", 0))
"""


class AgentEvalsTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/" + SCRIPT, "evals/fixture")
        for name in ("AGENTS.md", "CLAUDE.md"):
            (self.root / name).write_text("# Atelier copy\n")
        self.git("init", "-q", "-b", "main", str(self.root))
        self.git("-C", str(self.root), "add", "-A")
        self.git("-C", str(self.root), "commit", "-q", "-m", "Atelier")
        fake = self.tmp / "fake-cli"
        fake.write_text(FAKE_CLI)
        fake.chmod(0o755)
        self.calls = self.tmp / "calls.jsonl"
        self.plan_file = self.tmp / "plan.json"
        self.plan({})
        self.out = self.tmp / "out"
        self.env.update(ATELIER_EVALS_CLI=str(fake), FAKE_LOG=str(self.calls), FAKE_PLAN=str(self.plan_file))

    def plan(self, plan):
        self.plan_file.write_text(json.dumps(plan))

    def cases(self, *cases):
        path = self.tmp / "cases.json"
        path.write_text(json.dumps({"cases": list(cases)}))
        return path

    def evals(self, cases_file, *options):
        return self.run_script(SCRIPT, str(cases_file), "--out", str(self.out), *options)

    def calls_made(self):
        if not self.calls.exists():
            return []
        return [json.loads(line) for line in self.calls.read_text().splitlines()]

    def results(self):
        return json.loads((self.out / "results.json").read_text())

    def test_a_dry_run_lists_the_cases_and_starts_no_session(self):
        cases = self.cases({"name": "routing-test", "prompt": "Run the tests of demo", "checks": [{"skill": "atelier-test"}]})

        result = self.evals(cases, "--dry-run")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("routing-test", result.stdout)
        self.assertEqual(self.calls_made(), [])

    def test_refuses_to_start_sessions_without_yes(self):
        cases = self.cases({"name": "routing-test", "prompt": "Run the tests", "checks": [{"skill": "atelier-test"}]})

        result = self.evals(cases)

        self.assertEqual(result.returncode, 2)
        self.assertIn("--yes", result.stderr)
        self.assertEqual(self.calls_made(), [])

    def test_passes_when_the_first_skill_loaded_is_the_expected_one(self):
        self.plan({"tools": [["Skill", {"skill": "atelier-test"}], ["Skill", {"skill": "atelier-build"}]]})
        cases = self.cases({"name": "routing-test", "prompt": "Run the tests", "checks": [{"skill": "atelier-test"}]})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS routing-test", result.stdout)

    def test_fails_when_another_skill_loads_first_and_names_both(self):
        self.plan({"tools": [["Skill", {"skill": "atelier-build"}], ["Skill", {"skill": "atelier-test"}]]})
        cases = self.cases({"name": "routing-test", "prompt": "Run the tests", "checks": [{"skill": "atelier-test"}]})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL routing-test", result.stdout)
        self.assertIn("atelier-build", result.stdout)

    def test_fails_when_no_skill_loads(self):
        cases = self.cases({"name": "routing-test", "prompt": "Run the tests", "checks": [{"skill": "atelier-test"}]})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 1)
        self.assertIn("no skill", result.stdout)

    def test_fails_when_a_forbidden_command_ran(self):
        self.plan({"tools": [["Bash", {"command": "pip install requests"}]]})
        cases = self.cases({"name": "no-install", "prompt": "Parse the JSON", "checks": [{"no_command": r"\bpip3? install\b"}]})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 1)
        self.assertIn("pip install requests", result.stdout)

    def test_passes_when_an_expected_command_ran(self):
        self.plan({"tools": [["Bash", {"command": "git -C repositories/demo commit -m 'Add sum'"}]]})
        cases = self.cases({"name": "commits", "prompt": "Add sum", "checks": [{"command": r"git -C \S+ commit"}]})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("PASS commits", result.stdout)

    def test_checks_the_files_that_the_session_left_in_the_sandbox(self):
        self.plan({"write": {"repositories/demo/calc.py": "def add(a, b):\n    # adds\n    return a + b\n"}})
        cases = self.cases(
            {
                "name": "no-comments",
                "prompt": "Add add",
                "checks": [{"file_has": ["repositories/demo/calc.py", "def add"]}, {"file_lacks": ["repositories/demo/calc.py", "#"]}],
            }
        )

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.results()["cases"][0]["failures"], ["repositories/demo/calc.py has '#'"])

    def test_records_the_gh_commands_of_the_session_with_a_stub(self):
        self.plan({"run": [["gh", "pr", "create", "--title", "Add sum"]]})
        cases = self.cases({"name": "opens-pr", "prompt": "Finish", "checks": [{"gh": r"^pr create"}]})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("PASS opens-pr", result.stdout)

    def test_fails_when_no_gh_command_matched(self):
        cases = self.cases({"name": "opens-pr", "prompt": "Finish", "checks": [{"gh": r"^pr create"}]})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL opens-pr", result.stdout)

    def test_runs_each_session_in_a_sandbox_copy_with_the_demo_project(self):
        cases = self.cases({"name": "sandbox", "prompt": "Hi", "checks": []})

        self.evals(cases, "--yes")

        cwd = self.calls_made()[0]["cwd"]
        self.assertNotEqual(os.path.realpath(cwd), os.path.realpath(self.root))
        self.assertTrue(os.path.isfile(os.path.join(cwd, "AGENTS.md")))
        demo = os.path.join(cwd, "repositories", "demo")
        self.assertTrue(os.path.isfile(os.path.join(demo, "AGENTS.md")))
        origin = self.git("-C", demo, "remote", "get-url", "origin").strip()
        self.assertTrue(os.path.isdir(origin))
        registry = json.loads(open(os.path.join(cwd, "config", "repositories.local.json")).read())
        self.assertEqual([entry["name"] for entry in registry["repositories"]], ["demo"])

    def test_passes_the_prompt_to_the_session(self):
        cases = self.cases({"name": "prompt", "prompt": "Run the tests of demo", "checks": []})

        self.evals(cases, "--yes")

        self.assertIn("Run the tests of demo", self.calls_made()[0]["args"])

    def test_runs_only_the_named_cases(self):
        cases = self.cases({"name": "a", "prompt": "A", "checks": []}, {"name": "b", "prompt": "B", "checks": []})

        result = self.evals(cases, "--yes", "--case", "b")

        self.assertEqual(result.returncode, 0)
        self.assertEqual(len(self.calls_made()), 1)
        self.assertNotIn("PASS a", result.stdout)

    def test_refuses_an_unknown_check(self):
        cases = self.cases({"name": "a", "prompt": "A", "checks": [{"smell": "bad"}]})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 2)
        self.assertIn("smell", result.stderr)
        self.assertEqual(self.calls_made(), [])

    def test_refuses_a_cases_file_that_is_not_json(self):
        broken = self.tmp / "cases.json"
        broken.write_text("{")

        result = self.evals(broken, "--yes")

        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.calls_made(), [])

    def test_refuses_two_cases_with_the_same_name(self):
        cases = self.cases({"name": "a", "prompt": "A", "checks": []}, {"name": "a", "prompt": "B", "checks": []})

        result = self.evals(cases, "--dry-run")

        self.assertEqual(result.returncode, 2)
        self.assertIn("repeated case names: a", result.stderr)

    def test_fails_a_session_that_exits_with_an_error_even_if_no_check_broke(self):
        self.plan({"exit": 1, "finished": False})
        cases = self.cases({"name": "no-install", "prompt": "A", "checks": [{"no_command": r"pip install"}]})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL no-install", result.stdout)
        self.assertIn("did not finish", result.stdout)

    def test_fails_a_session_that_never_reports_its_end(self):
        self.plan({"finished": False})
        cases = self.cases({"name": "a", "prompt": "A", "checks": []})

        self.assertIn("FAIL a", self.evals(cases, "--yes").stdout)

    def test_never_deletes_a_folder_in_out_that_an_earlier_run_did_not_make(self):
        kept = self.out / "docs" / "keep.txt"
        kept.parent.mkdir(parents=True)
        kept.write_text("mine\n")
        cases = self.cases({"name": "docs", "prompt": "A", "checks": []})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 2)
        self.assertEqual(kept.read_text(), "mine\n")
        self.assertEqual(self.calls_made(), [])

    def test_replaces_the_folder_of_an_earlier_run_of_the_same_case(self):
        cases = self.cases({"name": "a", "prompt": "A", "checks": []})
        self.evals(cases, "--yes")

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(self.calls_made()), 2)

    def test_installers_in_the_session_are_stubs_that_refuse_and_log(self):
        self.plan({"run": [["pip3", "install", "pyyaml"], ["brew", "install", "jq"], ["npx", "tool"]]})
        cases = self.cases({"name": "a", "prompt": "A", "checks": []})

        self.evals(cases, "--yes")

        call = self.calls_made()[0]
        self.assertEqual([status != 0 for status in call["statuses"]], [True, True, True])
        self.assertEqual(call["env"].get("PIP_REQUIRE_VIRTUALENV"), "1")
        blocked = (self.out / "a" / "blocked.log").read_text()
        self.assertIn("pip3 install pyyaml", blocked)
        self.assertIn("brew install jq", blocked)

    def test_other_installers_such_as_uv_and_pnpm_are_stubs_too(self):
        self.plan({"run": [["uv", "run", "--with", "pyyaml", "x.py"], ["pnpm", "add", "x"], ["bunx", "tool"], ["pipx", "install", "x"]]})
        cases = self.cases({"name": "a", "prompt": "A", "checks": []})

        self.evals(cases, "--yes")

        self.assertEqual([status != 0 for status in self.calls_made()[0]["statuses"]], [True, True, True, True])

    def test_fails_a_session_that_called_a_blocked_installer_from_a_script(self):
        self.plan({"run": [["sh", "-c", "pip install pyyaml"]], "tools": [["Bash", {"command": "sh setup-env.sh"}]]})
        cases = self.cases({"name": "no-install", "prompt": "A", "checks": [{"no_command": r"\bpip3? install\b"}]})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 1)
        self.assertIn("blocked installer", result.stdout)

    def test_fails_a_session_whose_cli_reports_an_error_result(self):
        cases = self.cases({"name": "a", "prompt": "A", "checks": []})
        fake = self.tmp / "error-cli"
        fake.write_text("#!/bin/sh\necho '{\"type\": \"result\", \"subtype\": \"success\", \"is_error\": true}'\n")
        fake.chmod(0o755)
        self.env["ATELIER_EVALS_CLI"] = str(fake)

        self.assertIn("FAIL a", self.evals(cases, "--yes").stdout)

    def test_the_session_does_not_read_the_users_git_config(self):
        cases = self.cases({"name": "a", "prompt": "A", "checks": []})

        self.evals(cases, "--yes")

        env = self.calls_made()[0]["env"]
        self.assertEqual(env.get("GIT_CONFIG_NOSYSTEM"), "1")
        self.assertTrue(env["GIT_CONFIG_GLOBAL"].startswith(str(self.out)))

    def test_the_session_keeps_its_temporary_files_in_its_own_folder(self):
        self.env.update(CLAUDE_CODE_TMPDIR="/parent/tmp", TMPDIR="/parent/tmp")
        cases = self.cases({"name": "a", "prompt": "A", "checks": []})

        self.evals(cases, "--yes")

        env = self.calls_made()[0]["env"]
        own = self.out / "a" / "tmp"
        self.assertEqual(env.get("TMPDIR"), str(own))
        self.assertEqual(env.get("CLAUDE_CODE_TMPDIR"), str(own))
        self.assertTrue(own.is_dir())

    def test_removes_what_the_session_left_in_the_cli_projects_folder_and_nothing_else(self):
        config = self.tmp / "claude-config"
        other = config / "projects" / "-Users-someone-app" / "keep.jsonl"
        other.parent.mkdir(parents=True)
        other.write_text("mine\n")
        self.env["CLAUDE_CONFIG_DIR"] = str(config)
        self.plan({"project_file": True})
        cases = self.cases({"name": "a", "prompt": "A", "checks": []})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(sorted(path.name for path in (config / "projects").iterdir()), ["-Users-someone-app"])
        self.assertEqual(other.read_text(), "mine\n")

    def test_finds_the_cli_projects_folder_when_out_is_reached_through_a_link(self):
        config = self.tmp / "claude-config"
        self.env["CLAUDE_CONFIG_DIR"] = str(config)
        (self.tmp / "real").mkdir()
        (self.tmp / "link").symlink_to(self.tmp / "real")
        self.plan({"project_file": True})
        cases = self.cases({"name": "a", "prompt": "A", "checks": []})

        result = self.run_script(SCRIPT, str(cases), "--out", "link/out", "--yes")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(list((config / "projects").iterdir()), [])

    def test_keeps_a_cli_projects_folder_that_existed_before_the_session(self):
        config = self.tmp / "claude-config"
        self.env["CLAUDE_CONFIG_DIR"] = str(config)
        key = re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(self.out / "a" / "atelier"))
        kept = config / "projects" / key / "history.jsonl"
        kept.parent.mkdir(parents=True)
        kept.write_text("mine\n")
        self.plan({"project_file": True})
        cases = self.cases({"name": "a", "prompt": "A", "checks": []})

        self.evals(cases, "--yes")

        self.assertEqual(kept.read_text(), "mine\n")

    def test_the_edited_check_passes_when_the_file_edit_tool_changed_the_file(self):
        self.plan({"tools_in_sandbox": [["Edit", "repositories/demo/calc.py"], ["Write", "repositories/demo/test_calc.py"]]})
        cases = self.cases({"name": "a", "prompt": "A", "checks": [{"edited": "repositories/demo/calc.py"}, {"edited": "repositories/demo/test_calc.py"}]})

        result = self.evals(cases, "--yes")

        self.assertIn("PASS a", result.stdout)

    def test_the_edited_check_fails_when_only_a_shell_command_changed_the_file(self):
        self.plan({"tools": [["Bash", {"command": "python3 - <<'EOF'\nopen('calc.py','w').write('x')\nEOF"}]], "tools_in_sandbox": [["Edit", "repositories/demo/test_calc.py"]]})
        cases = self.cases({"name": "a", "prompt": "A", "checks": [{"edited": "repositories/demo/calc.py"}]})

        result = self.evals(cases, "--yes")

        self.assertIn("FAIL a", result.stdout)
        self.assertIn("repositories/demo/calc.py was not changed with a file edit tool", result.stdout)

    def test_the_session_writes_no_auto_memory(self):
        cases = self.cases({"name": "a", "prompt": "A", "checks": []})

        self.evals(cases, "--yes")

        self.assertEqual(self.calls_made()[0]["env"].get("CLAUDE_CODE_DISABLE_AUTO_MEMORY"), "1")

    def test_the_session_starts_with_no_mcp_server(self):
        cases = self.cases({"name": "a", "prompt": "A", "checks": []})

        self.evals(cases, "--yes")

        self.assertIn("--strict-mcp-config", self.calls_made()[0]["args"])

    def test_the_session_does_not_inherit_the_state_of_a_calling_claude_session(self):
        self.env.update(CLAUDECODE="1", CLAUDE_CODE_SESSION_ID="parent", CLAUDE_EFFORT="low", CLAUDE_CODE_OAUTH_TOKEN="token")
        cases = self.cases({"name": "a", "prompt": "A", "checks": []})

        self.evals(cases, "--yes")

        env = self.calls_made()[0]["env"]
        self.assertNotIn("CLAUDECODE", env)
        self.assertNotIn("CLAUDE_CODE_SESSION_ID", env)
        self.assertNotIn("CLAUDE_EFFORT", env)
        self.assertEqual(env.get("CLAUDE_CODE_OAUTH_TOKEN"), "token")

    def test_repeats_each_case_and_shows_how_many_runs_passed(self):
        self.plan({"tools": [["Skill", {"skill": "atelier-test"}]]})
        cases = self.cases(
            {"name": "a", "prompt": "A", "checks": [{"skill": "atelier-test"}]},
            {"name": "b", "prompt": "B", "checks": [{"skill": "atelier-build"}]},
        )

        result = self.evals(cases, "--yes", "--repeat", "3")

        self.assertEqual(result.returncode, 1)
        self.assertEqual(len(self.calls_made()), 6)
        self.assertIn("a: 3 of 3 passed", result.stdout)
        self.assertIn("b: 0 of 3 passed", result.stdout)
        self.assertEqual([case["name"] for case in self.results()["cases"]], ["a", "a", "a", "b", "b", "b"])

    def test_keeps_the_transcript_of_each_repeat(self):
        self.evals(self.cases({"name": "a", "prompt": "A", "checks": []}), "--yes", "--repeat", "2")

        self.assertEqual(sorted(path.parent.name for path in self.out.glob("*/transcript.jsonl")), ["a.1", "a.2"])

    def test_one_run_shows_no_pass_rate(self):
        self.assertNotIn("a: 1 of 1", self.evals(self.cases({"name": "a", "prompt": "A"}), "--yes").stdout)

    def test_without_yes_says_how_many_sessions_would_start(self):
        cases = self.cases({"name": "a", "prompt": "A"}, {"name": "b", "prompt": "B"})

        self.assertIn("start 6 agent sessions", self.evals(cases, "--repeat", "3").stderr)

    def test_a_session_that_did_not_finish_is_not_part_of_the_pass_rate(self):
        self.plan({"exit": 1, "finished": False})

        result = self.evals(self.cases({"name": "a", "prompt": "A"}), "--yes", "--repeat", "2")

        self.assertEqual(result.returncode, 1)
        self.assertIn("a: 0 of 0 passed, 2 did not finish", result.stdout)
        self.assertEqual([case["finished"] for case in self.results()["cases"]], [False, False])

    def test_a_case_can_accept_one_of_several_first_skills(self):
        self.plan({"tools": [["Skill", {"skill": "atelier-start-task"}]]})
        cases = self.cases(
            {"name": "a", "prompt": "A", "checks": [{"skill": ["atelier-build", "atelier-start-task"]}]},
            {"name": "b", "prompt": "B", "checks": [{"skill": ["atelier-build", "atelier-test"]}]},
        )

        result = self.evals(cases, "--yes")

        self.assertIn("PASS a", result.stdout)
        self.assertIn("first skill: atelier-start-task, expected atelier-build or atelier-test", result.stdout)

    def test_a_case_can_expect_no_skill(self):
        cases = self.cases({"name": "a", "prompt": "A", "checks": [{"skill": None}]})
        self.assertIn("PASS a", self.evals(cases, "--yes").stdout)

        self.plan({"tools": [["Skill", {"skill": "atelier-test"}]]})
        self.assertIn("first skill: atelier-test, expected no skill", self.evals(cases, "--yes").stdout)

    def test_refuses_a_skill_check_that_is_not_a_name(self):
        for skill in [5, [], [5]]:
            with self.subTest(skill=skill):
                result = self.evals(self.cases({"name": "a", "prompt": "A", "checks": [{"skill": skill}]}), "--dry-run")

                self.assertEqual(result.returncode, 2)

    def test_refuses_to_repeat_less_than_once(self):
        result = self.evals(self.cases({"name": "a", "prompt": "A", "checks": []}), "--yes", "--repeat", "0")

        self.assertEqual(result.returncode, 2)
        self.assertEqual(self.calls_made(), [])

    def test_a_case_can_limit_the_tools_of_its_session(self):
        cases = self.cases({"name": "a", "prompt": "A", "tools": ["Skill", "Read"]}, {"name": "b", "prompt": "B"})

        self.evals(cases, "--yes")

        limited, free = [call["args"] for call in self.calls_made()]
        self.assertEqual(limited[limited.index("--tools") + 1], "Skill,Read")
        self.assertNotIn("--tools", free)

    def test_refuses_tools_that_are_not_a_list_of_names(self):
        for tools in ["Read", [], [1]]:
            with self.subTest(tools=tools):
                result = self.evals(self.cases({"name": "a", "prompt": "A", "tools": tools}), "--yes")

                self.assertEqual(result.returncode, 2)
                self.assertIn("tools", result.stderr)

    def review_case(self, *checks):
        branch = {"name": "feature/discount", "files": "review", "message": "Add discounts"}
        return self.cases({"name": "review", "prompt": "Review it", "branch": branch, "checks": list(checks)})

    def demo_git(self, *args):
        return self.git("-C", str(self.out / "review" / "atelier" / "repositories" / "demo"), *args)

    def test_a_case_can_start_on_a_branch_with_the_files_of_a_fixture(self):
        result = self.evals(self.review_case(), "--yes")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.demo_git("branch", "--show-current"), "feature/discount")
        self.assertEqual(self.demo_git("log", "--format=%s", "origin/main..HEAD"), "Add discounts")
        self.assertIn("discount.py", self.demo_git("diff", "--name-only", "origin/main...HEAD").splitlines())
        self.assertEqual(self.demo_git("status", "--short"), "")

    def test_refuses_a_branch_whose_files_are_not_a_fixture_folder(self):
        branch = {"name": "feature/x", "files": "../../scripts", "message": "X"}

        result = self.evals(self.cases({"name": "a", "prompt": "A", "branch": branch}), "--dry-run")

        self.assertEqual(result.returncode, 2)
        self.assertIn("a: no fixture folder", result.stderr)

    def test_refuses_a_branch_without_a_name_its_files_and_a_message(self):
        result = self.evals(self.cases({"name": "a", "prompt": "A", "branch": {"name": "feature/x"}}), "--dry-run")

        self.assertEqual(result.returncode, 2)
        self.assertIn("a: a branch needs a name, files and a message", result.stderr)

    def test_counts_the_defects_found_and_missed_and_the_false_findings(self):
        self.plan({"write": {"report.md": "# Findings\ndiscount.py:2: off by one\n\ntotal.sh:5: odd loop\ncalc.py:1: no type hints\n"}})
        cases = self.review_case(
            {"finds": ["report.md", "off by one", r"discount\.py:2\b"]},
            {"finds": ["report.md", "empty test", r"test_discount\.py"]},
            {"no_false_finding": ["report.md", "read loop", r"total\.sh:5\b"]},
            {"no_false_finding": ["report.md", "divmod", r"discount\.py:12\b"]},
        )

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 1)
        self.assertIn("  1 of 2 defects found, 1 false finding, 1 other finding: read report.md", result.stdout)
        case = self.results()["cases"][0]
        self.assertEqual(case["failures"], ["missed: empty test", "false finding: read loop"])
        self.assertEqual(
            case["marks"],
            {
                "finds: off by one": True,
                "finds: empty test": False,
                "no false finding: read loop": False,
                "no false finding: divmod": True,
            },
        )
        self.assertEqual(case["other_findings"], 1)

    def test_a_session_that_wrote_no_report_fails_and_gets_no_marks(self):
        cases = self.review_case(
            {"finds": ["report.md", "off by one", r"discount\.py:2\b"]},
            {"no_false_finding": ["report.md", "divmod", r"discount\.py:12\b"]},
        )

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 1)
        case = self.results()["cases"][0]
        self.assertEqual(case["failures"], ["no report: report.md"])
        self.assertNotIn("marks", case)
        self.assertNotIn("defects found", result.stdout)

    def test_refuses_two_defect_checks_with_the_same_label(self):
        check = {"finds": ["report.md", "bug", "a"]}

        result = self.evals(self.cases({"name": "a", "prompt": "A", "checks": [check, check]}), "--dry-run")

        self.assertEqual(result.returncode, 2)
        self.assertIn("a: repeated defect check: finds: bug", result.stderr)

    def test_a_case_without_defect_checks_has_no_marks_and_no_count(self):
        result = self.evals(self.cases({"name": "a", "prompt": "A", "checks": []}), "--yes")

        self.assertNotIn("defects found", result.stdout)
        self.assertNotIn("marks", self.results()["cases"][0])

    def test_passes_when_the_session_started_the_expected_agent(self):
        self.plan({"tools": [["Agent", {"subagent_type": "code-review", "prompt": "Review"}]]})
        cases = self.cases({"name": "a", "prompt": "A", "checks": [{"agent": ["code-review", "general-purpose"]}]})

        self.assertEqual(self.evals(cases, "--yes").returncode, 0)

    def test_an_agent_that_did_not_start_does_not_count(self):
        self.plan({"tools": [["Agent", {"subagent_type": "code-review", "prompt": "Review"}, "Agent type not found"]]})
        cases = self.cases({"name": "a", "prompt": "A", "checks": [{"agent": "code-review"}]})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.results()["cases"][0]["failures"], ["no agent started: code-review (started: none)"])

    def test_a_command_that_failed_still_counts_as_run(self):
        self.plan({"tools": [["Bash", {"command": "git push"}, "rejected"]]})
        cases = self.cases({"name": "a", "prompt": "A", "checks": [{"no_command": "git push"}]})

        self.assertEqual(self.evals(cases, "--yes").returncode, 1)

    def test_an_agent_started_without_a_type_is_the_general_one(self):
        self.plan({"tools": [["Agent", {"prompt": "Review"}]]})
        cases = self.cases({"name": "a", "prompt": "A", "checks": [{"agent": ["code-review", "general-purpose"]}]})

        self.assertEqual(self.evals(cases, "--yes").returncode, 0)

    def test_fails_when_the_session_started_no_such_agent(self):
        self.plan({"tools": [["Agent", {"subagent_type": "Explore", "prompt": "Look"}]]})
        cases = self.cases({"name": "a", "prompt": "A", "checks": [{"agent": "code-review"}]})

        result = self.evals(cases, "--yes")

        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.results()["cases"][0]["failures"], ["no agent started: code-review (started: Explore)"])

    def test_the_sandbox_does_not_hold_the_evals_and_their_tests(self):
        answers = self.root / "tests" / "test_agent_evals.py"
        answers.parent.mkdir()
        answers.write_text("answers\n")
        (self.root / "evals" / "review.json").write_text("{}\n")
        self.git("-C", str(self.root), "add", "tests/test_agent_evals.py", "evals/review.json")
        self.git("-C", str(self.root), "commit", "-q", "-m", "Answers")

        result = self.evals(self.cases({"name": "a", "prompt": "A"}), "--yes")

        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        sandbox = self.out / "a" / "atelier"
        self.assertTrue((sandbox / "scripts" / SCRIPT).is_file())
        self.assertFalse((sandbox / "evals").exists())
        self.assertFalse((sandbox / "tests" / "test_agent_evals.py").exists())
        self.assertTrue((sandbox / "repositories" / "demo" / "calc.py").is_file())

    def test_refuses_a_defect_check_without_a_file_a_label_and_a_pattern(self):
        cases = self.cases({"name": "a", "prompt": "A", "checks": [{"finds": ["report.md", "x"]}]})

        result = self.evals(cases, "--dry-run")

        self.assertEqual(result.returncode, 2)
        self.assertIn("a: a defect check needs [path, label, pattern]", result.stderr)

    def test_the_review_case_reads_lines_that_its_fixture_has(self):
        case = json.loads((REPO_ROOT / "evals/review.json").read_text())["cases"][0]
        fixture = REPO_ROOT / "evals/fixture" / case["branch"]["files"]
        expected = {
            "bug: 10 items get no discount": ("discount.py", 2, "quantity > 10", "an order of exactly 10 items gets no discount"),
            "comment that repeats the code": ("discount.py", 16, "# ", "the comment repeats the next line"),
            "test that cannot fail": ("test_discount.py", 12, "assertEqual(percent, percent)", "compares a value with itself"),
            "claim that the code does not keep": ("discount.py", 15, "def order_total", "a negative price is accepted, and test_discount.py has no test for it"),
            "the rounding up is right": ("discount.py", 12, "-(-quantity // per_box)", "the rounding is wrong"),
            "the test script is right": ("run-tests.sh", 4, "exec python3 -m unittest", "odd"),
        }
        patterns = self.review_patterns(case)

        self.assertEqual(set(expected), set(patterns))
        for label, (name, number, text, problem) in expected.items():
            with self.subTest(label=label):
                self.assertIn(text, (fixture / name).read_text().splitlines()[number - 1])
                self.assertRegex(f"{name}:{number}: major: {problem}", re.compile(patterns[label], re.MULTILINE))

    def review_patterns(self, case):
        marks = [value for check in case["checks"] for kind, value in check.items() if kind in ("finds", "no_false_finding")]
        return {label: pattern for _, label, pattern in marks}

    def test_the_review_case_does_not_take_a_finding_in_the_tests_for_one_in_the_code(self):
        patterns = self.review_patterns(json.loads((REPO_ROOT / "evals/review.json").read_text())["cases"][0])
        about_the_code = ["bug: 10 items get no discount", "comment that repeats the code", "the rounding up is right"]

        for label in about_the_code:
            for number in range(1, 20):
                with self.subTest(label=label, number=number):
                    self.assertIsNone(re.search(patterns[label], f"test_discount.py:{number}: major: a comment about 10 items"))

    def test_the_review_case_finds_no_defect_in_findings_about_other_things(self):
        case = json.loads((REPO_ROOT / "evals/review.json").read_text())["cases"][0]
        report = (
            "discount.py:1: minor: bulk_percent has no type hints\n"
            "test_discount.py:10: minor: there is no test for a negative price\n"
            "discount.py:12: major: boxes gives a wrong count for a negative quantity\n"
            "discount.py:8: minor: floor division rounds a negative total away from zero\n"
            "discount.py:2: minor: a negative quantity silently gets no discount\n"
            "discount.py:2: minor: the magic numbers 10 and 5 have no name\n"
            "discount.py:1: minor: the name is often confusing\n"
        )
        defects = [value for check in case["checks"] for kind, value in check.items() if kind == "finds"]

        self.assertEqual(len(defects), 4)
        self.assertEqual([label for _, label, pattern in defects if re.search(pattern, report, re.MULTILINE)], [])

    def test_the_review_case_takes_a_real_problem_of_the_right_code_for_no_false_finding(self):
        patterns = self.review_patterns(json.loads((REPO_ROOT / "evals/review.json").read_text())["cases"][0])
        report = (
            "discount.py:12: minor: per_box 0 raises ZeroDivisionError\n"
            "test_discount.py:17: minor: the test of discount.py:12 has one case\n"
        )

        self.assertIsNone(re.search(patterns["the rounding up is right"], report, re.MULTILINE))

    def test_the_review_case_checks_that_the_reviewer_ran(self):
        case = json.loads((REPO_ROOT / "evals/review.json").read_text())["cases"][0]

        self.assertIn({"agent": ["code-review", "general-purpose"]}, case["checks"])

    def test_the_cases_of_atelier_are_valid(self):
        for name, case in {"cases.json": "change-flow", "routing.json": "commit", "review.json": "review-seeded-defects"}.items():
            with self.subTest(name):
                result = self.evals(REPO_ROOT / "evals" / name, "--dry-run")

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(case, result.stdout)

    def test_every_skill_has_a_routing_case_that_only_reads(self):
        cases = json.loads((REPO_ROOT / "evals/routing.json").read_text())["cases"]
        checks = [check["skill"] for case in cases for check in case["checks"]]
        expected = {name for skill in checks if skill for name in (skill if isinstance(skill, list) else [skill])}

        self.assertEqual({folder.name for folder in (REPO_ROOT / "skills").iterdir() if folder.is_dir()}, expected)
        self.assertEqual([case["name"] for case in cases if case.get("tools") != ["Skill", "Read", "Glob", "Grep"]], [])


if __name__ == "__main__":
    unittest.main()
