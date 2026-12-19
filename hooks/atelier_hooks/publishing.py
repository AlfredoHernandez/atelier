import re

from .decision import ask, deny
from .repository import UnknownRepository
from .shell import git_calls, split_commands, strip_heredocs

REMOTE = "origin"
UPSTREAM_OPTIONS = {"-u", "--set-upstream"}
HARMLESS_OPTIONS = UPSTREAM_OPTIONS | {"-q", "--quiet"}
TASK_BRANCH_PREFIXES = ("feature/", "fix/", "chore/", "docs/")
BRANCH_PREFIX = "refs/heads/"
SHELL_EXPANSION = re.compile(r"[$`{}*?\[]")
LONE_PUSH_CHARACTERS = re.compile(r"[\w./:@ -]+", re.ASCII)

UNPARSEABLE_PUSH = re.compile(r"\bgit\b.*\bpush\b", re.DOTALL)


def _permission(name):
    return ask("Atelier: '{}' publishes your work. It needs the user's permission.".format(name))


def _publishes(call):
    return call.subcommand == "push" or SHELL_EXPANSION.search(call.subcommand)


def _correction(branches):
    refspecs = " ".join("{0}:{1}{0}".format(branch, BRANCH_PREFIX) for branch in dict.fromkeys(branches))
    return deny(
        "Atelier: this push of a task branch needs no permission when it is written in full and alone. "
        "Run the other commands apart, then run only `git -C <absolute-path> push -u origin {}`, "
        "with no pipe, redirection, variable or other option.".format(refspecs)
    )


def _is_single_git_command(command):
    commands = split_commands(strip_heredocs(command))
    return len(commands) == 1 and commands[0][0] == "git"


def _branch_name(ref):
    return ref[len(BRANCH_PREFIX) :] if ref.startswith(BRANCH_PREFIX) else ref


def _task_branch(refspec):
    source, _, destination = refspec.partition(":")
    name = _branch_name(source)
    if _branch_name(destination or source) != name or "*" in name:
        return None
    return name if name.startswith(TASK_BRANCH_PREFIXES) else None


def _without_redirected_descriptor(words):
    """The parser leaves the `2` of `2>&1` as the last word of the push."""
    return words[:-1] if words and words[-1].isdigit() else words


def _task_branches(call):
    """The branches of a push that only sends task branches to their own name on origin, or an empty list."""
    words = [word for word in _without_redirected_descriptor(call.arguments) if word not in HARMLESS_OPTIONS]
    if call.options or words[:1] != [REMOTE]:
        return []
    branches = [_task_branch(refspec) for refspec in words[1:]]
    return branches if all(branches) else []


def _is_written_in_full(call):
    words = [word for word in call.arguments if word not in UPSTREAM_OPTIONS]
    return all(":" + BRANCH_PREFIX in refspec for refspec in words[1:])


def _check_pushes(command, pushes, repository_in):
    branches = [_task_branches(call) for call in pushes]
    if not all(branches):
        return _permission("git push")
    if not (_is_single_git_command(command) and _is_written_in_full(pushes[0])):
        return _correction([branch for pushed in branches for branch in pushed])
    repository = repository_in(pushes[0].directories)
    if LONE_PUSH_CHARACTERS.fullmatch(command) and all(repository.is_branch(branch) for branch in branches[0]):
        return None
    return _permission("git push")


def check_publishing(command, repository_in=lambda directories: UnknownRepository()):
    """Only a lone `git [-C dir] push [-u] origin <b>:refs/heads/<b>...` of local task branches needs no permission.

    The same push written another way is denied with that form, so that the agent corrects it and nobody has to answer.
    """
    try:
        pushes = [call for call in git_calls(command) if _publishes(call)]
        return _check_pushes(command, pushes, repository_in) if pushes else None
    except ValueError:
        if UNPARSEABLE_PUSH.search(command):
            return _permission("a command that could not be parsed")
    return None
