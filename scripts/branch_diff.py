import os
import re
import subprocess
from collections import namedtuple
from pathlib import PurePosixPath

SOURCE_SUFFIXES = {".swift", ".kt", ".java"}
TEST_SOURCE_SET = re.compile(r"(?:test|androidTest)(?:s|ing|[A-Z]\w*)?")
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)")

Change = namedtuple("Change", "path sign number text")


class BranchDiffError(Exception):
    pass


def is_source_file(path):
    return PurePosixPath(path).suffix in SOURCE_SUFFIXES


def is_test_file(path):
    if not is_source_file(path):
        return False
    path = PurePosixPath(path)
    if any(is_test_folder(folder) for folder in path.parts[:-1]):
        return True
    return path.stem.endswith(("Test", "Tests"))


def is_test_folder(name):
    return (
        name.endswith("Tests")
        or is_source_set_of_tests(name)
        or name.lower().endswith("testkit")
        or any(TEST_SOURCE_SET.fullmatch(part) for part in re.split(r"[-_.]", name))
    )


def is_source_set_of_tests(name):
    # commonTest is a source set of tests; SpeedTest is a feature of an app.
    return name.endswith("Test") and name[:1].islower()


def is_comment(text):
    return text.lstrip().startswith(("//", "*", "/*"))


def line_problems(change, checks):
    return [
        f"{change.path}:{change.number}: {name}: {change.text.strip()}"
        for name, pattern in checks
        if pattern.search(change.text)
    ]


def git(project, *args):
    return subprocess.run(
        ["git", "-C", project, "-c", "core.quotePath=false", *args],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )


def source_changes(project, base):
    """Changed lines of Swift, Kotlin and Java files since the branch left base, without comment lines.
    A removed line has no number. Raises BranchDiffError when git cannot compare them."""
    return [
        change
        for change in parse_diff(read_diff(project, base))
        if change.path and is_source_file(change.path) and not is_comment(change.text)
    ]


def renames(project, base):
    """Old and new path of each file that the branch moved, as git pairs them.
    Raises BranchDiffError when git cannot compare them."""
    result = git(project, "diff", "--name-status", "--diff-filter=R", "-M", "-z", base + "...HEAD")
    if result.returncode != 0:
        raise BranchDiffError(result.stderr.strip() or "git diff failed")
    fields = result.stdout.split("\0")
    return list(zip(fields[1::3], fields[2::3]))


def read_diff(project, base):
    top = git(project, "rev-parse", "--show-toplevel")
    if top.returncode != 0 or not os.path.samefile(top.stdout.strip(), project):
        raise BranchDiffError(f"not the root of a git repository: {project}")
    if git(project, "rev-parse", "--verify", "--quiet", base + "^{commit}").returncode != 0:
        raise BranchDiffError(f"unknown base '{base}' in {project}")
    result = git(
        project, "diff", "--unified=0", "--no-color", "--no-ext-diff", "-M",
        "--src-prefix=a/", "--dst-prefix=b/", base + "...HEAD",
    )
    if result.returncode != 0:
        raise BranchDiffError(result.stderr.strip() or "git diff failed")
    return result.stdout.splitlines()


def header_path(line, prefix):
    # Git ends the name with a tab when it has a space.
    return line[len(prefix):].rstrip("\t") if line.startswith(prefix) else None


def parse_diff(lines):
    old_path = new_path = None
    in_header = False
    number = 0
    for line in lines:
        if line.startswith("diff --git "):
            in_header, old_path, new_path = True, None, None
        elif in_header and line.startswith("--- "):
            old_path = header_path(line, "--- a/")
        elif in_header and line.startswith("+++ "):
            new_path = header_path(line, "+++ b/")
        elif line.startswith("@@"):
            in_header = False
            match = HUNK.match(line)
            number = int(match.group(1)) if match else 0
        elif not in_header and line[:1] == "+":
            yield Change(new_path, "+", number, line[1:])
            number += 1
        elif not in_header and line[:1] == "-":
            yield Change(new_path or old_path, "-", None, line[1:])
