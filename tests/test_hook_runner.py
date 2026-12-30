import json
import subprocess
import sys
import unittest

from support import REPO_ROOT, WorkspaceTestCase


PROTECTED_FILES = (
    "hooks/run.py",
    "hooks/atelier_hooks/policies.py",
    "hooks/new.py",
    ".claude/settings.json",
    ".claude/settings.local.json",
    ".cursor/hooks.json",
)


class RunnerTestCase(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("hooks")
        self.demo = self.root / "repositories/demo"
        self.demo.mkdir(parents=True)
        (self.demo / "AGENTS.md").write_text("# demo")
        self.code = str(self.demo / "App.swift")

    def run_hook(self, payload):
        raw = payload if isinstance(payload, str) else json.dumps(payload)
        return subprocess.run(
            [sys.executable, str(self.root / "hooks/run.py")],
            cwd=str(self.tmp),
            env=self.env,
            input=raw,
            capture_output=True,
            text=True,
        )

    def make_demo_repository(self):
        demo = str(self.demo)
        subprocess.run(["git", "init", "-q", "-b", "main", demo], env=self.env, check=True)
        subprocess.run(["git", "-C", demo, "commit", "-q", "--allow-empty", "-m", "Initial"], env=self.env, check=True)
        subprocess.run(["git", "-C", demo, "branch", "feature/x"], env=self.env, check=True)
        self.add_real_remote(demo)

    def add_real_remote(self, folder):
        address = "https://example.invalid/demo.git"
        subprocess.run(["git", "-C", folder, "remote", "add", "origin", address], env=self.env, check=True)

    def output(self, payload):
        result = self.run_hook(payload)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout.strip() else None


class ClaudeRunnerTests(RunnerTestCase):
    def payload(self, event, tool=None, tool_input=None, **extra):
        data = dict(hook_event_name=event, session_id="s1", cwd=str(self.root))
        data.update(extra)
        if tool:
            data.update(tool_name=tool, tool_input=tool_input)
        return data

    def pre(self, tool, tool_input, **extra):
        return self.output(self.payload("PreToolUse", tool, tool_input, **extra))

    def read_agents(self, **extra):
        path = str(self.demo / "AGENTS.md")
        self.assertIsNone(self.output(self.payload("PostToolUse", "Read", {"file_path": path}, **extra)))

    def decision(self, output):
        specific = output["hookSpecificOutput"]
        self.assertEqual(specific["hookEventName"], "PreToolUse")
        self.assertTrue(specific["permissionDecisionReason"])
        return specific["permissionDecision"]

    def test_stays_silent_for_a_safe_command(self):
        self.assertIsNone(self.pre("Bash", {"command": "ls"}))

    def test_asks_for_risky_git_that_loses_work(self):
        self.make_demo_repository()
        command = {"command": "git -C repositories/demo reset --hard"}
        self.assertIsNone(self.pre("Bash", command))

        subprocess.run(["git", "-C", str(self.demo), "add", "AGENTS.md"], env=self.env, check=True)

        self.assertEqual(self.decision(self.pre("Bash", command)), "ask")

    def test_lets_a_test_repository_in_the_temporary_folder_lose_work(self):
        self.git("init", "-q", str(self.tmp / "test"))
        (self.tmp / "test/new").write_text("new")

        self.assertIsNone(self.pre("Bash", {"command": "git clean -fdx"}, cwd=str(self.tmp / "test")))

    def test_rejects_a_forced_push(self):
        self.assertEqual(self.decision(self.pre("Bash", {"command": "git push --force"})), "deny")

    def test_a_comment_with_an_apostrophe_does_not_change_the_answer_for_a_push(self):
        self.make_demo_repository()
        comment = " # it's my branch"

        forced = self.pre("Bash", {"command": "git -C repositories/demo push --force origin main" + comment})
        plain = self.pre("Bash", {"command": "git -C repositories/demo push origin main" + comment})

        self.assertEqual(self.decision(forced), "deny")
        self.assertEqual(self.decision(plain), "ask")

    def test_checks_the_command_of_a_monitor_like_any_other(self):
        self.assertEqual(self.decision(self.pre("Monitor", {"command": "git push --force"})), "deny")
        self.assertIsNone(self.pre("Monitor", {"command": "ls"}))
        self.assertIsNone(self.pre("Monitor", {"description": "no command"}))

    def test_the_settings_template_sends_every_tool_that_runs_commands(self):
        settings = json.loads((REPO_ROOT / "config/hooks/claude-settings.template.json").read_text())

        tools = settings["hooks"]["PreToolUse"][0]["matcher"].split("|")

        self.assertLessEqual({"Bash", "Monitor"}, set(tools))

    def test_rejects_a_clean_of_ignored_files_in_the_workspace(self):
        for command in ("git clean -fdx", "cd config && git clean -fX", "git -C repositories clean -fdx"):
            with self.subTest(command=command):
                self.assertEqual(self.decision(self.pre("Bash", {"command": command})), "deny")

    def test_asks_before_a_clean_of_ignored_files_in_a_project(self):
        self.make_demo_repository()

        output = self.pre("Bash", {"command": "git -C repositories/demo clean -fdx"})

        self.assertEqual(self.decision(output), "ask")

    def test_looks_in_the_repository_before_a_command_that_can_lose_work(self):
        self.make_demo_repository()
        discard, delete = "git -C repositories/demo restore .", "git -C repositories/demo branch -D feature/x"

        self.assertIsNone(self.pre("Bash", {"command": discard}))
        self.assertIsNone(self.pre("Bash", {"command": delete}))

        demo = ["git", "-C", str(self.demo)]
        subprocess.run([*demo, "add", "AGENTS.md"], env=self.env, check=True)
        subprocess.run([*demo, "switch", "-q", "feature/x"], env=self.env, check=True)
        subprocess.run([*demo, "commit", "-q", "-m", "Only here"], env=self.env, check=True)
        (self.demo / "AGENTS.md").write_text("changed")

        self.assertEqual(self.decision(self.pre("Bash", {"command": discard})), "deny")
        self.assertEqual(self.decision(self.pre("Bash", {"command": delete})), "ask")

    def test_rejects_scheduling_a_prompt_that_only_the_user_may_type(self):
        for tool, tool_input in (
            ("ScheduleWakeup", {"delaySeconds": 60, "prompt": "release demo patch"}),
            ("CronCreate", {"cron": "1 1 * * *", "prompt": "yes"}),
        ):
            with self.subTest(tool=tool):
                self.assertEqual(self.decision(self.pre(tool, tool_input)), "deny")

    def test_stays_silent_for_other_scheduled_prompts(self):
        self.assertIsNone(self.pre("ScheduleWakeup", {"delaySeconds": 60, "prompt": "check the deploy"}))
        self.assertIsNone(self.pre("ScheduleWakeup", {"stop": True}))

    def test_asks_before_publishing(self):
        self.make_demo_repository()

        self.assertEqual(self.decision(self.pre("Bash", {"command": "git -C repositories/demo push"})), "ask")

    def test_lets_the_task_branch_and_its_pr_go_out_without_asking(self):
        self.make_demo_repository()

        for command in [
            "git -C repositories/demo push -u origin feature/x:refs/heads/feature/x",
            "gh pr create --fill",
        ]:
            with self.subTest(command=command):
                self.assertIsNone(self.pre("Bash", {"command": command}))

    def test_asks_before_pushing_the_default_branch_of_a_project(self):
        self.make_demo_repository()

        output = self.pre("Bash", {"command": "git -C repositories/demo push origin main"})

        self.assertEqual(self.decision(output), "ask")

    def test_asks_before_pushing_a_task_branch_that_does_not_exist(self):
        self.make_demo_repository()

        output = self.pre("Bash", {"command": "git -C repositories/demo push origin feature/missing:refs/heads/feature/missing"})

        self.assertEqual(self.decision(output), "ask")

    def test_denies_an_app_pr_that_says_nothing_about_its_media(self):
        (self.demo / "AGENTS.md").write_text("## Project commands\n\n- Platform: ios\n")
        command = "(cd repositories/demo && gh pr create --body Fix)"

        self.assertEqual(self.decision(self.pre("Bash", {"command": command})), "deny")

    def test_denies_an_admin_merge(self):
        self.assertEqual(self.decision(self.pre("Bash", {"command": "gh pr merge 12 --admin"})), "deny")

    def test_denies_a_commit_that_skips_the_project_hooks(self):
        self.assertEqual(self.decision(self.pre("Bash", {"command": "git commit -n -m 'Fix the list'"})), "deny")

    def test_denies_simctl_on_whichever_simulator_is_booted(self):
        self.assertEqual(self.decision(self.pre("Bash", {"command": "xcrun simctl erase booted"})), "deny")

    def test_asks_before_connected_tests_that_name_no_device(self):
        self.assertEqual(self.decision(self.pre("Bash", {"command": "./gradlew connectedDebugAndroidTest"})), "ask")

    def test_deny_wins_over_ask(self):
        command = 'git reset --hard && git commit -m "Made by Claude"'

        self.assertEqual(self.decision(self.pre("Bash", {"command": command})), "deny")

    def test_every_edit_tool_needs_the_agents_file(self):
        for tool, key in [
            ("Edit", "file_path"),
            ("Write", "file_path"),
            ("MultiEdit", "file_path"),
            ("NotebookEdit", "notebook_path"),
        ]:
            with self.subTest(tool=tool):
                self.assertEqual(self.decision(self.pre(tool, {key: self.code})), "deny")

    def test_reading_the_agents_file_unlocks_edits(self):
        self.read_agents()

        self.assertIsNone(self.pre("Edit", {"file_path": self.code}))
        self.assertIsNotNone(self.pre("Edit", {"file_path": self.code}, agent_id="sub1"))

    def test_compaction_and_clear_lock_edits_again(self):
        for source, locked in [("compact", True), ("clear", True), ("resume", False)]:
            with self.subTest(source=source):
                self.read_agents()

                self.output(self.payload("SessionStart", source=source))

                self.assertEqual(self.pre("Edit", {"file_path": self.code}) is not None, locked)

    def write_unattended_request(self):
        folder = self.root / ".state/unattended"
        folder.mkdir(parents=True, exist_ok=True)
        request = folder / "pending.json"
        request.write_text(json.dumps({"project": "demo", "features": [{"name": "Sort", "done": "sorted by name"}]}))
        return self.output(self.payload("PostToolUse", "Write", {"file_path": str(request)}))

    def context(self, output, event):
        specific = output["hookSpecificOutput"]
        self.assertEqual(specific["hookEventName"], event)
        return specific["additionalContext"]

    def test_shows_an_unattended_request_to_the_user(self):
        output = self.write_unattended_request()

        self.assertIn("Answer yes", output["systemMessage"])
        self.assertIn("Sort (done: sorted by name)", self.context(output, "PostToolUse"))

    def test_the_users_yes_turns_unattended_mode_on_until_the_session_ends(self):
        self.write_unattended_request()

        output = self.output(self.payload("UserPromptSubmit", prompt="sí"))

        line = self.context(output, "UserPromptSubmit")
        self.assertIn("Unattended mode on until", line)
        self.assertEqual(output["systemMessage"], line)
        self.assertEqual(self.context(self.output(self.payload("SessionStart", source="compact")), "SessionStart"), line)

        self.assertIsNone(self.output(self.payload("SessionEnd", reason="prompt_input_exit")))

        self.assertIsNone(self.output(self.payload("SessionStart", source="compact")))
        self.assertEqual(list((self.root / ".state/unattended").iterdir()), [])

    def test_clearing_the_context_ends_unattended_mode(self):
        self.write_unattended_request()
        self.output(self.payload("UserPromptSubmit", prompt="yes"))

        self.assertIsNone(self.output(self.payload("SessionStart", source="clear")))
        self.assertIsNone(self.output(self.payload("SessionStart", source="compact")))

    def test_another_message_cancels_the_unattended_request(self):
        self.write_unattended_request()

        output = self.output(self.payload("UserPromptSubmit", prompt="wait, change the second one"))

        self.assertIn("cancelled", self.context(output, "UserPromptSubmit"))

    def test_a_plain_message_says_nothing(self):
        self.assertIsNone(self.output(self.payload("UserPromptSubmit", prompt="hello")))

    def test_only_hooks_write_the_unattended_state(self):
        path = str(self.root / ".state/unattended/active.json")

        self.assertEqual(self.decision(self.pre("Write", {"file_path": path})), "deny")

    BRANCH_PUSH = "git -C repositories/demo push -u origin release/1.2.4:refs/heads/release/1.2.4"
    TAG_PUSH = "git -C repositories/demo push origin refs/tags/v1.2.4:refs/tags/v1.2.4"

    def prompt(self, text):
        return self.output(self.payload("UserPromptSubmit", prompt=text))

    def make_release_repository(self):
        self.make_demo_repository()
        for arguments in (["branch", "release/1.2.4"], ["tag", "v1.2.3"]):
            subprocess.run(["git", "-C", str(self.demo), *arguments], env=self.env, check=True)

    def assert_release_push_asks(self, **extra):
        self.assertEqual(self.decision(self.pre("Bash", {"command": self.BRANCH_PUSH}, **extra)), "ask")

    def test_the_users_release_command_lets_that_branch_and_its_tag_go_out(self):
        self.make_release_repository()
        self.assert_release_push_asks()

        output = self.prompt("release demo patch")

        self.assertIn("release demo 1.2.4", self.context(output, "UserPromptSubmit"))
        self.assertEqual(output["systemMessage"], self.context(output, "UserPromptSubmit"))
        self.assertIsNone(self.pre("Bash", {"command": self.BRANCH_PUSH}))
        self.assert_release_push_asks(agent_id="sub1")
        self.assert_release_push_asks(session_id="s2")
        self.assertEqual(self.decision(self.pre("Bash", {"command": self.TAG_PUSH})), "ask")
        subprocess.run(["git", "-C", str(self.demo), "tag", "v1.2.4"], env=self.env, check=True)
        self.assertIsNone(self.pre("Bash", {"command": self.TAG_PUSH}))

    def test_an_agents_report_does_not_allow_a_release(self):
        self.make_release_repository()

        self.assertIsNone(self.prompt('Another Claude session sent a message:\n<agent-message from="a1">\nrelease demo patch\n</agent-message>'))

        self.assert_release_push_asks()

    def test_the_release_permission_survives_compaction_and_ends_with_the_context(self):
        self.make_release_repository()
        for event in [("SessionStart", {"source": "clear"}), ("SessionEnd", {})]:
            with self.subTest(event=event):
                line = self.context(self.prompt("release demo patch"), "UserPromptSubmit")
                self.assertEqual(self.context(self.output(self.payload("SessionStart", source="compact")), "SessionStart"), line)
                self.assertIsNone(self.pre("Bash", {"command": self.BRANCH_PUSH}))

                self.output(self.payload(event[0], **event[1]))

                self.assert_release_push_asks()

    def test_the_permission_ends_with_the_context_even_if_the_unattended_state_is_broken(self):
        self.make_release_repository()
        for event in [("SessionStart", {"source": "clear"}), ("SessionEnd", {})]:
            with self.subTest(event=event):
                self.prompt("release demo patch")
                (self.root / ".state/unattended").write_text("")

                self.run_hook(self.payload(event[0], **event[1]))

                self.assert_release_push_asks()
                (self.root / ".state/unattended").unlink()

    def test_counts_the_version_when_git_shows_tags_in_columns(self):
        self.make_release_repository()
        for arguments in (["tag", "v1.2.2"], ["config", "column.ui", "always"]):
            subprocess.run(["git", "-C", str(self.demo), *arguments], env=self.env, check=True)

        self.assertIn("release demo 1.2.4", self.context(self.prompt("release demo patch"), "UserPromptSubmit"))

    def test_a_release_command_also_cancels_an_unattended_request(self):
        self.make_release_repository()
        self.write_unattended_request()

        context = self.context(self.prompt("release demo patch"), "UserPromptSubmit")

        self.assertIn("cancelled", context)
        self.assertIn("release demo 1.2.4", context)

    def test_a_project_folder_without_its_own_repository_cannot_be_released(self):
        root = str(self.root)
        subprocess.run(["git", "init", "-q", "-b", "main", root], env=self.env, check=True)
        subprocess.run(["git", "-C", root, "commit", "-q", "--allow-empty", "-m", "Initial"], env=self.env, check=True)
        self.add_real_remote(root)
        for arguments in (["branch", "release/1.2.4"], ["tag", "v1.2.3"]):
            subprocess.run(["git", "-C", root, *arguments], env=self.env, check=True)

        for command in ["release demo patch", "release demo 1.2.4"]:
            with self.subTest(command=command):
                self.assertIn("no project", self.context(self.prompt(command), "UserPromptSubmit"))
                self.assert_release_push_asks()

    def test_the_permission_does_not_reach_ateliers_repository_when_the_project_loses_its_own(self):
        self.make_release_repository()
        self.prompt("release demo patch")
        self.assertIsNone(self.pre("Bash", {"command": self.BRANCH_PUSH}))

        (self.demo / ".git").rename(self.root / ".git")

        self.assert_release_push_asks()

    def test_unattended_mode_never_releases(self):
        self.make_release_repository()
        self.prompt("release demo patch")
        self.write_unattended_request()

        self.assertIn("Unattended mode on", self.context(self.prompt("yes"), "UserPromptSubmit"))

        self.assert_release_push_asks()
        self.assertIn("unattended mode", self.context(self.prompt("release demo patch"), "UserPromptSubmit"))
        self.assert_release_push_asks()
        line = self.context(self.output(self.payload("SessionStart", source="compact")), "SessionStart")
        self.assertIn("Unattended mode on", line)
        self.assertNotIn("asked to release", line)

    def test_a_broken_release_state_still_rejects_a_forced_push(self):
        (self.root / ".state").mkdir(exist_ok=True)
        (self.root / ".state/release").write_text("")

        self.assertEqual(self.decision(self.pre("Bash", {"command": "git push --force origin main"})), "deny")

    def test_a_restored_line_shows_no_empty_message(self):
        self.make_release_repository()
        self.prompt("release demo patch")

        self.assertNotIn("systemMessage", self.output(self.payload("SessionStart", source="compact")))

    def test_a_forced_push_of_the_release_branch_is_rejected(self):
        self.make_release_repository()
        self.prompt("release demo patch")

        output = self.pre("Bash", {"command": self.BRANCH_PUSH.replace("push", "push --force")})

        self.assertEqual(self.decision(output), "deny")

    def test_only_hooks_write_the_release_permission(self):
        path = str(self.root / ".state/release/s1.json")

        self.assertEqual(self.decision(self.pre("Write", {"file_path": path})), "deny")

    def test_only_hooks_write_which_agents_files_were_read(self):
        path = str(self.root / ".state/agents-read/s1/a1/demo")

        self.assertEqual(self.decision(self.pre("Write", {"file_path": path})), "deny")

    def test_asks_before_changing_the_hooks_or_their_settings(self):
        for path in PROTECTED_FILES:
            with self.subTest(path=path):
                self.assertEqual(self.decision(self.pre("Edit", {"file_path": str(self.root / path)})), "ask")

    def test_asks_before_changing_settings_that_are_a_link_to_another_folder(self):
        elsewhere = self.tmp / "dotfiles.json"
        elsewhere.write_text("{}")
        (self.root / ".claude").mkdir()
        (self.root / ".claude/settings.json").symlink_to(elsewhere)

        output = self.pre("Write", {"file_path": str(self.root / ".claude/settings.json")})

        self.assertEqual(self.decision(output) if output else None, "ask")

    def test_asks_before_changing_settings_in_a_folder_that_is_a_link(self):
        (self.tmp / "dotfiles").mkdir()
        (self.root / ".claude").symlink_to(self.tmp / "dotfiles")

        for path in (self.root / ".claude/settings.json", self.tmp / "dotfiles/settings.json"):
            with self.subTest(path=path.parent.name):
                output = self.pre("Write", {"file_path": str(path)})

                self.assertEqual(self.decision(output) if output else None, "ask")

    def test_reading_the_agents_file_reminds_the_agent_of_the_project_memory(self):
        memory = self.root / "memories/knowledge/demo/MEMORY.md"
        memory.parent.mkdir(parents=True)
        memory.write_text("# Memory\n")

        output = self.output(self.payload("PostToolUse", "Read", {"file_path": str(self.demo / "AGENTS.md")}))

        self.assertEqual(output["hookSpecificOutput"]["hookEventName"], "PostToolUse")
        self.assertIn("memories/knowledge/demo/MEMORY.md", output["hookSpecificOutput"]["additionalContext"])
        self.assertNotIn("systemMessage", output)

    def memory_reminder_for(self, **extra):
        notes = self.root / "memories/knowledge/demo"
        notes.mkdir(parents=True)
        (notes / "MEMORY.md").write_text("# Memory\n")
        (notes / "handoff-pay.md").write_text("---\nexpires: 2000-01-01\n---\n")
        payload = self.payload("PostToolUse", "Read", {"file_path": str(self.demo / "AGENTS.md")}, **extra)
        return self.output(payload)["hookSpecificOutput"]["additionalContext"]

    def test_the_reminder_names_a_handoff_that_expired_before_today(self):
        self.assertIn("memories/knowledge/demo/handoff-pay.md", self.memory_reminder_for())

    def test_a_called_agent_gets_the_short_reminder_of_the_project_memory(self):
        context = self.memory_reminder_for(agent_id="sub1")

        self.assertIn("never put one in a commit", context)
        self.assertNotIn("with the file read tool", context)

    def test_tells_a_session_that_another_one_works_in_the_same_project(self):
        self.read_agents()
        self.read_agents(session_id="s2")
        self.assertIsNone(self.pre("Edit", {"file_path": self.code}))

        output = self.pre("Edit", {"file_path": self.code}, session_id="s2")

        self.assertEqual(list(output), ["hookSpecificOutput"])
        self.assertEqual(sorted(output["hookSpecificOutput"]), ["additionalContext", "hookEventName"])
        self.assertIn("another session worked on this checkout", self.context(output, "PreToolUse"))
        self.assertIsNone(self.pre("Edit", {"file_path": self.code}, session_id="s2"))

    def test_tells_it_when_the_other_session_reads_the_agents_file(self):
        self.read_agents()
        self.pre("Edit", {"file_path": self.code})

        output = self.output(self.payload("PostToolUse", "Read", {"file_path": str(self.demo / "AGENTS.md")}, session_id="s2"))

        self.assertIn("another session worked on this checkout", self.context(output, "PostToolUse"))
        self.assertNotIn("systemMessage", output)

    def test_a_commit_in_a_project_tells_the_next_session(self):
        self.make_demo_repository()
        self.pre("Bash", {"command": "git commit --allow-empty -m Work"}, cwd=str(self.demo))

        output = self.output(self.payload("PostToolUse", "Read", {"file_path": str(self.demo / "AGENTS.md")}, session_id="s2"))

        self.assertIn("on branch main", self.context(output, "PostToolUse"))

    def test_lets_the_other_files_of_the_workspace_and_a_clone_of_atelier_change(self):
        (self.root / "repositories/atelier").mkdir()
        agents = self.root / "repositories/atelier/AGENTS.md"
        agents.write_text("# atelier")
        self.assertIsNone(self.output(self.payload("PostToolUse", "Read", {"file_path": str(agents)})))

        for path in (
            "repositories/atelier/hooks/run.py",
            "repositories/atelier/.claude/settings.json",
            "config/hooks/claude-settings.template.json",
            ".claude/notes.json",
            "hooks-notes.txt",
        ):
            with self.subTest(path=path):
                self.assertIsNone(self.pre("Write", {"file_path": str(self.root / path)}))

    def test_resolves_relative_paths_from_the_working_folder(self):
        output = self.pre("Edit", {"file_path": "App.swift"}, cwd=str(self.demo))

        self.assertEqual(self.decision(output), "deny")

    def test_a_broken_payload_fails_without_blocking(self):
        for payload in ["not json", "[]"]:
            with self.subTest(payload=payload):
                self.assertEqual(self.run_hook(payload).returncode, 1)


class CursorRunnerTests(RunnerTestCase):
    def payload(self, event, **extra):
        return dict(
            hook_event_name=event,
            session_id="s1",
            conversation_id="s1",
            cursor_version="2026.11.22",
            workspace_roots=[str(self.root)],
            **extra
        )

    def tool(self, event, name, tool_input):
        return self.output(self.payload(event, tool_name=name, tool_input=tool_input))

    def shell(self, command, cwd=""):
        return self.output(self.payload("beforeShellExecution", command=command, cwd=cwd))

    def test_answers_an_empty_object_when_there_is_nothing_to_say(self):
        self.assertEqual(self.shell("ls"), {})
        self.assertEqual(self.output(self.payload("sessionStart")), {})

    def test_asks_for_risky_git(self):
        self.make_demo_repository()

        output = self.shell("git clean -f", cwd=str(self.demo))

        self.assertEqual(output["permission"], "ask")
        self.assertEqual(output["user_message"], output["agent_message"])

    def test_asks_before_publishing(self):
        self.make_demo_repository()

        self.assertEqual(self.shell("git push", cwd=str(self.demo))["permission"], "ask")

    def test_a_comment_with_an_apostrophe_does_not_change_the_answer_for_a_push(self):
        self.make_demo_repository()
        comment = " # it's my branch"

        forced = self.shell("git push --force origin main" + comment, cwd=str(self.demo))
        plain = self.shell("git push origin main" + comment, cwd=str(self.demo))

        self.assertEqual(forced["permission"], "deny")
        self.assertEqual(plain["permission"], "ask")

    def test_denies_an_app_pr_that_says_nothing_about_its_media(self):
        (self.demo / "AGENTS.md").write_text("## Project commands\n\n- Platform: ios\n")
        command = "(cd repositories/demo && gh pr create --body Fix)"

        self.assertEqual(self.shell(command)["permission"], "deny")

    def test_denies_an_admin_merge(self):
        self.assertEqual(self.shell("gh pr merge 12 --admin")["permission"], "deny")

    def test_denies_a_push_that_skips_the_project_hooks(self):
        self.assertEqual(self.shell("git push --no-verify origin feature/x")["permission"], "deny")

    def test_denies_simctl_on_whichever_simulator_is_booted(self):
        self.assertEqual(self.shell("xcrun simctl install booted Demo.app")["permission"], "deny")

    def test_lets_the_task_branch_and_its_pr_go_out_without_asking(self):
        self.make_demo_repository()

        self.assertEqual(self.shell("git push -u origin feature/x:refs/heads/feature/x", cwd=str(self.demo)), {})
        self.assertEqual(self.shell("gh pr create --fill"), {})

    def test_leaves_shell_decisions_to_the_shell_event(self):
        self.assertEqual(self.tool("preToolUse", "Shell", {"command": "git reset --hard", "cwd": ""}), {})

    def test_reads_message_files_from_the_workspace_when_cwd_is_empty(self):
        (self.root / "message.txt").write_text("Co-Authored-By: A\n")

        self.assertEqual(self.shell("git commit -F message.txt")["permission"], "deny")

    def test_writing_and_deleting_need_the_agents_file(self):
        for name, key in [("Write", "file_path"), ("Delete", "file_path"), ("Delete", "path")]:
            with self.subTest(name=name, key=key):
                output = self.tool("preToolUse", name, {key: self.code})

                self.assertEqual(output["permission"], "deny")

    def test_the_unattended_state_can_be_deleted_but_not_written(self):
        path = str(self.root / ".state/unattended/active.json")

        self.assertEqual(self.tool("preToolUse", "Write", {"file_path": path})["permission"], "deny")
        self.assertEqual(self.tool("preToolUse", "Delete", {"path": path}), {})

    def test_rejects_changing_the_hooks_because_a_question_does_not_stop_an_edit(self):
        for path in PROTECTED_FILES:
            for tool in ("Write", "Delete"):
                with self.subTest(path=path, tool=tool):
                    output = self.tool("preToolUse", tool, {"file_path": str(self.root / path)})

                    self.assertEqual(output["permission"] if output else None, "deny")
                    self.assertIn("the user makes this change", output["agent_message"])

    def test_says_nothing_about_another_session_but_notes_the_work(self):
        agents = {"file_path": str(self.demo / "AGENTS.md")}
        self.tool("postToolUse", "Read", agents)
        self.tool("preToolUse", "Write", {"file_path": self.code})
        other = self.payload("postToolUse", tool_name="Read", tool_input=agents)
        other.update(session_id="s2", conversation_id="s2")

        self.assertEqual(self.output(other), {})
        self.assertTrue(list((self.root / ".state/checkout-sessions/demo").glob("*.json")))

    def test_reading_the_agents_file_unlocks_edits_until_compaction(self):
        self.tool("postToolUse", "Read", {"file_path": str(self.demo / "AGENTS.md")})
        self.assertEqual(self.tool("preToolUse", "Write", {"file_path": self.code}), {})

        self.output(self.payload("preCompact"))

        self.assertEqual(self.tool("preToolUse", "Write", {"file_path": self.code})["permission"], "deny")


if __name__ == "__main__":
    unittest.main()
