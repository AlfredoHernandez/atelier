import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


class WorkspaceTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "atelier"
        self.root.mkdir()
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.env = dict(
            os.environ,
            HOME=str(self.home),
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="Test",
            GIT_AUTHOR_EMAIL="test@example.invalid",
            GIT_COMMITTER_NAME="Test",
            GIT_COMMITTER_EMAIL="test@example.invalid",
            # gh sends telemetry from a process that outlives it and writes in HOME while the test deletes it.
            GH_TELEMETRY="false",
        )

    def install(self, *relative_paths):
        for relative in relative_paths:
            source = REPO_ROOT / relative
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if source.is_dir():
                # Another job may be writing bytecode there while this one copies.
                shutil.copytree(source, target, symlinks=True, ignore=shutil.ignore_patterns("__pycache__"))
            else:
                shutil.copy2(source, target)

    def set_codegraph_installed(self, installed):
        tools = self.tmp / "tools"
        tools.mkdir(exist_ok=True)
        for tool in ("git", "jq", "python3"):
            found = shutil.which(tool, path=self.env["PATH"])
            if found and not (tools / tool).exists():
                (tools / tool).symlink_to(found)
        folders = [
            folder
            for folder in self.env["PATH"].split(os.pathsep)
            if not os.access(os.path.join(folder, "codegraph"), os.X_OK)
        ]
        if installed:
            fake = self.tmp / "codegraph-bin"
            fake.mkdir(exist_ok=True)
            command = fake / "codegraph"
            command.write_text("#!/bin/sh\nexit 0\n")
            command.chmod(0o755)
            folders.insert(0, str(fake))
        folders.insert(0, str(tools))
        self.env["PATH"] = os.pathsep.join(folders)

    def run_script(self, name, *args):
        return self.run_file(self.root / "scripts" / name, *args)

    def run_file(self, path, *args):
        return subprocess.run(
            [str(path), *args],
            cwd=str(self.tmp),
            env=self.env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
        )

    def git(self, *args):
        result = subprocess.run(
            ["git", *args], env=self.env, check=True, capture_output=True, text=True
        )
        return result.stdout.strip()

    def make_remote(self, name="demo", branch="main", files=None):
        work = self.tmp / "sources" / name
        work.mkdir(parents=True)
        self.git("init", "-q", str(work))
        self.git("-C", str(work), "symbolic-ref", "HEAD", "refs/heads/" + branch)
        for path, content in (files or {"README.md": "demo\n"}).items():
            (work / path).write_text(content)
        self.git("-C", str(work), "add", ".")
        self.git("-C", str(work), "commit", "-q", "-m", "Initial")
        bare = self.tmp / "remotes" / (name + ".git")
        self.git("clone", "-q", "--bare", str(work), str(bare))
        return str(bare)

    @property
    def registry_path(self):
        return self.root / "config" / "repositories.local.json"

    def write_registry(self, entries):
        self.registry_path.parent.mkdir(parents=True, exist_ok=True)
        self.registry_path.write_text(json.dumps({"repositories": entries}))

    def read_registry(self):
        return json.loads(self.registry_path.read_text())["repositories"]
