import os
import re

from .decision import deny
from .shell import git_calls

# Solo como línea propia: un mensaje puede hablar de estos textos sin usarlos.
LINE_START = r"(?:^|\\n|--trailer[= ]|--message=|^-[A-Za-z]*m)[ \t]*"
ATTRIBUTION = re.compile(
    LINE_START
    + r"(?:co-authored-by[ \t]*[:=]"
    + r"|(?:\U0001F916[ \t]*)?(?:generated|made)[ \t]+(?:with|by)[ \t]+\[?(?:claude|cursor|copilot|codex)\b)",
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
        # Cada argumento en su línea: las comillas del shell no cuentan como inicio de línea.
        yield "\n".join(call.arguments)
        folder = os.path.join(cwd, *map(os.path.expanduser, call.directories))
        for path in _message_files(call.arguments):
            if path != "-":
                yield _read(os.path.join(folder, os.path.expanduser(path)))


def check_attribution(command, cwd):
    if any(ATTRIBUTION.search(text) for text in _commit_texts(command, cwd)):
        return deny(
            "Atelier: el commit no puede llevar 'Co-Authored-By' ni textos de atribución "
            "como 'Generated with'. Quita esa línea y repite el commit."
        )
    return None
