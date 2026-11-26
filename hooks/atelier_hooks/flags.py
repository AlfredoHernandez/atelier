import re


def _options(arguments):
    return arguments[: arguments.index("--")] if "--" in arguments else arguments


def has_flag(arguments, short, *long_names):
    for argument in _options(arguments):
        if argument.split("=", 1)[0] in long_names:
            return True
        if short and re.match(r"^-[A-Za-z]+$", argument) and short in argument:
            return True
    return False
