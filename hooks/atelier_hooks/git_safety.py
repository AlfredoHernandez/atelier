import re

from .decision import ask
from .shell import git_calls


def _options(arguments):
    return arguments[: arguments.index("--")] if "--" in arguments else arguments


def _has_flag(arguments, short, *long_names):
    for argument in _options(arguments):
        if argument.split("=", 1)[0] in long_names:
            return True
        if short and re.match(r"^-[A-Za-z]+$", argument) and short in argument:
            return True
    return False


def _forced_push(arguments):
    return _has_flag(arguments, "f", "--force", "--force-with-lease") or any(
        argument.startswith("+") for argument in arguments
    )


def _hard_reset(arguments):
    return _has_flag(arguments, None, "--hard")


def _forced_clean(arguments):
    if _has_flag(arguments, "n", "--dry-run"):
        return False
    return _has_flag(arguments, "f", "--force")


def _add_everything(arguments):
    return _has_flag(arguments, "A", "--all", "--no-ignore-removal")


RISKS = {
    "push": (_forced_push, "git push --force"),
    "reset": (_hard_reset, "git reset --hard"),
    "clean": (_forced_clean, "git clean -f"),
    "add": (_add_everything, "git add -A"),
}

UNPARSEABLE_RISK = re.compile(
    r"\bgit\b.*(push\b.*(\s-f\b|--force)|reset\b.*--hard|clean\b.*\s-\w*f|add\b.*(\s-A\b|--all))",
    re.DOTALL,
)


def _permission(name):
    return ask("Atelier: '{}' puede perder trabajo. Necesita el permiso del usuario.".format(name))


def check_git_safety(command):
    try:
        for call in git_calls(command):
            is_risky, name = RISKS.get(call.subcommand, (None, None))
            if is_risky and is_risky(call.arguments):
                return _permission(name)
    except ValueError:
        if UNPARSEABLE_RISK.search(command):
            return _permission("un comando de git que no se pudo analizar")
    return None
