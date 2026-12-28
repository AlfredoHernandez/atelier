import functools
import itertools
import os
import re
import subprocess
from collections import namedtuple
from pathlib import Path, PurePosixPath

SOURCE_SUFFIXES = {".swift", ".kt", ".java"}
TEST_SOURCE_SET = re.compile(r"(?:test|androidTest)(?:s|ing|[A-Z]\w*)?")
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)")

Change = namedtuple("Change", "path sign number text hunk")


class BranchDiffError(Exception):
    pass


def is_source_file(path):
    return PurePosixPath(path).suffix in SOURCE_SUFFIXES


def is_test_file(path, holds_tests=lambda folder: False):
    """`holds_tests` decides for a folder such as MyAppTest or SpeedTest, whose name fits tests and an app feature."""
    if not is_source_file(path):
        return False
    path = PurePosixPath(path)
    folders = list(reversed(path.parents))[1:]
    if any(is_test_folder(folder.name) or (folder.name.endswith("Test") and holds_tests(folder)) for folder in folders):
        return True
    return path.stem.endswith(("Test", "Tests"))


def is_named_as_a_test_of(path, folder):
    """A test in a test folder of its own below `folder`, such as App/AppTests, says nothing about `folder`."""
    path = PurePosixPath(path)
    if not is_source_file(path) or folder not in path.parents:
        return False
    if any(is_test_folder(name) for name in path.relative_to(folder).parts[:-1]):
        return False
    return path.stem.endswith("Tests") or (path.stem.endswith("Test") and path.stem != folder.name)


def test_file_check(project, changed_paths):
    """The `is_test_file` of one branch: a folder whose name ends in Test holds tests
    when a file in it is named as a test, on disk or among the changed paths."""

    @functools.lru_cache(maxsize=None)
    def holds_tests(folder):
        on_disk = (path.relative_to(project).as_posix() for path in Path(project, folder).rglob("*Test*"))
        return any(is_named_as_a_test_of(path, folder) for path in itertools.chain(changed_paths, on_disk))

    return lambda path: is_test_file(path, holds_tests)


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


def file_at_base(project, base, path):
    """The text that the file had where the branch left base, or nothing if git cannot show it."""
    start = git(project, "merge-base", base, "HEAD").stdout.strip()
    shown = git(project, "show", f"{start}:{path}")
    return shown.stdout if start and shown.returncode == 0 else ""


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
    number = hunk = 0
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
            hunk += 1
        elif not in_header and line[:1] == "+":
            yield Change(new_path, "+", number, line[1:], hunk)
            number += 1
        elif not in_header and line[:1] == "-":
            yield Change(new_path or old_path, "-", None, line[1:], hunk)
