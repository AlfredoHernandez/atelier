#!/usr/bin/env python3
"""Writes a draft AGENTS.md in a project that has none, from what the files of its repo show.
Exit 0: written. Exit 1: the project has one, and nothing changed. Exit 2: it could not run."""
import os
import sys

from project_commands import draft

USAGE = "usage: draft-agents.py <project-path>"


class DraftError(Exception):
    pass


def write_new(path, text):
    """False when something is there, also a link that points nowhere."""
    try:
        file = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    except FileExistsError:
        return False
    with os.fdopen(file, "w", encoding="utf-8") as agents:
        agents.write(text)
    return True


def main(arguments):
    if len(arguments) != 1:
        raise DraftError(USAGE)
    project = arguments[0]
    if not os.path.isdir(project):
        raise DraftError(f"{project} is not a folder")
    return 0 if write_new(os.path.join(project, "AGENTS.md"), draft(project)) else 1


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (DraftError, OSError) as error:
        print(f"draft-agents: {error}", file=sys.stderr)
        sys.exit(2)
