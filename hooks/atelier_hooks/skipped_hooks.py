import re

from .decision import deny
from .flags import SHORT_OPTIONS, options_before_separator
from .hidden_options import WRITE_IT_LITERALLY, holds_an_option_in_a_variable
from .shell import HiddenByBraces, git_calls, unreadable_words

NO_VERIFY = "--no-verify"
# The shortest start that git reads as this option and not as `--no-verbose`.
SHORTEST_START = "--no-veri"
OPTIONS_WITH_VALUE = {
    "commit": (
        "-m", "--message", "-F", "--file", "-C", "--reuse-message", "-c", "--reedit-message", "-t", "--template",
        "--fixup", "--squash", "--author", "--date", "--cleanup", "--trailer", "--pathspec-from-file",
    ),
    "push": ("-o", "--push-option", "--repo", "--receive-pack", "--exec"),
}
# In `git push`, `-n` is `--dry-run`.
SHORT_FORM = {"commit": "n", "push": None}
# `-uno` and `-S<key>` carry a value that is not an option.
LETTERS_WITH_AN_ATTACHED_VALUE = re.compile(r"[uS].*")

SEPARATOR = re.compile(r"[\n;|&]")
GIT = re.compile(r"\bgit\b")
SUBCOMMAND = re.compile(r"\b(commit|push)\b")
SKIP_IN_TEXT = {
    "commit": re.compile(r"--no-veri|[\s{,]-[A-RT-Za-tv-z]*n[A-Za-z]*(?=[\s,}]|$)"),
    "push": re.compile(r"--no-veri"),
}

FIX_WHAT_IT_REPORTS = deny(
    "Atelier: nothing ran. '--no-verify' (or 'git commit -n') skips the project's git hooks. Fix what the hook "
    "reports, and run the command again without that option."
)


def _is_no_verify(option, short):
    name = option.split("=", 1)[0]
    if name.startswith("--"):
        return name.startswith(SHORTEST_START) and NO_VERIFY.startswith(name)
    return bool(short) and SHORT_OPTIONS.fullmatch(name) and short in LETTERS_WITH_AN_ATTACHED_VALUE.sub("", name)


def _check_call(call, command):
    with_value = OPTIONS_WITH_VALUE[call.subcommand]
    options = options_before_separator(call.arguments, with_value)
    if any(_is_no_verify(option, SHORT_FORM[call.subcommand]) for option in options):
        return FIX_WHAT_IT_REPORTS
    if holds_an_option_in_a_variable(call.arguments, command, with_value):
        return WRITE_IT_LITERALLY
    return None


def _skips_in_part(part):
    git = GIT.search(part)
    subcommand = SUBCOMMAND.search(part, git.end()) if git else None
    return subcommand is not None and SKIP_IN_TEXT[subcommand.group(1)].search(part, subcommand.end()) is not None


def _could_skip_hooks(text):
    return any(map(_skips_in_part, SEPARATOR.split(text)))


def check_skipped_hooks(command):
    try:
        for call in git_calls(command):
            decision = _check_call(call, command) if call.subcommand in OPTIONS_WITH_VALUE else None
            if decision:
                return decision
    except HiddenByBraces as error:
        return WRITE_IT_LITERALLY if _could_skip_hooks(unreadable_words(error, command)) else None
    except ValueError as error:
        return FIX_WHAT_IT_REPORTS if _could_skip_hooks(unreadable_words(error, command)) else None
    return None
