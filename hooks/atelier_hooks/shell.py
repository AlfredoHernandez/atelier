import os
import re
import shlex
from typing import List, NamedTuple, Tuple

from .expansions import (
    SUBSTITUTION_WORD,
    lift_expansions,
    substitutions_in_text,
    with_literal_braces,
    without_redirections,
)

PUNCTUATION = "();<>|&\n"
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
SHELL_OPTIONS_WITH_VALUE = re.compile(r"[-+][A-Za-z]*[oO][A-Za-z]*|--rcfile|--init-file")
# These read `-opipefail` as `-o pipefail`, so there only a final `o` takes the next word.
SHELLS_WITH_ATTACHED_NAMES = {"zsh", "ksh"}
OPTION_WITH_ITS_NAME_NEXT = re.compile(r"[-+][A-Za-z]*[oO]|--emulate")
RUNS_ITS_TEXT = re.compile(r"-[A-Za-z]*c[A-Za-z]*")
PREFIXES = {
    "sudo", "env", "command", "builtin", "time", "timeout", "nohup", "nice", "noglob", "caffeinate", "exec", "xargs",
    "coproc", "function",
}
PREFIX_OPTIONS_WITH_VALUE = {
    "sudo": set(
        "-u -g -h -p -C -D -R -r -t -T -U --user --group --host --prompt --close-from --chdir --chroot --role --type "
        "--command-timeout --other-user".split()
    ),
    "env": {"-u", "--unset", "-C", "--chdir", "-P"},
    "exec": {"-a"},
    "nice": {"-n", "--adjustment"},
    "caffeinate": {"-t", "-w"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"},
    "xargs": set(
        "-n -I -L -P -E -s -d -a -J -R -S --max-args --max-procs --max-chars --delimiter --arg-file "
        "--process-slot-var".split()
    ),
}
PREFIX_ARGUMENTS = {"timeout": 1, "function": 1}
KEYWORDS = {"if", "then", "else", "elif", "do", "while", "until", "!", "{"}
GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source"}

HEREDOC = re.compile(
    r"(?<!<)<<(?!<)-?[ \t]*"
    r"(?:(?P<mark>[\"'])(?P<quoted>[^\"'\n]+)(?P=mark)|(?P<escape>\\?)(?P<plain>[^\s;|&<>()\"'`\\]+))"
)
OPEN_SUBSTITUTION = re.compile(r"\$\([^()\"'`]*$")
BRACE_EXPANSION = re.compile(r"\{[^{}]*(?:,|\.\.)[^{}]*\}")
ASSIGNMENT = re.compile(r"^[A-Za-z_]\w*=")
SYSTEM_FOLDER = re.compile(r"^(?:/usr)?/bin/")
OTHER_FOLDER = re.compile(
    r"\bGIT_(?:DIR|WORK_TREE|COMMON_DIR|INDEX_FILE|OBJECT_DIRECTORY|NAMESPACE)="
    r"|\benv(?:\s+(?:(?:-[uP]|--unset)\s+\S+|-(?![uP]\s|-unset\s)\S+|\w+=\S*))*\s+(?:-\w*C|--chdir)"
)


class HiddenByBraces(ValueError):
    def __init__(self, calls):
        super().__init__("brace expansion")
        self.words = "\n".join(re.sub(r"[\n;|&]", " ", " ".join([call.program, *call.arguments])) for call in calls)


class ProgramCall(NamedTuple):
    directories: List[str]
    program: str
    arguments: List[str]
    is_fed_by_xargs: bool = False
    has_braces: bool = False
    is_substituted: bool = False
    path: str = ""


class GitCall(NamedTuple):
    directories: List[str]
    subcommand: str
    arguments: List[str]
    options: Tuple[str, ...] = ()
    # Without the `cd` commands before the call: the hook cannot know whether they ran.
    own_directories: Tuple[str, ...] = ()
    is_fed_by_xargs: bool = False
    # The programs that the same command runs before, such as "cd", "git fetch" or "bin/test".
    earlier: Tuple[str, ...] = ()
    # Also inside a substitution: what the outer command does before it is not known there.
    is_folder_hidden: bool = False


def _has_line(lines, text):
    return any(line.strip() == text for line in lines)


def _delimiter(heredoc):
    return heredoc.group("quoted") or heredoc.group("plain")


def _is_quoted(heredoc):
    return bool(heredoc.group("mark") or heredoc.group("escape"))


def _split_heredocs(command):
    """Returns the command without heredoc bodies, and the bodies whose substitutions the shell runs."""
    kept, expanded, pending = [], [], []
    lines = command.split("\n")
    for number, line in enumerate(lines, start=1):
        if pending:
            if line.strip() == _delimiter(pending[0]):
                pending.pop(0)
            elif not _is_quoted(pending[0]):
                expanded.append(line)
            continue
        kept.append(line)
        pending = [
            match
            for match in HEREDOC.finditer(line)
            if _starts_heredoc(line[: match.start()]) and _has_line(lines[number:], _delimiter(match))
        ]
    return "\n".join(kept), "\n".join(expanded)


def strip_heredocs(command):
    return _split_heredocs(command)[0]


def split_commands(command):
    """Raises ValueError when the quoting cannot be parsed."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=PUNCTUATION)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    commands, current = [], []
    for token in lexer:
        if token and all(char in PUNCTUATION for char in token):
            commands.append(current)
            current = []
        else:
            current.append(token)
    commands.append(current)
    return [words for words in commands if words]


def program_calls(command):
    """Raises ValueError when the quoting cannot be parsed."""
    kept, expanded = _split_heredocs(command)
    code, substituted = lift_expansions(kept.replace("\\\n", ""))
    commands = split_commands(code)
    for inner in substituted + substitutions_in_text(expanded):
        yield from (call._replace(is_substituted=True) for call in program_calls(inner))
    directories = []
    for shell_words in filter(None, map(without_redirections, commands)):
        words = list(map(with_literal_braces, shell_words))
        directories.extend(_entered_folder(words))
        has_braces = any(map(BRACE_EXPANSION.search, _skip_prefixes(shell_words)))
        for call in _program_calls_in(words):
            yield call._replace(directories=directories + call.directories, has_braces=has_braces or call.has_braces)


def git_calls(command):
    """Raises ValueError when the quoting cannot be parsed.

    Raises HiddenByBraces, after the other calls, when a brace expansion hides the words of a git call.
    """
    earlier, hidden = [], []
    names_another_folder = OTHER_FOLDER.search(command) is not None
    for call in program_calls(command):
        parsed = _parse_git(call.arguments) if call.program == "git" else None
        if call.has_braces and (call.program == "git" or BRACE_EXPANSION.search(call.program)):
            hidden.append(call)
        elif parsed:
            yield parsed._replace(
                directories=call.directories + parsed.directories,
                own_directories=tuple(parsed.directories),
                is_fed_by_xargs=call.is_fed_by_xargs,
                earlier=tuple(earlier),
                is_folder_hidden=names_another_folder or call.is_substituted,
            )
        earlier.append("git " + parsed.subcommand if parsed else SYSTEM_FOLDER.sub("", call.path))
    if hidden:
        raise HiddenByBraces(hidden)


def unreadable_words(error, command):
    """The part of the command that `git_calls` could not read."""
    return error.words if isinstance(error, HiddenByBraces) else command.replace("\\\n", " ")


def _inside_quotes(text):
    return text.count("'") % 2 == 1 or text.count('"') % 2 == 1


def _starts_heredoc(text_before):
    return not _inside_quotes(text_before) or OPEN_SUBSTITUTION.search(text_before) is not None


def _entered_folder(words):
    words = _skip_prefixes(words)
    if not words or words[0] not in ("cd", "pushd"):
        return []
    folders = [word for word in words[1:] if word == "-" or not word.startswith("-")]
    return folders if len(folders) == 1 else []


def _program_calls_in(all_words):
    words = _skip_prefixes(all_words)
    if not words:
        return
    prefixes = map(os.path.basename, all_words[: -len(words)])
    program = os.path.basename(words[0])
    text = _text_that_a_shell_runs(program, words[1:]) if program in SHELLS else None
    if text is not None:
        yield from program_calls(text)
        return
    yield ProgramCall([], program, words[1:], is_fed_by_xargs="xargs" in prefixes, path=words[0])


def _text_that_a_shell_runs(shell, arguments):
    """With `-c`, the first word after the options, also when other options or `--` come between. None without `-c`."""
    takes_the_next_word = OPTION_WITH_ITS_NAME_NEXT if shell in SHELLS_WITH_ATTACHED_NAMES else SHELL_OPTIONS_WITH_VALUE
    runs_text, index = False, 0
    while index < len(arguments):
        word = arguments[index]
        if word == "--":
            index += 1
            break
        could_hold_options = word.startswith("$") and not runs_text
        if word[:1] not in ("-", "+") and not could_hold_options:
            break
        runs_text = runs_text or RUNS_ITS_TEXT.fullmatch(word) is not None
        index += 2 if takes_the_next_word.fullmatch(word) else 1
    return arguments[index] if runs_text and index < len(arguments) else None


def _takes_a_value(word, options_with_value):
    """Whether the next word is the value of an option of `word`.

    In a group such as `-nu`, the first letter that takes a value decides. What follows it in the same word is its
    value, as in `-uroot`, and then the next word is not one.
    """
    if word in options_with_value or word.startswith("--"):
        return word in options_with_value
    takes_a_value = [("-" + letter) in options_with_value for letter in word[1:]]
    return True in takes_a_value and takes_a_value.index(True) == len(takes_a_value) - 1


def _skip_prefixes(words):
    index, prefix, pending_arguments = 0, None, 0
    while index < len(words):
        word = words[index]
        name = os.path.basename(word)
        if name in PREFIXES:
            prefix, pending_arguments = name, PREFIX_ARGUMENTS.get(name, 0)
        elif prefix and word.startswith("-"):
            if _takes_a_value(word, PREFIX_OPTIONS_WITH_VALUE.get(prefix, ())):
                index += 1
        elif pending_arguments:
            pending_arguments -= 1
        elif not (ASSIGNMENT.match(word) or word in KEYWORDS or word == SUBSTITUTION_WORD):
            break
        index += 1
    return words[index:]


def _parse_git(words):
    directories, options, index = [], [], 0
    while index < len(words) and words[index].startswith("-"):
        width = 2 if words[index] in GIT_OPTIONS_WITH_VALUE else 1
        if words[index] == "-C":
            directories.extend(words[index + 1 : index + 2])
        else:
            options.extend(words[index : index + width])
        index += width
    if index >= len(words):
        return None
    return GitCall(directories, words[index], words[index + 1 :], tuple(options))
