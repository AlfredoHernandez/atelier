import re

from .decision import ask
from .repository import UnknownRepository
from .shell import git_calls, split_commands, strip_heredocs

REMOTE = "origin"
UPSTREAM_OPTIONS = {"-u", "--set-upstream"}
TASK_BRANCH_PREFIXES = ("feature/", "fix/", "chore/", "docs/")
BRANCH_PREFIX = "refs/heads/"
SHELL_EXPANSION = re.compile(r"[$`]")

UNPARSEABLE_PUSH = re.compile(r"\bgit\b.*\bpush\b", re.DOTALL)


def _permission(name):
    return ask("Atelier: '{}' publishes your work. It needs the user's permission.".format(name))


def _is_dry_run(arguments):
    """In `-on`, `n` is the value of `-o`, not `--dry-run`."""
    return "--dry-run" in arguments or any(
        re.match(r"^-[A-Za-z]+$", argument) and "n" in argument[1:].split("o")[0] for argument in arguments
    )


def _publishes(call):
    pushes = call.subcommand == "push" or SHELL_EXPANSION.search(call.subcommand)
    return pushes and not _is_dry_run(call.arguments)


def _is_lone_git_command(command):
    if SHELL_EXPANSION.search(command):
        return False
    commands = split_commands(strip_heredocs(command))
    return len(commands) == 1 and commands[0][0] == "git"


def _task_branch(refspec):
    source, _, destination = refspec.partition(":")
    name = source[len(BRANCH_PREFIX) :] if source.startswith(BRANCH_PREFIX) else source
    if destination != BRANCH_PREFIX + name or "*" in name:
        return None
    return name if name.startswith(TASK_BRANCH_PREFIXES) else None


def _pushes_only_task_branches(call, repository_in):
    if call.options:
        return False
    words = [argument for argument in call.arguments if argument not in UPSTREAM_OPTIONS]
    if len(words) < 2 or words[0] != REMOTE or any(word.startswith(("-", "+")) for word in words):
        return False
    branches = [_task_branch(refspec) for refspec in words[1:]]
    repository = repository_in(call.directories)
    return all(branch and repository.is_branch(branch) for branch in branches)


def check_publishing(command, repository_in=lambda directories: UnknownRepository()):
    """Only a lone `git [-C dir] push [-u] origin <b>:refs/heads/<b>...` of local task branches needs no permission."""
    try:
        lone = _is_lone_git_command(command)
        for call in git_calls(command):
            if _publishes(call) and not (lone and _pushes_only_task_branches(call, repository_in)):
                return _permission("git push")
    except ValueError:
        if UNPARSEABLE_PUSH.search(command):
            return _permission("a command that could not be parsed")
    return None
