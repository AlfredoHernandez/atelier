import json
import shutil
import subprocess
import unittest

from support import WorkspaceTestCase
from test_key_rules import MAX_AGENTS_LINES

NOW = 1798452000
DAY = 24 * 60 * 60
RULE = """---
description: Swift
globs: "**/*.swift"
alwaysApply: false
paths:
  - "**/*.swift"
---

# Swift
"""


class DoctorFixture(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts", "setup.sh", "config/repositories.template.json", "config/roles.json", "config/hooks", "hooks")
        self.write("AGENTS.md", "# Workspace\n")
        self.write("CLAUDE.md", "@AGENTS.md\n@config/rules.local.md\n")
        self.write("rules/swift.md", RULE)
        (self.root / "skills").mkdir()
        self.assertEqual(self.run_script("../setup.sh").returncode, 0)
        self.env["ATELIER_NOW"] = str(NOW)
        self.note_backup(age_in_days=0)

    def note_backup(self, age_in_days):
        state = {"time": NOW - age_in_days * DAY, "folder": "/backups/atelier"}
        self.write(".state/backup.json", json.dumps(state))

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def doctor(self):
        return self.run_script("doctor.sh")

    def assert_healthy(self):
        result = self.doctor()
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def assert_reports(self, text):
        result = self.doctor()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn(text, result.stderr)

    def add_project(self, files=None, name="demo"):
        result = self.run_script("add-project.sh", self.make_remote(name=name, files=files))
        self.assertEqual(result.returncode, 0, result.stderr)

class DoctorTests(DoctorFixture):
    def test_passes_on_a_fresh_workspace(self):
        self.assertEqual(self.assert_healthy().stderr, "")

    def test_finds_its_own_folder_with_cdpath_set(self):
        (self.tmp / "elsewhere/scripts").mkdir(parents=True)
        self.env["CDPATH"] = str(self.tmp / "elsewhere")

        result = subprocess.run(
            ["bash", "scripts/doctor.sh"], cwd=str(self.root), env=self.env, capture_output=True, text=True
        )

        self.assertEqual((result.returncode, result.stderr), (0, ""))

    def test_the_atelier_command_finds_its_own_folder_with_cdpath_set(self):
        (self.tmp / "elsewhere/scripts").mkdir(parents=True)
        self.env["CDPATH"] = str(self.tmp / "elsewhere")

        result = subprocess.run(
            ["bash", "scripts/atelier.sh", "doctor"], cwd=str(self.root), env=self.env, capture_output=True, text=True
        )

        self.assertEqual((result.returncode, result.stderr), (0, ""))

    def test_passes_with_a_registered_project(self):
        self.add_project(files={"AGENTS.md": "# Demo\n"})

        self.assertEqual(self.assert_healthy().stderr, "")

    def test_only_warns_when_a_project_has_no_agents_file(self):
        self.add_project()
        (self.root / "repositories/demo/AGENTS.md").unlink()

        self.assertIn("demo has no AGENTS.md", self.assert_healthy().stderr)

    def test_warns_when_a_project_names_a_tracker_but_not_where_its_tickets_go(self):
        self.add_project(files={"AGENTS.md": "# Demo\n\n## Project commands\n\n- Tickets: plane\n"})

        self.assertIn("Tickets: plane, project ABC", self.assert_healthy().stderr)

    def test_does_not_warn_about_tickets_when_the_line_names_a_place_or_no_tracker(self):
        for name, value in {"placed": "plane, project ABC", "team": "linear, team Mobile", "untracked": "none"}.items():
            self.add_project(files={"AGENTS.md": f"# Demo\n\n## Project commands\n\n- Tickets: {value}\n"}, name=name)

        self.assertNotIn("Tickets", self.assert_healthy().stderr)

    def test_warns_when_the_place_after_the_tracker_is_empty(self):
        self.add_project(files={"AGENTS.md": "# Demo\n\n## Project commands\n\n- Tickets: plane, \n"})

        self.assertIn("Tickets: plane, project ABC", self.assert_healthy().stderr)

    def test_does_not_warn_about_no_tracker_with_a_space_after_it(self):
        self.add_project(files={"AGENTS.md": "# Demo\n\n## Project commands\n\n- Tickets: none \n"})

        self.assertNotIn("Tickets", self.assert_healthy().stderr)

    def test_reads_the_tickets_line_only_in_the_project_commands(self):
        self.add_project(files={"AGENTS.md": "# Demo\n\n## Notes\n\n- Tickets: plane\n"})

        self.assertNotIn("Tickets", self.assert_healthy().stderr)

    def test_warns_when_a_swift_project_does_not_format_on_commit(self):
        self.add_project(files={"AGENTS.md": "# Demo\n", "App.swift": "let a = 1\n"})
        hooks = list((self.root / "repositories").glob("*/.git/hooks/pre-commit"))
        self.assertEqual(len(hooks), 1)
        hooks[0].unlink()

        self.assertIn("swift-hook.sh --install", self.assert_healthy().stderr)

    def test_does_not_warn_when_another_hook_calls_the_formatter(self):
        self.add_project(files={"AGENTS.md": "# Demo\n", "App.swift": "let a = 1\n"})
        hook = next((self.root / "repositories").glob("*/.git/hooks/pre-commit"))
        hook.write_text("#!/bin/sh\necho mine\n'" + str(self.root) + "/scripts/swift-format-staged.sh'\n")

        self.assertNotIn("swift-hook.sh", self.assert_healthy().stderr)

    def test_does_not_warn_when_a_swift_project_has_the_hook(self):
        self.add_project(files={"AGENTS.md": "# Demo\n", "App.swift": "let a = 1\n"})

        self.assertNotIn("swift-hook.sh", self.assert_healthy().stderr)

    def test_reports_missing_hook_settings(self):
        for config in [".claude/settings.json", ".cursor/hooks.json"]:
            with self.subTest(config=config):
                path = self.root / config
                original = path.read_text()
                path.unlink()

                self.assert_reports(config)

                path.write_text(original)

    def test_reports_hook_settings_without_the_atelier_hooks(self):
        self.write(".claude/settings.json", '{"hooks": {}}')

        self.assert_reports(".claude/settings.json")

    def test_accepts_extra_hooks_and_settings(self):
        path = self.root / ".claude/settings.json"
        settings = json.loads(path.read_text())
        settings["model"] = "x"
        settings["hooks"]["PreToolUse"].insert(0, {"matcher": "Bash", "hooks": [{"type": "command", "command": "true"}]})
        path.write_text(json.dumps(settings))

        self.assert_healthy()

    def test_reports_disabled_hooks(self):
        path = self.root / ".claude/settings.json"
        settings = json.loads(path.read_text())
        settings["disableAllHooks"] = True
        path.write_text(json.dumps(settings))

        self.assert_reports("disableAllHooks")

    def test_reports_hooks_that_the_local_settings_disable(self):
        self.write(".claude/settings.local.json", '{"disableAllHooks": true}')

        self.assert_reports(".claude/settings.local.json has disableAllHooks")

    def test_accepts_local_settings_that_keep_the_hooks_on(self):
        self.write(".claude/settings.local.json", '{"disableAllHooks": false, "model": "x"}')

        self.assert_healthy()

    def change_claude_settings(self, change):
        path = self.root / ".claude/settings.json"
        settings = json.loads(path.read_text())
        change(settings["hooks"])
        path.write_text(json.dumps(settings))

    def test_reports_a_hook_command_that_only_contains_the_atelier_one(self):
        def never_run(hooks):
            for group in sum(hooks.values(), []):
                for hook in group["hooks"]:
                    hook["command"] = "true || " + hook["command"]

        self.change_claude_settings(never_run)

        self.assert_reports(".claude/settings.json is missing the Atelier hooks")

    def test_reports_a_matcher_that_lacks_only_monitor(self):
        def drop_monitor(hooks):
            matcher = hooks["PreToolUse"][0]["matcher"]
            self.assertIn("|Monitor|", matcher)
            hooks["PreToolUse"][0]["matcher"] = matcher.replace("|Monitor|", "|")

        self.change_claude_settings(drop_monitor)

        self.assert_reports(".claude/settings.json is missing the Atelier hooks")

    def test_reports_a_matcher_that_only_contains_the_atelier_one(self):
        def widen(hooks):
            hooks["PreToolUse"][0]["matcher"] = "x" + hooks["PreToolUse"][0]["matcher"]

        self.change_claude_settings(widen)

        self.assert_reports(".claude/settings.json is missing the Atelier hooks")

    def test_accepts_a_matcher_with_more_names_or_in_another_order(self):
        def reorder_and_add(hooks):
            names = hooks["PreToolUse"][0]["matcher"].split("|")
            hooks["PreToolUse"][0]["matcher"] = "|".join(["mcp__x__y", *reversed(names)])

        self.change_claude_settings(reorder_and_add)

        self.assert_healthy()

    def test_accepts_extra_keys_in_the_atelier_hooks(self):
        def add_keys(hooks):
            hooks["PreToolUse"][0]["hooks"][0]["timeout"] = 30
            hooks["PreToolUse"][0]["hooks"].append({"type": "command", "command": "true"})
            hooks["Stop"] = [{"hooks": [{"type": "command", "command": "true"}]}]

        self.change_claude_settings(add_keys)

        self.assert_healthy()

    def test_reports_a_cursor_hook_command_that_only_contains_the_atelier_one(self):
        path = self.root / ".cursor/hooks.json"
        settings = json.loads(path.read_text())
        for hook in sum(settings["hooks"].values(), []):
            hook["command"] = "true || " + hook["command"]
        path.write_text(json.dumps(settings))

        self.assert_reports(".cursor/hooks.json is missing the Atelier hooks")

    def test_reports_a_hook_that_cannot_run(self):
        (self.root / "hooks/atelier_hooks/policies.py").write_text("broken(")

        self.assert_reports("hooks/run.py")

    def test_reports_a_long_agents_file(self):
        self.write("AGENTS.md", "line\n" * MAX_AGENTS_LINES)

        self.assert_reports("AGENTS.md")

    def test_reports_a_claude_file_with_its_own_rules(self):
        self.write("CLAUDE.md", "@AGENTS.md\n@config/rules.local.md\nmore rules\n")

        self.assert_reports("CLAUDE.md")

    def test_reports_a_claude_file_that_does_not_import_the_local_rules(self):
        self.write("CLAUDE.md", "@AGENTS.md\n")

        self.assert_reports("CLAUDE.md")

    def test_reports_a_missing_link(self):
        (self.root / ".cursor/rules/swift.mdc").unlink()

        self.assert_reports(".cursor/rules/swift.mdc")

    def test_reports_a_link_left_behind_by_a_removed_rule(self):
        (self.root / "rules/swift.md").unlink()

        self.assert_reports(".claude/rules/swift.md")

    def test_reports_rule_globs_that_differ_from_paths(self):
        self.write("rules/swift.md", RULE.replace('  - "**/*.swift"', '  - "**/*.kt"'))

        self.assert_reports("rules/swift.md")

    def test_accepts_a_skill_with_name_description_and_valid_links(self):
        self.write("skills/demo/notes.md", "notes\n")
        self.write(
            "skills/demo/SKILL.md",
            "---\nname: demo\ndescription: Demo\n---\n[notes](notes.md#top) [web](https://example.invalid) [here](#x)\n",
        )

        self.assert_healthy()

    def test_reports_invalid_skills(self):
        cases = {
            "name": "---\nname: other\ndescription: Demo\n---\n",
            "description": "---\nname: demo\n---\ndescription: outside\n",
            "missing.md": "---\nname: demo\ndescription: Demo\n---\n[a](missing.md)\n",
        }
        for expected, content in cases.items():
            with self.subTest(expected=expected):
                self.write("skills/demo/SKILL.md", content)

                self.assert_reports(expected)

    def test_reports_a_skill_folder_without_skill_file(self):
        (self.root / "skills/empty").mkdir()

        self.assert_reports("SKILL.md")

    def test_reports_a_missing_or_invalid_registry(self):
        self.registry_path.write_text("not json")
        self.assert_reports("registry")

        self.registry_path.unlink()
        self.assert_reports("setup.sh")

    def test_reports_a_registered_project_that_is_not_cloned(self):
        self.add_project()
        shutil.rmtree(self.root / "repositories/demo")

        self.assert_reports("demo")

    def test_reports_a_project_folder_that_is_not_its_own_repo(self):
        self.add_project()
        shutil.rmtree(self.root / "repositories/demo/.git")
        self.git("init", "-q", str(self.root))

        self.assert_reports("demo")

    def test_reports_a_different_origin(self):
        self.add_project()
        self.git("-C", str(self.root / "repositories/demo"), "remote", "set-url", "origin", "elsewhere")

        self.assert_reports("origin")

    def set_default_branch(self, branch):
        entries = self.read_registry()
        entries[0]["default_branch"] = branch
        self.write_registry(entries)

    def test_reports_a_default_branch_that_origin_does_not_have(self):
        self.add_project(files={"AGENTS.md": "# Demo\n"})
        self.set_default_branch("develop")

        self.assert_reports("demo: origin has no branch 'develop'")

    def test_accepts_any_default_branch_for_an_empty_project(self):
        remote = self.tmp / "remotes" / "empty.git"
        self.git("init", "-q", "--bare", "-b", "trunk", str(remote))
        self.assertEqual(self.run_script("add-project.sh", str(remote)).returncode, 0)

        self.assertNotIn("branch", self.assert_healthy().stderr)

    def test_accepts_a_default_branch_when_the_clone_has_no_branches_of_origin(self):
        self.add_project(files={"AGENTS.md": "# Demo\n"})
        project = str(self.root / "repositories/demo")
        for ref in self.git("-C", project, "for-each-ref", "--format=%(refname)", "refs/remotes/origin").splitlines():
            self.git("-C", project, "update-ref", "--no-deref", "-d", ref)
        self.set_default_branch("develop")

        self.assert_healthy()

    def test_reports_a_path_outside_the_repositories_folder(self):
        self.write_registry(
            [{"name": "demo", "remote": "x", "path": "../demo", "default_branch": "main"}]
        )

        self.assert_reports("path")

    def test_reports_duplicated_names(self):
        entry = {"name": "demo", "remote": "x", "path": "repositories/demo", "default_branch": "main"}
        self.write_registry([entry, entry])

        self.assert_reports("duplicate")


if __name__ == "__main__":
    unittest.main()
