import os
import re

from .decision import deny
from .shell import git_calls

def _starts_that_git_accepts(option, shortest):
    return "(?:{})".format("|".join(option[:length] for length in range(len(option), shortest - 1, -1)))


# Only as a line of its own: a message may talk about these texts without using them.
LINE_START = r"(?:^|\\n|{}[= ]|{}=|^-[A-Za-z]*m)[ \t]*".format(
    _starts_that_git_accepts("--trailer", 4), _starts_that_git_accepts("--message", 3)
)
# "cursor" is also a common word: "Written with cursor-based pagination" names no tool.
CURSOR = r"(?:(?-i:Cursor)(?!-)|cursor(?!-|[ \t]+(?-i:[a-z])))"
AI_NAMES = (
    r"(?:(?:github|openai|anthropic|google)[ \t]+)?"
    r"(?:claude|" + CURSOR + r"|copilot|codex|chatgpt|gpt-?\d\w*|gemini|aider|devin|windsurf|cline)"
)
ATTRIBUTION = re.compile(
    LINE_START
    + r"(?:co-authored-by[ \t]*[:=]"
    + r"|(?:\U0001F916[ \t]*)?(?:generated|made|created|written)[ \t]+(?:with|by|using)[ \t]+\[?"
    + AI_NAMES
    + r"\b)",
    re.IGNORECASE | re.MULTILINE,
)
FILE_OPTION = re.compile(r"^(?:--file(?:=(?P<long>.*))?|-[A-Za-z]*?F(?P<short>.*))$", re.DOTALL)


def _message_files(arguments):
    for index, argument in enumerate(arguments):
        if argument == "--":
            return
        match = FILE_OPTION.match(argument)
        if not match:
            continue
        attached = match.group("long") or match.group("short")
        if attached:
            yield attached
        elif index + 1 < len(arguments):
            yield arguments[index + 1]


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return ""


def _commit_texts(command, cwd):
    """Yields nothing when the command does not commit."""
    try:
        commits = [call for call in git_calls(command) if call.subcommand == "commit"]
    except ValueError:
        if re.search(r"\bgit\b.*\bcommit\b", command, re.DOTALL):
            yield command
        return
    if not commits:
        return
    yield command
    for call in commits:
        # One argument per line: shell quotes do not count as the start of a line.
        yield "\n".join(call.arguments)
        folder = os.path.join(cwd, *map(os.path.expanduser, call.directories))
        for path in _message_files(call.arguments):
            if path != "-":
                yield _read(os.path.join(folder, os.path.expanduser(path)))


def check_attribution(command, cwd):
    if any(ATTRIBUTION.search(text) for text in _commit_texts(command, cwd)):
        return deny(
            "Atelier: commits cannot include 'Co-Authored-By' or attribution text "
            "such as 'Generated with'. Remove that line from the commit message and commit again. If the line is in "
            "another part of this command, such as a file that it writes, write that file in a command of its own "
            "and commit after it."
        )
    return None
