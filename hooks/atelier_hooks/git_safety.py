import re

from .decision import ask, deny, strictest
from .flags import has_flag
from .folders import HARMLESS_BEFORE, NAME_THE_FOLDER, RUN_IT_ALONE, Folders
from .hidden_options import WRITE_IT_LITERALLY, has_a_word_that_could_be_an_option, holds_an_option_in_a_variable
from .repository import ONLY_THE_SHELL_KNOWS, UnknownRepository
from .shell import git_calls, unreadable_words


def _forced_push(arguments):
    return has_flag(arguments, "f", "--force", "--force-with-lease", with_value="o") or any(
        argument.startswith("+") for argument in arguments
    )


def _hard_reset(arguments):
    return has_flag(arguments, None, "--hard")


def _forced_clean(arguments):
    if has_flag(arguments, "n", "--dry-run", with_value="e"):
        return False
    return has_flag(arguments, "f", "--force", with_value="e")


def _cleans_ignored_files(arguments):
    return has_flag(arguments, "x", with_value="e") or has_flag(arguments, "X", with_value="e")


def _add_everything(arguments):
    return has_flag(arguments, "A", "--all", "--no-ignore-removal")


def _permission(name):
    return ask("Atelier: '{}' can lose work. It needs the user's permission.".format(name))


ADD_BY_PATH = deny(
    "Atelier: nothing ran. 'git add -A' can stage files that are not part of this change. "
    "Name each file, with no -A or --all: `git add -- <path>...`. It also stages a deleted file."
)

# The rules never allow these two, so a question would only make someone wait.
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
    r"\bgit\b[^\n;|&]*\b(push\b[^\n;|&]*(\s-f\b|--force)|reset\b[^\n;|&]*--hard|clean\b[^\n;|&]*\s(-\w*f|--force)"
    r"|add\b[^\n;|&]*(\s-\w*A|--all|--no-ignore-removal))"
)


CLEAN_OPTIONS = {"--", "--force", "--quiet", "--interactive", "--dry-run", "--exclude"}
HARMLESS_FOR_LOST_WORK = {
    "reset": HARMLESS_BEFORE | {"git clean"},
    "clean": HARMLESS_BEFORE | {"git clean", "git fetch"},
}
CAN_REPLACE_A_FOLDER = {"git worktree", "ln", "mv"}
# `git add "$file"` is normal work, so `add` only counts a variable that the same command sets to an option.
ANY_EXPANSION_CAN_BE_AN_OPTION = {"reset", "clean"}

RUN_IT_AFTER_THE_REST = deny(
    "Atelier: nothing ran. An earlier part of this command can change what the git command would lose, and the hook looks "
    "before anything runs. Run the earlier part first, and then this one in a command of its own: "
    "`git -C <absolute-path> ...`."
)


def _reset_target(arguments):
    before = arguments[: arguments.index("--")] if "--" in arguments else arguments
    return next((word for word in before if not word.startswith("-")), "HEAD")


def _is_known_clean_word(word):
    """The hook repeats the words with `--dry-run`, and `--no-dry-run` or a shortened option could undo it."""
    return not word.startswith("~") and (not word.startswith("--") or word.split("=", 1)[0] in CLEAN_OPTIONS)


def _without_quiet(argument):
    """`git clean --dry-run` lists nothing with `-q`, and waits for an answer with `-i`."""
    if argument in ("--quiet", "--interactive"):
        return ""
    if not re.fullmatch(r"-[A-Za-z]\S*", argument):
        return argument
    flags, exclude, pattern = argument.partition("e")
    kept = re.sub("[qi]", "", flags) + exclude + pattern
    return "" if kept == "-" else kept


def _loses_work(call, repository):
    if call.subcommand == "reset":
        return repository.loses_work_in_reset(_reset_target(call.arguments))
    return repository.loses_files_in_clean(list(filter(None, map(_without_quiet, call.arguments))))


def _can_change_before(call, folders):
    if HARMLESS_FOR_LOST_WORK[call.subcommand].issuperset(call.earlier):
        return False
    return not CAN_REPLACE_A_FOLDER.isdisjoint(call.earlier) or not folders.are_disposable()


def _hides_an_option(call, command):
    if call.subcommand in ANY_EXPANSION_CAN_BE_AN_OPTION:
        return has_a_word_that_could_be_an_option(call.arguments)
    return call.subcommand == "add" and holds_an_option_in_a_variable(call.arguments, command)


def _check_call(call, command, in_workspace, repository_in):
    is_risky, decision = RISKS.get(call.subcommand, (None, None))
    if not (is_risky and is_risky(call.arguments)):
        return WRITE_IT_LITERALLY if _hides_an_option(call, command) else None
    if decision.action == "deny":
        return decision
    if call.subcommand == "clean" and _cleans_ignored_files(call.arguments) and _may_be_in(in_workspace, call):
        return NO_WORKSPACE_CLEAN
    if call.is_fed_by_xargs or any(map(ONLY_THE_SHELL_KNOWS.search, call.arguments)):
        return NAME_THE_FOLDER
    if call.subcommand == "clean" and not all(map(_is_known_clean_word, call.arguments)):
        return NAME_THE_FOLDER
    folders = Folders(call, repository_in)
    loses = folders.answer(lambda repository: _loses_work(call, repository))
    if loses is False and _can_change_before(call, folders):
        return RUN_IT_AFTER_THE_REST
    return {True: decision, None: NAME_THE_FOLDER, False: None}[loses]


def _may_be_in(in_workspace, call):
    own = list(call.own_directories)
    if any(SHELL_EXPANSION.search(directory) for directory in own):
        return False
    return in_workspace(own) or in_workspace(call.directories)


def check_git_safety(
    command, in_workspace=lambda directories: False, repository_in=lambda directories: UnknownRepository()
):
    decisions = []
    try:
        for call in git_calls(command):
            decisions.append(_check_call(call, command, in_workspace, repository_in))
    except ValueError as error:
        if UNPARSEABLE_RISK.search(unreadable_words(error, command)):
            decisions.append(RUN_IT_ALONE)
    return strictest(decisions)
