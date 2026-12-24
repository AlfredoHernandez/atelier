import re

from .decision import ask, deny, strictest
from .flags import has_flag
from .repository import UnknownRepository
from .shell import git_calls

OTHER_FOLDER_OPTIONS = ("--git-dir", "--work-tree", "--namespace")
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

IF_FULL = "If it is already like that, git did not answer in time: ask the user."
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
NAME_THE_FOLDER = deny(
    "Atelier: nothing ran. The hook cannot see in which folder this runs, so it cannot check what it would lose. "
    "Write the folder in full, in a command of its own: `git -C <absolute-path> ...`. " + IF_FULL
)
RUN_IT_ALONE = deny(
    "Atelier: nothing ran. The hook cannot read this command, and it has a git command that can lose work. "
    "Run that one in a command of its own, with no braces: `git -C <absolute-path> ...`."
)


def _permission(name, loss):
    return ask("Atelier: '{}' {}. It needs the user's permission.".format(name, loss))


FORCED_SWITCH = _permission("a forced switch", "discards uncommitted changes or new files")
LOST_STASH = _permission("git stash drop", "deletes saved changes")
LOST_COMMITS = _permission("git branch -D", "deletes commits that are not in another branch or on the remote")


class Folders:
    """The folder where a call runs, and the start folder when a `cd` before the call may not have run."""

    def __init__(self, call, repository_in):
        is_elsewhere = any(option.split("=", 1)[0] in OTHER_FOLDER_OPTIONS for option in call.options)
        self._target = UnknownRepository() if is_elsewhere else repository_in(list(call.directories))
        has_cd = list(call.own_directories) != list(call.directories)
        self._start = repository_in(list(call.own_directories)) if has_cd else None

    def loses(self, question):
        """True and False are about the folder of the call. None: the hook cannot tell."""
        answer = question(self._target)
        if answer is False and self._start and question(self._start) is not False:
            return None
        return answer

    def is_file(self, path):
        return self._target.is_file(path)

    def can_hold_files(self, path):
        return not self.is_file(path) and (
            path.startswith(":")
            or path.rsplit("/", 1)[-1] in ("", ".", "..")
            or GLOB.search(path) is not None
            or any(folder.is_folder(path) for folder in (self._target, self._start) if folder)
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
    if are_known and not any(map(folders.can_hold_files, paths)):
        return None
    known_paths = paths if are_known else []
    is_safe = folders.loses(lambda folder: folder.loses_changes(source, known_paths)) is False
    return None if is_safe else NO_WHOLE_FOLDER


def _check_forced_switch(folders, target):
    loses = folders.loses(lambda folder: folder.loses_changes(target, []))
    return {True: FORCED_SWITCH, None: NAME_THE_FOLDER, False: None}[loses]


def _check_checkout(arguments, folders):
    words, paths = _operands(arguments, NEW_BRANCH)
    if _reads_paths_from_a_file(arguments):
        return _check_paths(folders, "", [])
    if paths:
        return _check_paths(folders, words[0] if words else "", paths)
    is_new_branch = any(NEW_BRANCH.fullmatch(word) or NEW_BRANCH_WITH_NAME.fullmatch(word) for word in arguments)
    names_a_branch = is_new_branch or paths is not None
    whole = [] if names_a_branch else [word for word in words if folders.can_hold_files(word)]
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
    return {True: LOST_STASH, None: NAME_THE_FOLDER, False: None}[folders.loses(lambda folder: folder.has_stash())]


def _check_branch(arguments, folders):
    is_forced = has_flag(arguments, "f", "--force") and has_flag(arguments, "d", "--delete")
    if not (is_forced or has_flag(arguments, "D")) or has_flag(arguments, "r", "--remotes"):
        return None
    branches = [argument for argument in arguments if not argument.startswith("-")]
    if not branches or any(VARIABLE.search(branch) or GLOB.search(branch) for branch in branches):
        return NAME_THE_BRANCH
    loses = folders.loses(lambda folder: folder.loses_commits_without(branches))
    return {True: LOST_COMMITS, None: NAME_THE_BRANCH, False: None}[loses]


CHECKS = {
    "checkout": _check_checkout,
    "switch": _check_switch,
    "restore": _check_restore,
    "stash": _check_stash,
    "branch": _check_branch,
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
    except ValueError:
        if UNPARSEABLE_LOSS.search(command):
            decisions.append(RUN_IT_ALONE)
    for call in calls:
        if call.subcommand in CHECKS:
            decisions.append(CHECKS[call.subcommand](_arguments_of(call), Folders(call, repository_in)))
    return strictest(decisions)
