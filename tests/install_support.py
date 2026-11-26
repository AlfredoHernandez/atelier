import json
import os
import subprocess

from support import WorkspaceTestCase

AGENTS = ["babysit", "code-review"]


class InstallFixture(WorkspaceTestCase):
    chooses_favorite = True

    def setUp(self):
        super().setUp()
        self.install(
            "scripts", "setup.sh", "config/repositories.template.json", "config/roles.json", "config/hooks", "hooks"
        )
        (self.root / "skills").mkdir()
        for name in AGENTS:
            self.add_agent(name)
        if self.chooses_favorite:
            # Keeps setup from asking a second question in terminal tests.
            self.write_favorite("claude")

    def write_favorite(self, name):
        path = self.root / "config/open.local.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({"favorite": name}))

    def add_agent(self, name):
        path = self.root / "agents" / (name + ".md")
        path.parent.mkdir(exist_ok=True)
        path.write_text("---\nname: " + name + "\ndescription: Test\n---\n")

    def setup_with(self, *args, answers=""):
        return subprocess.run(
            [str(self.root / "setup.sh"), *args],
            cwd=str(self.tmp),
            env=self.env,
            input=answers,
            capture_output=True,
            text=True,
        )

    def setup_in_terminal(self, typed, *args):
        keyboard, terminal = os.openpty()
        self.addCleanup(os.close, keyboard)
        self.addCleanup(os.close, terminal)
        os.write(keyboard, typed.encode())
        return subprocess.run(
            [str(self.root / "setup.sh"), *args],
            cwd=str(self.tmp),
            env=self.env,
            stdin=terminal,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def install_agents(self):
        result = self.setup_with("--install-agents")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    @property
    def home_agents(self):
        return self.home / ".claude/agents"

    def home_file(self, name):
        return self.home_agents / (name + ".md")

    def target(self, name):
        return str(self.root / "agents" / (name + ".md"))

    def assert_linked(self, name):
        self.assertEqual(os.readlink(self.home_file(name)), self.target(name))

    def write_home_file(self, name, content="mine\n"):
        self.home_agents.mkdir(parents=True, exist_ok=True)
        self.home_file(name).write_text(content)

    @property
    def record_path(self):
        return self.root / "config/installed-agents.local.json"

    def write_record(self, content):
        self.record_path.parent.mkdir(parents=True, exist_ok=True)
        self.record_path.write_text(content)

    def recorded(self):
        return json.loads(self.record_path.read_text())["agents"]
