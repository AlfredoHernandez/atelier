import re

from .decision import deny
from .flags import options_before_separator

EXPANSION = re.compile(r"[$`]")
UNCLOSED_PARAMETER = re.compile(r"\$\{[^}]*$")
DEFAULT_WITH_A_DASH = re.compile(r"\$\{\w+:?[-+=]-")
DASH_ASSIGNMENT = re.compile(r"(?<![\w$-])([A-Za-z_]\w*)=\$?[\"']?-")
ASSIGNMENT_OF_MORE_WORDS = re.compile(r"(?<![\w$-])([A-Za-z_]\w*)=\$?[\"'][^\"'\n$`]*\s-")

WRITE_IT_LITERALLY = deny(
    "Atelier: nothing ran. The shell expands a word of this command, such as a variable, a substitution or braces, and "
    "it could be an option that the hook must read. Write each option literally. If a name or a value comes from "
    "another command, run that one first, and write here what it printed."
)


def _uses_one_of(word, variables):
    return any(re.search(r"\$\{?" + name + r"(?!\w)", word) for name in variables)


def _could_be_an_option(word):
    name = word.split("=", 1)[0]
    starts_as_an_option = name.startswith("-") and EXPANSION.search(name) is not None
    return EXPANSION.match(word) is not None or starts_as_an_option or UNCLOSED_PARAMETER.search(word) is not None


def has_a_word_that_could_be_an_option(arguments, command, with_value=()):
    """Also a variable in the middle of a word, when the same command sets it to text with a space and a dash."""
    adds_words = set(ASSIGNMENT_OF_MORE_WORDS.findall(command))
    words = options_before_separator(arguments, with_value)
    return any(_could_be_an_option(word) or _uses_one_of(word, adds_words) for word in words)


def holds_an_option_in_a_variable(arguments, command, with_value=()):
    """Only what the same command shows: a default that starts with a dash, or a variable that it sets to such a value.

    A variable alone is not enough: `git add "$file"` is normal work.
    """
    variables = set(DASH_ASSIGNMENT.findall(command))
    words = options_before_separator(arguments, with_value)
    return any(DEFAULT_WITH_A_DASH.search(word) or _uses_one_of(word, variables) for word in words)
