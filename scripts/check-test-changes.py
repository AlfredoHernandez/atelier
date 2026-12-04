#!/usr/bin/env python3
"""Lists risky changes to the tests of a branch: real sleeps and clocks, skipped tests,
and fewer tests or assertions than before. Exit 0: none. Exit 1: some. Exit 2: it could not run."""
import os
import re
import subprocess
import sys
from collections import Counter, namedtuple
from pathlib import PurePosixPath

USAGE = "usage: check-test-changes.py <project-path> <base-ref>"
SOURCE_SUFFIXES = {".swift", ".kt", ".java"}
TEST_SOURCE_SET = re.compile(r"(?:test|androidTest)(?:s|ing|[A-Z]\w*)?")

LINE_CHECKS = [
    (
        "real sleep",
        re.compile(
            r"\b(?:Thread|SystemClock|Task)\.sleep\s*\(|\bTimeUnit\.\w+\.sleep\s*\("
            r"|(?<![.\w])(?<!fun )(?<!func )u?sleep\s*\("
        ),
    ),
    (
        "real clock",
        re.compile(
            r"\bDate\(\)|\bDate\.now\b|\bSystem\.(?:currentTimeMillis|nanoTime)\b"
            r"|\b(?:Instant|LocalDate|LocalDateTime|LocalTime|OffsetDateTime|ZonedDateTime)\.now\("
            r"|\bClock\.(?:system|System\.now\()|\bSystemClock\.(?:elapsedRealtime|uptimeMillis)\b"
            r"|\b(?:Continuous|Suspending)Clock\(\)|\bDispatchTime\.now\(|\bCFAbsoluteTimeGetCurrent\b"
        ),
    ),
    ("skipped test", re.compile(r"\bXCTSkip\w*|@(?:Test|Suite)\b.*\.disabled\(|@Ignore\b|@Disabled\w*")),
]
TEST_DECLARATION = re.compile(r"@Test\b|\bfunc\s+test\w*\s*\(")
ASSERTION = re.compile(
    r"\bXCTAssert\w*|\bXCTFail\b|#expect\b|#require\b|\bassert\w*\s*[(<{]|\bfail\s*\("
)
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)")

Change = namedtuple("Change", "path sign number text")


def is_test_file(path):
    path = PurePosixPath(path)
    if path.suffix not in SOURCE_SUFFIXES:
        return False
    if any(is_test_folder(folder) for folder in path.parts[:-1]):
        return True
    return path.stem.endswith(("Test", "Tests"))


def is_test_folder(name):
    return (
        name.endswith(("Test", "Tests"))
        or name.lower().endswith("testkit")
        or any(TEST_SOURCE_SET.fullmatch(part) for part in re.split(r"[-_.]", name))
    )


def is_comment(text):
    return text.lstrip().startswith(("//", "*", "/*"))


def fail(message):
    print(f"check-test-changes: {message}", file=sys.stderr)
    sys.exit(2)


def git(project, *args):
    return subprocess.run(
        ["git", "-C", project, "-c", "core.quotePath=false", *args],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )


def read_diff(project, base):
    top = git(project, "rev-parse", "--show-toplevel")
    if top.returncode != 0 or not os.path.samefile(top.stdout.strip(), project):
        fail(f"not the root of a git repository: {project}")
    if git(project, "rev-parse", "--verify", "--quiet", base + "^{commit}").returncode != 0:
        fail(f"unknown base '{base}' in {project}")
    result = git(
        project, "diff", "--unified=0", "--no-color", "--no-ext-diff", "-M",
        "--src-prefix=a/", "--dst-prefix=b/", base + "...HEAD",
    )
    if result.returncode != 0:
        fail(result.stderr.strip() or "git diff failed")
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


def line_problems(change):
    return [
        f"{change.path}:{change.number}: {name}: {change.text.strip()}"
        for name, pattern in LINE_CHECKS
        if pattern.search(change.text)
    ]


def count_tests_and_assertions(text):
    return Counter(test=1 if TEST_DECLARATION.search(text) else 0, assertion=len(ASSERTION.findall(text)))


def loss_problems(changes):
    balance = {"test": Counter(), "assertion": Counter()}
    for change in changes:
        step = 1 if change.sign == "+" else -1
        for kind, count in count_tests_and_assertions(change.text).items():
            balance[kind][change.path] += step * count
    problems = []
    for kind, by_path in balance.items():
        gained = sum(count for count in by_path.values() if count > 0)
        note = f" ({gained} added in other test files)" if gained else ""
        for path, count in sorted(by_path.items()):
            if count < 0:
                problems.append(f"{path}: {-count} fewer {kind}{'s' if count < -1 else ''} than before{note}")
    return problems


def find_problems(diff_lines):
    changes = [
        change
        for change in parse_diff(diff_lines)
        if change.path and is_test_file(change.path) and not is_comment(change.text)
    ]
    added = [change for change in changes if change.sign == "+"]
    return [problem for change in added for problem in line_problems(change)] + loss_problems(changes)


def main(arguments):
    if len(arguments) != 2:
        fail(USAGE)
    problems = find_problems(read_diff(*arguments))
    for problem in problems:
        print(problem)
    if not problems:
        print("check-test-changes: no risky changes to tests")
    return 1 if problems else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except OSError as error:
        fail(error)
