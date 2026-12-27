#!/usr/bin/env python3
"""Says how strict the code review of a branch must be, from the project's AGENTS.md and its changed files.
Prints the level, then each changed file that asks for that level with the line that names it.
Exit 0: it printed the level. Exit 2: it could not run."""
import re
import sys
from pathlib import Path

from branch_diff import BranchDiffError, git, read_diff

USAGE = "usage: review-level.py <project-path> <base-ref>"
LEVELS = ["light", "balanced", "strict"]
DEFAULT_LEVEL = "balanced"
BASE_FIELD = "Review"
SKIP_TESTS_FIELD = "Skip tests for"
SECTION = re.compile(r"^## Project commands\n(.*?)(?=^## |\Z)", re.DOTALL | re.MULTILINE)
FIELD = re.compile(r"^- ([A-Za-z ]+): (.+)$", re.MULTILINE)


def list_field(level):
    return f"{level.capitalize()} review for"


def project_commands(project):
    agents = Path(project, "AGENTS.md")
    section = SECTION.search(agents.read_text()) if agents.is_file() else None
    return dict(FIELD.findall(section.group(1))) if section else {}


def patterns(commands, field):
    names = [name.strip().strip("`") for name in commands.get(field, "").split(",")]
    unreadable = [name for name in names if "`" in name]
    if unreadable:
        raise BranchDiffError(
            f"cannot read '{unreadable[0]}' in {field}: write only patterns, with commas between them"
        )
    return [name for name in names if name and name != "none"]


def base_level(commands):
    level = commands.get(BASE_FIELD, DEFAULT_LEVEL).strip().strip("`")
    if level not in LEVELS:
        raise BranchDiffError(f"'{level}' is not a level for {BASE_FIELD}: use {', '.join(LEVELS)}")
    return level


def changed_files(project, base, globs=None):
    if globs is not None and not globs:
        return set()
    pathspecs = [f":(glob){name}" for name in globs or []]
    result = git(project, "diff", "--name-only", "--no-renames", "-z", base + "...HEAD", "--", *pathspecs)
    if result.returncode != 0:
        raise BranchDiffError(result.stderr.strip() or "git diff failed")
    return {path for path in result.stdout.split("\0") if path}


def file_levels(project, base, commands):
    """Maps each changed file to its level and the line that gives it.
    The three lists win over Review and Skip tests for."""
    levels = {path: (base_level(commands), BASE_FIELD) for path in changed_files(project, base)}
    for path in changed_files(project, base, patterns(commands, SKIP_TESTS_FIELD)):
        levels[path] = (LEVELS[0], SKIP_TESTS_FIELD)
    for level in LEVELS:
        for path in changed_files(project, base, patterns(commands, list_field(level))):
            levels[path] = (level, list_field(level))
    return levels


def report(commands, levels):
    if not levels:
        return [base_level(commands)]
    highest = max((level for level, _ in levels.values()), key=LEVELS.index)
    reasons = [f"{path}: {field}" for path, (level, field) in sorted(levels.items()) if level == highest]
    return [highest, *reasons]


def main(arguments):
    if len(arguments) != 2:
        raise BranchDiffError(USAGE)
    project, base = arguments
    read_diff(project, base)
    commands = project_commands(project)
    for line in report(commands, file_levels(project, base, commands)):
        print(line)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (BranchDiffError, OSError, UnicodeDecodeError) as error:
        print(f"review-level: {error}", file=sys.stderr)
        sys.exit(2)
