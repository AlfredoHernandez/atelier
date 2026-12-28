import re

from .decision import deny

EXPANSION = re.compile(r"[$`]")
DEFAULT_WITH_A_DASH = re.compile(r"\$\{\w+:?[-+=]-")
DASH_ASSIGNMENT = re.compile(r"(?<![\w$])([A-Za-z_]\w*)=\$?[\"']?-")

WRITE_IT_LITERALLY = deny(
    "Atelier: nothing ran. The shell expands a word of this command, such as a variable, a substitution or braces, and "
    "it could be an option that the hook must read. Write each option literally. If a name or a value comes from "
    "another command, run that one first, and write here what it printed."
)


def _before_separator(arguments):
    return arguments[: arguments.index("--")] if "--" in arguments else arguments


def could_be_an_option(word):
    name = word.split("=", 1)[0]
    return EXPANSION.match(word) is not None or (name.startswith("-") and EXPANSION.search(name) is not None)


def has_a_word_that_could_be_an_option(arguments):
    return any(map(could_be_an_option, _before_separator(arguments)))


def _uses(word, variable):
    return re.search(r"\$\{?" + variable + r"(?!\w)", word) is not None


def holds_an_option_in_a_variable(arguments, command):
    """Only what the same command shows: a default that starts with a dash, or a variable that it sets to such a value.

    A variable alone is not enough: `git add "$file"` is normal work.
    """
    words = _before_separator(arguments)
    variables = set(DASH_ASSIGNMENT.findall(command))
    return any(DEFAULT_WITH_A_DASH.search(word) or any(_uses(word, name) for name in variables) for word in words)
