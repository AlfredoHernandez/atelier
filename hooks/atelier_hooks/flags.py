import re

SHORT_OPTIONS = re.compile(r"-[A-Za-z0-9]+")


def _options(arguments):
    return arguments[: arguments.index("--")] if "--" in arguments else arguments


def _value_position(argument, with_value):
    if not with_value or argument.startswith("--") or not argument.startswith("-"):
        return None
    return next((index for index, letter in enumerate(argument) if letter in with_value), None)


def _without_values(arguments, with_value):
    """Cuts the value of each short option in `with_value`, attached or in the next word: it is not a flag."""
    kept, is_value = [], False
    for argument in arguments:
        position = None if is_value else _value_position(argument, with_value)
        if not is_value:
            kept.append(argument if position is None else argument[:position])
        is_value = position == len(argument) - 1
    return kept


def has_flag(arguments, short, *long_names, with_value=""):
    for argument in _without_values(_options(arguments), with_value):
        if argument.split("=", 1)[0] in long_names:
            return True
        if short and SHORT_OPTIONS.fullmatch(argument) and short in argument:
            return True
    return False
