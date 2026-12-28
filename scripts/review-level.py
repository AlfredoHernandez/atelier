#!/usr/bin/env python3
"""Says how strict the code review of a branch must be, from the project's AGENTS.md and its changed files.
Prints the level, then each changed file that asks for that level with the line that names it.
A file never gets a lower level than the AGENTS.md of the base gives it.
Exit 0: it printed the level. Exit 2: it could not run, or it could not read a review line of ## Project commands."""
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
FIELD = re.compile(r"^- ([^:]+): (\S.*)$")
LIST_ITEM = re.compile(r"^\s*[-*+]\s*(.*)$")
REVIEW_WORD = re.compile(r"\breview\b", re.IGNORECASE)


def list_field(level):
    return f"{level.capitalize()} review for"


REVIEW_FIELDS = [BASE_FIELD, *(list_field(level) for level in LEVELS)]
READ_FIELDS = [*REVIEW_FIELDS, SKIP_TESTS_FIELD]
OTHER_FIELDS_ABOUT_REVIEWS = ["Ticket review"]


def project_commands(text, source):
    section = SECTION.search(text)
    return read_fields(section.group(1).splitlines(), source) if section else {}


def read_fields(lines, source):
    commands = {}
    last_field = None
    for line in lines:
        if not line.strip():
            continue
        field = FIELD.match(line)
        require_exact_review_field(line, field.group(1) if field else None, source)
        if line[0].isspace():
            require_no_lines_under(last_field, source)
            continue
        last_field = field.group(1) if field else None
        if last_field in READ_FIELDS:
            require_new(last_field, commands, source)
            commands[last_field] = field.group(2)
    return commands


def require_no_lines_under(field, source):
    if field in REVIEW_FIELDS:
        raise BranchDiffError(
            f"'{field}' in {source} has lines under it: write its patterns in one line, with commas between them"
        )


def require_exact_review_field(line, field, source):
    item = LIST_ITEM.match(line)
    label = item.group(1).split(":", 1)[0] if item else ""
    if REVIEW_WORD.search(label) and field not in REVIEW_FIELDS + OTHER_FIELDS_ABOUT_REVIEWS:
        raise BranchDiffError(
            f"cannot read this line of ## Project commands in {source}: '{line}'. "
            f"Write it as '- {list_field(LEVELS[-1])}: `path/**`' or '- {BASE_FIELD}: {LEVELS[-1]}'"
        )


def require_new(field, commands, source):
    if field in commands:
        raise BranchDiffError(f"'{field}' is in ## Project commands of {source} more than once: join the lines")


def pattern(text, field):
    name = text.strip()
    in_backticks = len(name) > 1 and name[0] == name[-1] == "`"
    inner = name[1:-1] if in_backticks else name
    if any(sign in inner for sign in "`{}") or (" " in inner and not in_backticks):
        raise BranchDiffError(
            f"cannot read '{name}' in {field}: write only patterns, each in backticks, with commas between them. "
            "Git does not read {a,b}: write each one"
        )
    return inner


def patterns(commands, field):
    names = [pattern(text, field) for text in commands.get(field, "").split(",")]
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


def agents_file_of_base(project, base):
    result = git(project, "show", f"{base}:AGENTS.md")
    return result.stdout if result.returncode == 0 else ""


def higher(first, second):
    return max(first, second, key=LEVELS.index)


def never_lower_than_base(levels, base_levels, source):
    def choose(path):
        level, field = levels[path]
        base_level_of_path, base_field = base_levels[path]
        if higher(level, base_level_of_path) == level:
            return level, field
        return base_level_of_path, f"{base_field} in {source}"

    return {path: choose(path) for path in levels}


def report(project_level, levels):
    if not levels:
        return [project_level]
    highest = max((level for level, _ in levels.values()), key=LEVELS.index)
    reasons = [f"{path}: {field}" for path, (level, field) in sorted(levels.items()) if level == highest]
    return [highest, *reasons]


def main(arguments):
    if len(arguments) != 2:
        raise BranchDiffError(USAGE)
    project, base = arguments
    read_diff(project, base)
    agents = Path(project, "AGENTS.md")
    source = f"AGENTS.md of {base}"
    commands = project_commands(agents.read_text() if agents.is_file() else "", "AGENTS.md")
    base_commands = project_commands(agents_file_of_base(project, base), source)
    levels = never_lower_than_base(
        file_levels(project, base, commands), file_levels(project, base, base_commands), source
    )
    for line in report(higher(base_level(commands), base_level(base_commands)), levels):
        print(line)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (BranchDiffError, OSError, UnicodeDecodeError) as error:
        print(f"review-level: {error}", file=sys.stderr)
        sys.exit(2)
