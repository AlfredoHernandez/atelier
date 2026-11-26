import re

from .decision import ask
from .flags import has_flag
from .shell import git_calls, program_calls

GH_OPTIONS_WITH_VALUE = {"-R", "--repo"}
PR_CREATION = {"create", "new"}

UNPARSEABLE_PUBLISHING = re.compile(r"\bgit\b.*\bpush\b|\bgh\b.*\bpr\b.*\b(create|new)\b", re.DOTALL)


def _permission(name):
    return ask("Atelier: '{}' publishes your work. It needs the user's permission.".format(name))


def _pushes(command):
    return any(
        call.subcommand == "push" and not has_flag(call.arguments, "n", "--dry-run")
        for call in git_calls(command)
    )


def _positionals(arguments):
    remaining = iter(arguments)
    for argument in remaining:
        if argument in GH_OPTIONS_WITH_VALUE:
            next(remaining, None)
        elif not argument.startswith("-"):
            yield argument


def _creates_pr(arguments):
    words = list(_positionals(arguments))[:2]
    return len(words) == 2 and words[0] == "pr" and words[1] in PR_CREATION


def check_publishing(command):
    try:
        if _pushes(command):
            return _permission("git push")
        if any(call.program == "gh" and _creates_pr(call.arguments) for call in program_calls(command)):
            return _permission("gh pr create")
    except ValueError:
        if UNPARSEABLE_PUBLISHING.search(command):
            return _permission("a command that could not be parsed")
    return None
