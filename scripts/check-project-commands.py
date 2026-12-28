#!/usr/bin/env python3
"""Lists what is wrong in the ## Project commands of a project's AGENTS.md. It runs none of the commands.
Exit 0: nothing. Exit 1: some findings. Exit 2: it could not run."""
import os
import sys
from pathlib import Path

from project_commands import findings

USAGE = "usage: atelier check-project <name or path>"
ROOT = Path(__file__).resolve().parent.parent


class CheckError(Exception):
    pass


def project_folder(argument):
    registered = ROOT / "repositories" / argument
    is_a_name = os.sep not in argument and argument not in (os.curdir, os.pardir)
    for folder in (registered, Path(argument)) if is_a_name else (Path(argument),):
        if folder.is_dir():
            return folder.resolve()
    raise CheckError(f"no project '{argument}': give a name in repositories/ or the path of a folder")


def shown_name(path):
    return os.path.relpath(path, ROOT) if ROOT in path.parents else str(path)


def main(arguments):
    if len(arguments) != 1 or arguments[0].startswith("-"):
        raise CheckError(USAGE)
    project = project_folder(arguments[0])
    agents = project / "AGENTS.md"
    if not agents.is_file():
        raise CheckError(f"{shown_name(project)} has no AGENTS.md")
    found = findings(agents.read_text(encoding="utf-8", errors="replace"), str(project))
    for finding in found:
        print(finding)
    if not found:
        print(f"check-project-commands: no problems in {shown_name(agents)}")
    return 1 if found else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (CheckError, OSError) as error:
        print(f"check-project-commands: {error}", file=sys.stderr)
        sys.exit(2)
