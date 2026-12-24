import re

from .decision import ask, deny
from .expansions import SUBSTITUTION_WORD
from .folders import Folders
from .repository import ONLY_THE_SHELL_KNOWS, UnknownRepository
from .shell import git_calls, split_commands, strip_heredocs

REMOTE = "origin"
UPSTREAM_OPTIONS = {"-u", "--set-upstream"}
HARMLESS_OPTIONS = UPSTREAM_OPTIONS | {"-q", "--quiet"}
TASK_BRANCH_PREFIXES = ("feature/", "fix/", "chore/", "docs/")
BRANCH_PREFIX = "refs/heads/"
SHELL_EXPANSION = re.compile(r"[$`{}*?\[]")
LONE_PUSH_CHARACTERS = re.compile(r"[\w./:@ -]+", re.ASCII)
PLAIN_WORD = re.compile(r"[\w./:@-]+", re.ASCII)

OPTION_WITH_VALUE = re.compile(r"-[A-Za-z]*o|--push-option")
OTHER_DESTINATION_OPTIONS = ("--repo", "--receive-pack", "--exec", "--recurse-submodules")
CHANGES_THE_REMOTE = re.compile(
    r"\bGIT_(?:DIR|WORK_TREE|COMMON_DIR|NAMESPACE|CONFIG\w*)\b"
    r"|\bremote\s+(?:add|set-url|rename|remove|rm)\b"
    r"|\bconfig\b[^\n;|&]*(?:remote|url|push|branch|include)",
    re.IGNORECASE,
)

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
    commands = split_commands(strip_heredocs(command))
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


def _leaves_the_computer(command, call, repository_in):
    """None: the hook cannot tell."""
    is_hidden = call.is_fed_by_xargs or any(map(ONLY_THE_SHELL_KNOWS.search, [call.subcommand, *call.arguments]))
    if is_hidden:
        return None
    folders = Folders(call, repository_in)
    leaves = folders.answer(lambda repository: repository.sends_elsewhere(_destination(call.arguments)))
    if leaves is not False:
        return leaves
    if call.options or any(argument.split("=", 1)[0] in OTHER_DESTINATION_OPTIONS for argument in call.arguments):
        return True
    return None if CHANGES_THE_REMOTE.search(command) else False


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
    """Only a lone `git [-C dir] push [-u] origin <b>:refs/heads/<b>...` of local task branches gets no question.

    Nor does a lone push that `release_covers` accepts, or one to a folder of this computer.

    The same push written another way is denied with that form, so that the agent corrects it and nobody has to answer.
    """
    try:
        pushes = [call for call in git_calls(command) if _publishes(call)]
        return _check_pushes(command, pushes, repository_in, release_covers) if pushes else None
    except ValueError:
        if UNPARSEABLE_PUSH.search(command.replace("\\\n", " ")) or _braces_spell_push(command):
            return PUSH_IN_FULL
    return None
