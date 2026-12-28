import re

SHORT_OPTIONS = re.compile(r"-[A-Za-z0-9]+")


def before_separator(arguments):
    return arguments[: arguments.index("--")] if "--" in arguments else arguments


def _end_of_short_options(argument, letters_with_value):
    if argument.startswith("--") or not argument.startswith("-"):
        return None
    return next((index + 1 for index, letter in enumerate(argument) if letter in letters_with_value), None)


def options_before_separator(arguments, with_value=()):
    """The words before `--`, without the value of each option in `with_value`, such as `-e` or `--exclude`.

    The value can be attached to a short option or be the next word, also when that word is `--`.
    """
    letters = "".join(name[1] for name in with_value if not name.startswith("--"))
    kept, is_value = [], False
    for argument in arguments:
        if is_value:
            is_value = False
            continue
        if argument == "--":
            break
        end = _end_of_short_options(argument, letters)
        kept.append(argument[:end])
        is_value = argument in with_value or end == len(argument)
    return kept


def has_flag(arguments, short, *long_names, with_value=()):
    for argument in options_before_separator(arguments, with_value):
        if argument.split("=", 1)[0] in long_names:
            return True
        if short and SHORT_OPTIONS.fullmatch(argument) and short in argument:
            return True
    return False
