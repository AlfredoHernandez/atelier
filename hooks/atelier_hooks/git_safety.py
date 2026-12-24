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


def _cleans_ignored_files(arguments):
    return has_flag(arguments, "x") or has_flag(arguments, "X")


def _add_everything(arguments):
    return has_flag(arguments, "A", "--all", "--no-ignore-removal")


def _permission(name):
    return ask("Atelier: '{}' can lose work. It needs the user's permission.".format(name))


ADD_BY_PATH = deny(
    "Atelier: nothing ran. 'git add -A' can stage files that are not part of this change. "
    "Name each file, with no -A or --all: `git add -- <path>...`. It also stages a deleted file."
)

# A question is not a sure stop: the tool's own permission mode may answer it. The rules never allow these two.
NO_FORCED_PUSH = deny(
    "Atelier: nothing ran. A forced push can lose work that is on the remote, and the rules never allow it. "
    "Merge the base branch instead of rewriting commits. If the user wants it, they run it in a terminal."
)
NO_WORKSPACE_CLEAN = deny(
    "Atelier: nothing ran. 'git clean' with -x or -X in the Atelier folder deletes the projects, the notes and "
    "the local configuration, which git ignores. If the user wants it, they run it in a terminal. To clean a project, "
    "name its folder in the command, with no `cd` before it: `git -C repositories/<name> clean ...`."
)
SHELL_EXPANSION = re.compile(r"[$`*?\[{]")

RISKS = {
    "push": (_forced_push, NO_FORCED_PUSH),
    "reset": (_hard_reset, _permission("git reset --hard")),
    "clean": (_forced_clean, _permission("git clean -f")),
    "add": (_add_everything, ADD_BY_PATH),
}

UNPARSEABLE_RISK = re.compile(
    r"\bgit\b.*(push\b.*(\s-f\b|--force)|reset\b.*--hard|clean\b.*\s(-\w*f|--force)"
    r"|add\b.*(\s-\w*A|--all|--no-ignore-removal))",
    re.DOTALL,
)


def _check_call(call, in_workspace):
    is_risky, decision = RISKS.get(call.subcommand, (None, None))
    if not (is_risky and is_risky(call.arguments)):
        return None
    if call.subcommand == "clean" and _cleans_ignored_files(call.arguments) and _may_be_in(in_workspace, call):
        return NO_WORKSPACE_CLEAN
    return decision


def _may_be_in(in_workspace, call):
    own = list(call.own_directories)
    if any(SHELL_EXPANSION.search(directory) for directory in own):
        return False
    return in_workspace(own) or in_workspace(call.directories)


def check_git_safety(command, in_workspace=lambda directories: False):
    decisions = []
    try:
        for call in git_calls(command):
            decisions.append(_check_call(call, in_workspace))
    except ValueError:
        if UNPARSEABLE_RISK.search(command):
            decisions.append(_permission("a git command that could not be parsed"))
    return strictest(decisions)
