import os
import re

from .decision import deny
from .paths import PROJECTS, case_folder, is_inside
from .shell import program_calls

APP_PLATFORMS = {"ios", "android", "macos"}
SECTION = re.compile(r"^## Project commands\n(.*?)(?=^## |\Z)", re.DOTALL | re.MULTILINE)
PLATFORM = re.compile(r"^- Platform:[ \t]*`?(\w+)", re.MULTILINE)
MEDIA_LINE = re.compile(r"(?:^|\n)[ \t]*Media:[ \t]*\S")
BODY_OPTION = re.compile(r"^(?:--(?P<long>body-file|body)(?:=(?P<long_value>.*))?|-(?P<short>[Fb])(?P<value>.*))$", re.DOTALL)


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return ""


def _bodies(arguments, folder, command):
    """The text of each body option. Empty for one that the hook cannot read."""
    for index, argument in enumerate(arguments):
        match = BODY_OPTION.match(argument)
        if not match:
            continue
        attached = match.group("long_value") or match.group("value")
        value = attached or next(iter(arguments[index + 1 :]), "")
        if match.group("long") == "body" or match.group("short") == "b":
            yield value
        elif value == "-":
            yield command
        else:
            yield _read(os.path.join(folder, os.path.expanduser(value)))


def _platform(folder, root):
    """None outside a project of the workspace."""
    projects = os.path.join(os.path.realpath(root), PROJECTS)
    fold = case_folder(projects)
    target = os.path.realpath(folder)
    if fold(target) == fold(projects) or not is_inside(target, projects, fold):
        return None
    name = os.path.relpath(fold(target), fold(projects)).split(os.sep)[0]
    section = SECTION.search(_read(os.path.join(projects, name, "AGENTS.md")))
    found = PLATFORM.search(section.group(1)) if section else None
    return found.group(1) if found else None


def _created_prs(command):
    try:
        calls = list(program_calls(command))
    except ValueError:
        return []
    return [call for call in calls if call.program == "gh" and call.arguments[:2] in (["pr", "create"], ["pr", "new"])]


def check_pr_media(command, cwd, root):
    for call in _created_prs(command):
        folder = os.path.join(cwd, *map(os.path.expanduser, call.directories))
        if _platform(folder, root) not in APP_PLATFORMS:
            continue
        if not any(MEDIA_LINE.search(body) for body in _bodies(call.arguments[2:], folder, command)):
            return deny(
                "Atelier: the PR of an app needs a `Media:` line in its body. If the change shows on screen, record "
                "it first with the `atelier-record-demo` skill, then write `Media: recorded, the link follows` and "
                "publish the files once the PR is open. If not, write `Media: none,` and why. Pass the body with "
                "`--body-file` and a path written in full, of a file that another command wrote before."
            )
    return None
