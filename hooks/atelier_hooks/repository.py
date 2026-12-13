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
        command = ["git", "-C", self.directory, "show-ref", "--verify", "--quiet", "refs/heads/" + name]
        try:
            return subprocess.run(command, capture_output=True, timeout=GIT_TIMEOUT_SECONDS).returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False


def git_repository_in(cwd):
    return lambda directories: GitRepository(os.path.join(cwd or ".", *directories))
