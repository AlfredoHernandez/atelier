import re

from .decision import ask, deny, strictest
from .flags import has_flag
from .folders import IF_FULL, NAME_THE_FOLDER, RUN_IT_ALONE, Folders
from .hidden_options import WRITE_IT_LITERALLY, holds_an_option_in_a_variable
from .repository import UnknownRepository
from .shell import git_calls, unreadable_words

NEW_BRANCH = re.compile(r"-[A-Za-z]*[bBcC]|--orphan|--create|--force-create")
NEW_BRANCH_WITH_NAME = re.compile(r"-[bBcC].+")
SOURCE = re.compile(r"-[A-Za-z]*s|--source")
SOURCE_WITH_NAME = re.compile(r"(?:-s|--source=)(.+)")
GLOB = re.compile(r"[*?\[]")
VARIABLE = re.compile(r"[$`{]")
UNPARSEABLE_LOSS = re.compile(
    r"\bgit\b[^\n;|&]*\s(?:"
    r"restore\s"
    r"|checkout\s(?:[^\n;|&]*\s)?(?:--\s|\.(?=[\s;|&)]|$)|-\w*f\b|--force)"
    r"|switch\s(?:[^\n;|&]*\s)?(?:-\w*f\b|--force|--discard-changes)"
    r"|stash\s+(?:drop|clear)\b"
    r"|branch\s(?:[^\n;|&]*\s)?(?:-\w*D|-\w*f\b|--force)"
    r")"
)

NO_WHOLE_FOLDER = deny(
    "Atelier: nothing ran. This command can discard uncommitted changes or new files that are not from this task. "
    "Look at `git status` first, then name each file, in a command of its own: "
    "`git -C <absolute-path> restore -- <file>...`. A file whose changes are not yours needs the user's permission."
)
NAME_THE_BRANCH = deny(
    "Atelier: nothing ran. The hook cannot see which branches this deletes, or in which folder, so it cannot check "
    "that their commits are somewhere else. Write the folder and the names in full, in a command of its own: "
    "`git -C <absolute-path> branch -D <branch>...`. " + IF_FULL
)


def _permission(name, loss):
    return ask("Atelier: '{}' {}. It needs the user's permission.".format(name, loss))


FORCED_SWITCH = _permission("a forced switch", "discards uncommitted changes or new files")
LOST_STASH = _permission("git stash drop", "deletes saved changes")
LOST_COMMITS = _permission("git branch -D", "deletes commits that are not in another branch or on the remote")


def _can_hold_files(folders, path):
    return not folders.is_file(path) and (
        path.startswith(":")
        or path.rsplit("/", 1)[-1] in ("", ".", "..")
        or GLOB.search(path) is not None
        or folders.is_folder(path)
    )


def _operands(arguments, option_with_value):
    """The words before `--` that are not options, and the words after it, or None without a `--`."""
    before, after = arguments, None
    if "--" in arguments:
        separator = arguments.index("--")
        before, after = arguments[:separator], arguments[separator + 1 :]
    words = [
        word
        for previous, word in zip([""] + before, before)
        if (word == "-" or not word.startswith("-")) and not option_with_value.fullmatch(previous)
    ]
    return words, after


def _reads_paths_from_a_file(arguments):
    return any(argument.startswith("--pathspec-from-file") for argument in arguments)


def _check_paths(folders, source, paths):
    are_known = bool(paths) and all(folders.is_file(path) or not VARIABLE.search(path) for path in paths)
    if are_known and not any(_can_hold_files(folders, path) for path in paths):
        return None
    known_paths = paths if are_known else []
    is_safe = folders.answer(lambda folder: folder.loses_changes(source, known_paths)) is False
    return None if is_safe else NO_WHOLE_FOLDER


def _check_forced_switch(folders, target):
    loses = folders.answer(lambda folder: folder.loses_changes(target, []))
    return {True: FORCED_SWITCH, None: NAME_THE_FOLDER, False: None}[loses]


def _check_checkout(arguments, folders):
    words, paths = _operands(arguments, NEW_BRANCH)
    if _reads_paths_from_a_file(arguments):
        return _check_paths(folders, "", [])
    if paths:
        return _check_paths(folders, words[0] if words else "", paths)
    is_new_branch = any(NEW_BRANCH.fullmatch(word) or NEW_BRANCH_WITH_NAME.fullmatch(word) for word in arguments)
    names_a_branch = is_new_branch or paths is not None
    whole = [] if names_a_branch else [word for word in words if _can_hold_files(folders, word)]
    if whole:
        return _check_paths(folders, "" if words[0] in whole else words[0], whole)
    return _check_switch(arguments, folders)


def _check_switch(arguments, folders):
    options = [argument for argument in arguments if not NEW_BRANCH_WITH_NAME.fullmatch(argument)]
    if not has_flag(options, "f", "--force", "--discard-changes"):
        return None
    words, _ = _operands(arguments, NEW_BRANCH)
    return _check_forced_switch(folders, words[0] if words else "")


def _source_of_restore(arguments):
    attached = next(filter(None, map(SOURCE_WITH_NAME.fullmatch, arguments)), None)
    if attached:
        return attached.group(1)
    return next((value for option, value in zip(arguments, arguments[1:]) if SOURCE.fullmatch(option)), "")


def _check_restore(arguments, folders):
    options = [argument for argument in arguments if not SOURCE_WITH_NAME.fullmatch(argument)]
    if has_flag(options, "S", "--staged") and not has_flag(options, "W", "--worktree"):
        return None
    words, after = _operands(arguments, SOURCE)
    paths = [] if _reads_paths_from_a_file(arguments) else words + (after or [])
    return _check_paths(folders, _source_of_restore(arguments), paths)


def _check_stash(arguments, folders):
    if arguments[:1] not in (["drop"], ["clear"]):
        return None
    return {True: LOST_STASH, None: NAME_THE_FOLDER, False: None}[folders.answer(lambda folder: folder.has_stash())]


def _check_branch(arguments, folders):
    is_forced = has_flag(arguments, "f", "--force") and has_flag(arguments, "d", "--delete")
    if not (is_forced or has_flag(arguments, "D")) or has_flag(arguments, "r", "--remotes"):
        return None
    branches = [argument for argument in arguments if not argument.startswith("-")]
    if not branches or any(VARIABLE.search(branch) or GLOB.search(branch) for branch in branches):
        return NAME_THE_BRANCH
    loses = folders.answer(lambda folder: folder.loses_commits_without(branches))
    return {True: LOST_COMMITS, None: NAME_THE_BRANCH, False: None}[loses]


CHECKS = {
    "checkout": _check_checkout,
    "switch": _check_switch,
    "restore": _check_restore,
    "stash": _check_stash,
    "branch": _check_branch,
}


OPTIONS_WITH_VALUE = {
    "checkout": ("-b", "-B", "--orphan"),
    "switch": ("-c", "-C", "--orphan"),
    "restore": ("-s", "--source"),
    "stash": ("-m", "--message"),
}


def _arguments_of(call):
    if not call.is_fed_by_xargs:
        return call.arguments
    # The words that `xargs` adds can be paths, also for a `git checkout` without `--`.
    separator = ["--"] if call.subcommand == "checkout" and "--" not in call.arguments else []
    return [*call.arguments, *separator, "$xargs"]


def check_local_work(command, repository_in=lambda directories: UnknownRepository()):
    calls, decisions = [], []
    try:
        for call in git_calls(command):
            calls.append(call)
    except ValueError as error:
        if UNPARSEABLE_LOSS.search(unreadable_words(error, command)):
            decisions.append(RUN_IT_ALONE)
    for call in calls:
        if call.subcommand in CHECKS:
            decisions.append(_check(call, command, repository_in))
    return strictest(decisions)


def _check(call, command, repository_in):
    if holds_an_option_in_a_variable(call.arguments, command, OPTIONS_WITH_VALUE.get(call.subcommand, ())):
        return WRITE_IT_LITERALLY
    return CHECKS[call.subcommand](_arguments_of(call), Folders(call, repository_in))
