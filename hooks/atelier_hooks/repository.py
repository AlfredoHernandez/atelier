import os
import subprocess

GIT_TIMEOUT_SECONDS = 5


class UnknownRepository:
    def is_branch(self, name):
        return False


class GitRepository:
    def __init__(self, directory):
        self.directory = directory

    def is_branch(self, name):
        return self._run("show-ref", "--verify", "--quiet", "refs/heads/" + name) is not None

    def tags(self):
        return (self._run("tag", "--list", "--no-column") or "").splitlines()

    def is_top_level(self):
        top_level = self._run("rev-parse", "--show-toplevel")
        return bool(top_level) and os.path.samefile(top_level.rstrip("\n"), self.directory)

    def _run(self, *arguments):
        command = ["git", "-C", self.directory, *arguments]
        try:
            result = subprocess.run(command, capture_output=True, timeout=GIT_TIMEOUT_SECONDS)
        except (OSError, subprocess.SubprocessError):
            return None
        return result.stdout.decode("utf-8", "replace") if result.returncode == 0 else None


def git_repository_in(cwd):
    return lambda directories: GitRepository(os.path.join(cwd or ".", *directories))
