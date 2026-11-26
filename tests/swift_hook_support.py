import json
import subprocess

from support import WorkspaceTestCase

SHARED_VERSION = "6.2"

# Records each call and marks the files, so that no test depends on the installed SwiftFormat.
FAKE_FORMATTER = """#!/usr/bin/env python3
import json, os, sys

arguments = sys.argv[1:]
config = ""
if "--config" in arguments:
    config = open(arguments[arguments.index("--config") + 1]).read()
with open(os.environ["FORMATTER_LOG"], "a") as log:
    log.write(json.dumps({"arguments": " ".join(arguments), "config": config}) + "\\n")
if "--lint" in arguments:
    sys.exit(0 if "// formatted" in sys.stdin.read() else 1)
for argument in arguments:
    if argument.startswith("./"):
        with open(argument, "a") as file:
            file.write("// formatted\\n")
"""


class SwiftHookFixture(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts", "config/swift")
        self.fake_bin = self.tmp / "bin"
        self.fake_bin.mkdir()
        self.log = self.tmp / "formatter.log"
        # Without the user's folders, so that the real SwiftFormat is never found.
        self.env["PATH"] = str(self.fake_bin) + ":/usr/bin:/bin"
        self.env["FORMATTER_LOG"] = str(self.log)
        self.add_formatter(FAKE_FORMATTER)
        self.project = self.root / "repositories/demo"
        self.project.mkdir(parents=True)
        self.git("init", "-q", str(self.project))
        self.git("-C", str(self.project), "commit", "-q", "--allow-empty", "-m", "Initial")
        self.write_registry([self.entry("demo")])

    def entry(self, name):
        return {"name": name, "remote": "unused", "path": "repositories/" + name, "default_branch": "main"}

    def add_formatter(self, body):
        path = self.fake_bin / "swiftformat"
        path.write_text(body)
        path.chmod(0o755)

    def formatter_calls(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    @property
    def hook_path(self):
        return self.project / ".git/hooks/pre-commit"

    def hook(self, action):
        return self.run_script("swift-hook.sh", action, "demo")

    def install_hook(self):
        result = self.hook("--install")
        self.assertEqual(result.returncode, 0, result.stderr)

    def write(self, name, content):
        (self.project / name).write_text(content)

    def stage(self, name):
        self.git("-C", str(self.project), "--literal-pathspecs", "add", "--", name)

    def commit(self, *args):
        command = ["git", "-C", str(self.project), "commit", "-q", "-m", "Change", *args]
        return subprocess.run(command, env=self.env, capture_output=True, text=True)

    def commit_all(self):
        self.git("-C", str(self.project), "add", ".")
        return self.commit()

    def committed(self, name):
        return self.git("-C", str(self.project), "show", "HEAD:" + name)

    def status(self):
        return self.git("-C", str(self.project), "status", "--short")
