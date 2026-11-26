import os
import re
import shlex
from typing import List, NamedTuple

PUNCTUATION = "();<>|&\n"
SHELLS = {"bash", "sh", "zsh"}
PREFIXES = {"sudo", "env", "command", "time", "nohup", "exec", "xargs"}
KEYWORDS = {"if", "then", "else", "elif", "do", "while", "until", "!", "{"}
GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}

HEREDOC = re.compile(r"(?<!<)<<(?!<)-?[ \t]*\\?([\"']?)([A-Za-z_]\w*)\1")
SUBSTITUTION = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
ASSIGNMENT = re.compile(r"^[A-Za-z_]\w*=")


class GitCall(NamedTuple):
    directories: List[str]
    subcommand: str
    arguments: List[str]


def strip_heredocs(command):
    kept, pending = [], []
    for line in command.split("\n"):
        if pending:
            if line.strip() == pending[0]:
                pending.pop(0)
            continue
        kept.append(line)
        pending = [match.group(2) for match in HEREDOC.finditer(line)]
    return "\n".join(kept)


def split_commands(command):
    """Raises ValueError when the quoting cannot be parsed."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=PUNCTUATION)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    commands, current = [], []
    for token in lexer:
        if token and all(char in PUNCTUATION for char in token):
            commands.append(current)
            current = []
        else:
            current.append(token)
    commands.append(current)
    return [words for words in commands if words]


def git_calls(command):
    """Raises ValueError when the quoting cannot be parsed."""
    code = strip_heredocs(command)
    for words in split_commands(code):
        yield from _git_calls_in(words)
    for match in SUBSTITUTION.finditer(_without_single_quotes(code)):
        yield from git_calls(match.group(1) or match.group(2) or "")


def _without_single_quotes(code):
    return re.sub(r"'[^']*'", "''", code)


def _git_calls_in(words):
    words = _skip_prefixes(words)
    if not words:
        return
    program = os.path.basename(words[0])
    if program in SHELLS:
        for index, word in enumerate(words[1:-1], start=1):
            if re.match(r"^-[a-z]*c$", word):
                yield from git_calls(words[index + 1])
                return
    if program == "git":
        call = _parse_git(words[1:])
        if call:
            yield call


def _skip_prefixes(words):
    index, after_prefix = 0, False
    while index < len(words):
        word = words[index]
        name = os.path.basename(word)
        if name in PREFIXES:
            after_prefix = True
        elif not (ASSIGNMENT.match(word) or word in KEYWORDS or (after_prefix and word.startswith("-"))):
            break
        index += 1
    return words[index:]


def _parse_git(words):
    directories, index = [], 0
    while index < len(words) and words[index].startswith("-"):
        if words[index] in GIT_OPTIONS_WITH_VALUE:
            if words[index] == "-C" and index + 1 < len(words):
                directories.append(words[index + 1])
            index += 1
        index += 1
    if index >= len(words):
        return None
    return GitCall(directories, words[index], words[index + 1 :])
