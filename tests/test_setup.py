import json
import os
import subprocess
import unittest

from support import WorkspaceTestCase

LINKS = {
    ".claude/agents": "../agents",
    ".cursor/agents": "../agents",
    ".claude/skills": "../skills",
    ".cursor/skills": "../skills",
    ".claude/rules/swift.md": "../../rules/swift.md",
    ".cursor/rules/swift.mdc": "../../rules/swift.md",
}

HOOK_CONFIGS = [".claude/settings.json", ".cursor/hooks.json"]
RISKY_COMMAND = {
    ".claude/settings.json": {
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": "git reset --hard"},
    },
    ".cursor/hooks.json": {
        "hook_event_name": "beforeShellExecution",
        "cursor_version": "1",
        "command": "git reset --hard",
    },
}


class SetupTests(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts", "setup.sh", "config/repositories.template.json", "config/roles.json", "config/hooks", "hooks")
        (self.root / "rules").mkdir()
        (self.root / "rules/swift.md").write_text("# Swift\n")
        (self.root / "skills").mkdir()

    def setup_workspace(self):
        return self.run_script("../setup.sh")

    def test_creates_the_local_folders_registry_and_links(self):
        result = self.setup_workspace()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.root / "repositories").is_dir())
        self.assertTrue((self.root / "memories/knowledge").is_dir())
        self.assertEqual(self.read_registry(), [])
        for link, target in LINKS.items():
            with self.subTest(link=link):
                self.assertEqual(os.readlink(self.root / link), target)

    def test_can_run_twice(self):
        self.setup_workspace()

        result = self.setup_workspace()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertFalse((self.root / "skills/skills").exists())

    def test_keeps_an_existing_registry(self):
        self.write_registry([{"name": "mine"}])

        self.setup_workspace()

        self.assertEqual(self.read_registry(), [{"name": "mine"}])

    def test_does_not_write_through_a_dangling_registry_symlink(self):
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        self.registry_path.symlink_to(self.tmp / "outside.json")

        self.setup_workspace()

        self.assertFalse((self.tmp / "outside.json").exists())

    def installed_commands(self, relative):
        def walk(node):
            if isinstance(node, dict):
                if "command" in node:
                    yield node["command"]
                node = list(node.values())
            if isinstance(node, list):
                for child in node:
                    yield from walk(child)

        return set(walk(json.loads((self.root / relative).read_text())))

    def test_installs_hooks_that_run_from_any_folder(self):
        self.setup_workspace()

        for config in HOOK_CONFIGS:
            with self.subTest(config=config):
                commands = self.installed_commands(config)
                self.assertEqual(len(commands), 1)
                result = subprocess.run(
                    commands.pop(),
                    shell=True,
                    cwd=str(self.tmp),
                    env=self.env,
                    input=json.dumps(RISKY_COMMAND[config]),
                    capture_output=True,
                    text=True,
                )

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('"ask"', result.stdout)

    def test_installed_hooks_do_nothing_if_the_workspace_moved(self):
        self.setup_workspace()
        command = self.installed_commands(".claude/settings.json").pop()
        (self.root / "hooks").rename(self.root / "moved")

        result = subprocess.run(command, shell=True, input="{}", capture_output=True, text=True)

        self.assertEqual((result.returncode, result.stdout), (0, ""))

    def test_keeps_existing_hook_settings_and_warns(self):
        for config in HOOK_CONFIGS:
            path = self.root / config
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('{"mine": true}')

        result = self.setup_workspace()

        self.assertEqual(result.returncode, 0, result.stderr)
        for config in HOOK_CONFIGS:
            self.assertEqual((self.root / config).read_text(), '{"mine": true}')
            self.assertIn(config, result.stderr)

    def test_refuses_a_folder_name_that_would_break_the_hook_command(self):
        renamed = self.tmp / "it's"
        self.root.rename(renamed)
        self.root = renamed

        result = self.setup_workspace()

        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / ".claude/settings.json").exists())

    def test_warns_and_keeps_files_that_are_in_the_way(self):
        (self.root / ".claude/skills").mkdir(parents=True)
        (self.root / ".cursor/rules").mkdir(parents=True)
        (self.root / ".cursor/rules/swift.mdc").write_text("mine")
        (self.root / ".cursor/skills").symlink_to("elsewhere")

        result = self.setup_workspace()

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / ".claude/skills").is_symlink())
        self.assertEqual((self.root / ".cursor/rules/swift.mdc").read_text(), "mine")
        self.assertEqual(os.readlink(self.root / ".cursor/skills"), "elsewhere")
        for path in [".claude/skills", ".cursor/rules/swift.mdc", ".cursor/skills"]:
            self.assertIn(path, result.stderr)


if __name__ == "__main__":
    unittest.main()
