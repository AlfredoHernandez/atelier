import re

from .decision import ask, deny, strictest
from .flags import has_flag
from .shell import git_calls


def _forced_push(arguments):
    return has_flag(arguments, "f", "--force", "--force-with-lease") or any(
        argument.startswith("+") for argument in arguments
    )


def _hard_reset(arguments):
    return has_flag(arguments, None, "--hard")


def _forced_clean(arguments):
    if has_flag(arguments, "n", "--dry-run"):
        return False
    return has_flag(arguments, "f", "--force")


def _add_everything(arguments):
    return has_flag(arguments, "A", "--all", "--no-ignore-removal")


def _permission(name):
    return ask("Atelier: '{}' can lose work. It needs the user's permission.".format(name))


ADD_BY_PATH = deny(
    "Atelier: nothing ran. 'git add -A' can stage files that are not part of this change. "
    "Name each file, with no -A or --all: `git add -- <path>...`. It also stages a deleted file."
)

RISKS = {
    "push": (_forced_push, _permission("git push --force")),
    "reset": (_hard_reset, _permission("git reset --hard")),
    "clean": (_forced_clean, _permission("git clean -f")),
    "add": (_add_everything, ADD_BY_PATH),
}

UNPARSEABLE_RISK = re.compile(
    r"\bgit\b.*(push\b.*(\s-f\b|--force)|reset\b.*--hard|clean\b.*\s(-\w*f|--force)"
    r"|add\b.*(\s-\w*A|--all|--no-ignore-removal))",
    re.DOTALL,
)


def _check_call(call):
    is_risky, decision = RISKS.get(call.subcommand, (None, None))
    return decision if is_risky and is_risky(call.arguments) else None


def check_git_safety(command):
    decisions = []
    try:
        for call in git_calls(command):
            decisions.append(_check_call(call))
    except ValueError:
        if UNPARSEABLE_RISK.search(command):
            decisions.append(_permission("a git command that could not be parsed"))
    return strictest(decisions)
