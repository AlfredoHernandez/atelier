import re

from .decision import ask, deny
from .expansions import SUBSTITUTION_WORD
from .folders import HARMLESS_BEFORE, Folders
from .repository import ONLY_THE_SHELL_KNOWS, UnknownRepository
from .shell import git_calls, split_commands, strip_heredocs, unreadable_words

REMOTE = "origin"
UPSTREAM_OPTIONS = {"-u", "--set-upstream"}
HARMLESS_OPTIONS = UPSTREAM_OPTIONS | {"-q", "--quiet"}
TASK_BRANCH_PREFIXES = ("feature/", "feat/", "fix/", "chore/", "docs/")
BRANCH_PREFIX = "refs/heads/"
SHELL_EXPANSION = re.compile(r"[$`{}*?\[]")
LONE_PUSH_CHARACTERS = re.compile(r"[\w./:@ -]+", re.ASCII)
PLAIN_WORD = re.compile(r"[\w./:@-]+", re.ASCII)

OPTION_WITH_VALUE = re.compile(r"-[A-Za-np-z]*o|--pu[a-z-]*")
OTHER_DESTINATION_OPTIONS = ("--repo", "--receive-pack", "--exec", "--recurse-submodules")
CHANGES_THE_REMOTE = re.compile(r"(?:remote|url|branch|push|include\w*)\.|--config-env", re.IGNORECASE)
OTHER_CONFIG = re.compile(r"\bGIT_CONFIG(?!_NOSYSTEM|_GLOBAL=/dev/null|_SYSTEM=/dev/null)")
HARMLESS_BEFORE_PUSH = HARMLESS_BEFORE | {"git add", "git commit", "git fetch", "git push", "git switch", "git tag"}

PUSH_IN_FULL = deny(
    "Atelier: nothing ran. The hook cannot see what this command pushes, or where. Write the push in full, with no "
    "variable, brace or substitution, in a command of its own: `git -C <absolute-path> push <remote> <branch>`. Create the "
    "repository or change its remote in an earlier command. If nothing here is a push, put the text in a file with the "
    "file tool first. If it is already in full, git did not answer in time: ask the user."
)

UNPARSEABLE_PUSH = re.compile(r"\bgit\b[^\n;|&]*\bpush\b")
BRACED_WORD = re.compile(r"\bgit\b[^\n;|&]*?(?<![\w./-])(\w*)\{([\w,]*)\}(\w*)(?![\w./-])")


def _braces_spell_push(command):
    return any(
        start + middle + end == "push" for start, middles, end in BRACED_WORD.findall(command) for middle in middles.split(",")
    )


def _permission(name):
    return ask("Atelier: '{}' publishes your work. It needs the user's permission.".format(name))


def _publishes(call):
    return call.subcommand == "push" or SHELL_EXPANSION.search(call.subcommand)


def _full_form(branches):
    refspecs = " ".join("{0}:{1}{0}".format(branch, BRANCH_PREFIX) for branch in dict.fromkeys(branches))
    return "`git -C <absolute-path> push -u origin {}`".format(refspecs)


def _correction(pushes, branches):
    by_repository = {}
    for call, pushed in zip(pushes, branches):
        by_repository.setdefault(tuple(call.directories), []).extend(pushed)
    forms = " and, for the other folder, ".join(_full_form(pushed) for pushed in by_repository.values())
    return deny(
        "Atelier: nothing ran. Write the push of a task branch in full and alone: {}, "
        "with no quotes, pipe, redirection, variable or other option. Run each command in its own call, "
        "in the same order, and stop if one fails. In a supervised session, only with the user's permission for this push, "
        "or in a `babysit` run that they asked for.".format(forms)
    )


def _is_single_git_command(command):
    try:
        commands = split_commands(strip_heredocs(command))
    except ValueError:
        return False
    return len(commands) == 1 and commands[0][0] == "git"


def _branch_name(ref):
    return ref[len(BRANCH_PREFIX) :] if ref.startswith(BRANCH_PREFIX) else ref


def _task_branch(refspec):
    source, _, destination = refspec.partition(":")
    name = _branch_name(source)
    if _branch_name(destination or source) != name or "*" in name or SUBSTITUTION_WORD in name:
        return None
    return name if name.startswith(TASK_BRANCH_PREFIXES) else None


def _task_branches(call):
    """The branches of a push that only sends task branches to their own name on origin, or an empty list."""
    words = [word for word in call.arguments if word not in HARMLESS_OPTIONS]
    if call.subcommand != "push" or call.options or words[:1] != [REMOTE]:
        return []
    branches = [_task_branch(refspec) for refspec in words[1:]]
    return branches if all(branches) else []


def _is_written_in_full(call):
    words = [word for word in call.arguments if word not in UPSTREAM_OPTIONS]
    return all(":" + BRANCH_PREFIX in refspec for refspec in words[1:])


def _needs_shell_characters(call):
    return not all(PLAIN_WORD.fullmatch(word) for word in call.directories + call.arguments)


def _is_alone(command):
    return _is_single_git_command(command) and LONE_PUSH_CHARACTERS.fullmatch(command.strip(" \t\n")) is not None


def _destination(arguments):
    words = [
        word
        for previous, word in zip([""] + arguments, arguments)
        if not word.startswith("-") and not OPTION_WITH_VALUE.fullmatch(previous)
    ]
    return words[0] if words else ""


def _names_another_destination(argument):
    """Git also takes a long option by the start of its name."""
    name = argument.split("=", 1)[0]
    return len(name) > 2 and any(option.startswith(name) for option in OTHER_DESTINATION_OPTIONS)


def _leaves_the_computer(command, call, repository_in):
    """None: the hook cannot tell."""
    is_hidden = call.is_fed_by_xargs or any(map(ONLY_THE_SHELL_KNOWS.search, [call.subcommand, *call.arguments]))
    if is_hidden:
        return None
    if any(map(_names_another_destination, call.arguments)) or any(map(CHANGES_THE_REMOTE.match, call.options)):
        return True
    folders = Folders(call, repository_in)
    leaves = folders.answer(lambda repository: repository.sends_elsewhere(_destination(call.arguments)))
    can_change_before = OTHER_CONFIG.search(command) or not HARMLESS_BEFORE_PUSH.issuperset(call.earlier)
    return None if leaves is False and can_change_before else leaves


def _check_pushes(command, all_pushes, repository_in, release_covers):
    if _is_alone(command) and release_covers(all_pushes[0]):
        return None
    leaves = [_leaves_the_computer(command, call, repository_in) for call in all_pushes]
    pushes = [call for call, leaves_the_computer in zip(all_pushes, leaves) if leaves_the_computer is not False]
    if not pushes:
        return None
    stop = PUSH_IN_FULL if None in leaves else _permission("git push")
    branches = [_task_branches(call) for call in pushes]
    if not all(branches):
        return stop
    push = pushes[0]
    if not (_is_single_git_command(command) and _is_written_in_full(push)):
        return _correction(pushes, branches)
    if not LONE_PUSH_CHARACTERS.fullmatch(command.strip(" \t\n")):
        return stop if _needs_shell_characters(push) else _correction(pushes, branches)
    repository = repository_in(push.directories)
    return None if all(repository.is_branch(branch) for branch in branches[0]) else stop


def check_publishing(command, repository_in=lambda directories: UnknownRepository(), release_covers=lambda call: False):
    """Three pushes get no question: a lone `git [-C dir] push [-u] origin <b>:refs/heads/<b>...` of local task branches,
    a lone push that `release_covers` accepts, and one to a folder of this computer.

    The first one written another way is denied with that form, so that the agent corrects it and nobody has to answer.
    """
    pushes = []
    try:
        for call in git_calls(command):
            if _publishes(call):
                pushes.append(call)
    except ValueError as error:
        words = unreadable_words(error, command)
        if UNPARSEABLE_PUSH.search(words) or _braces_spell_push(words):
            return PUSH_IN_FULL
    return _check_pushes(command, pushes, repository_in, release_covers) if pushes else None
