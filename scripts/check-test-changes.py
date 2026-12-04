#!/usr/bin/env python3
"""Lists risky changes to the tests of a branch: real sleeps and clocks, skipped tests,
and fewer tests or assertions than before. Exit 0: none. Exit 1: some. Exit 2: it could not run."""
import re
import subprocess
import sys
from collections import Counter
from pathlib import PurePosixPath

USAGE = "usage: check-test-changes.py <project-path> <base-ref>"
SOURCE_SUFFIXES = {".swift", ".kt", ".java"}
TEST_FOLDERS = {"test", "androidTest", "testFixtures"}

ADDED_LINE_CHECKS = [
    ("real sleep", re.compile(r"\b(?:Thread\.sleep|SystemClock\.sleep|Task\.sleep|usleep|sleep)\s*\(")),
    (
        "real clock",
        re.compile(
            r"\bDate\(\)|\bDate\.now\b|\bSystem\.(?:currentTimeMillis|nanoTime)\b"
            r"|\b(?:Instant|LocalDate|LocalDateTime|ZonedDateTime)\.now\(|\bClock\.system|\bCFAbsoluteTimeGetCurrent\b"
        ),
    ),
    ("skipped test", re.compile(r"\bXCTSkip\b|\.disabled\(|@Ignore\b|@Disabled\b")),
]
TEST_DECLARATION = re.compile(r"@Test\b|\bfunc\s+test\w*\s*\(")
ASSERTION = re.compile(r"\bXCTAssert\w*|\bXCTFail\b|#expect\b|#require\b|\bassert\w*\s*\(|\bfail\s*\(")
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)")


def is_test_file(path):
    parts = PurePosixPath(path)
    if parts.suffix not in SOURCE_SUFFIXES:
        return False
    folders = parts.parts[:-1]
    if any(folder in TEST_FOLDERS or folder.endswith("Tests") for folder in folders):
        return True
    return parts.stem.endswith(("Test", "Tests"))


def is_comment(text):
    return text.lstrip().startswith(("//", "*", "/*"))


def read_diff(project, base):
    def git(*args):
        return subprocess.run(
            ["git", "-C", project, "-c", "core.quotePath=false", *args],
            capture_output=True,
            text=True,
        )

    if git("rev-parse", "--verify", "--quiet", base + "^{commit}").returncode != 0:
        _fail(f"unknown base '{base}' in {project}")
    result = git("diff", "--unified=0", "--no-color", "--no-ext-diff", "-M", base + "...HEAD")
    if result.returncode != 0:
        _fail(result.stderr.strip() or "git diff failed")
    return result.stdout.splitlines()


def _fail(message):
    print(f"check-test-changes: {message}", file=sys.stderr)
    sys.exit(2)


def find_problems(diff_lines):
    problems = []
    removed = Counter()
    added = Counter()
    old_path = new_path = None
    line_number = 0
    for line in diff_lines:
        if line.startswith("--- "):
            old_path = header_path(line, "--- a/")
        elif line.startswith("+++ "):
            new_path = header_path(line, "+++ b/")
        elif line.startswith("@@"):
            match = HUNK.match(line)
            line_number = int(match.group(1)) if match else 0
        elif line.startswith("+"):
            path = new_path
            if path and is_test_file(path) and not is_comment(line[1:]):
                problems += [f"{path}:{line_number}: {name}: {line[1:].strip()}" for name, pattern in ADDED_LINE_CHECKS if pattern.search(line[1:])]
                count_lines(added, path, line[1:])
            line_number += 1
        elif line.startswith("-"):
            path = new_path or old_path
            if path and is_test_file(path) and not is_comment(line[1:]):
                count_lines(removed, path, line[1:])
    for (path, kind), count in sorted(removed.items()):
        fewer = count - added[(path, kind)]
        if fewer > 0:
            problems.append(f"{path}: {fewer} fewer {kind}{'s' if fewer > 1 else ''} than before")
    return problems


def header_path(line, prefix):
    # Git ends the name with a tab when it has a space.
    return line[len(prefix):].rstrip("\t") if line.startswith(prefix) else None


def count_lines(counter, path, text):
    counter[(path, "test")] += len(TEST_DECLARATION.findall(text))
    counter[(path, "assertion")] += len(ASSERTION.findall(text))


def main(arguments):
    if len(arguments) != 2:
        _fail(USAGE)
    problems = find_problems(read_diff(*arguments))
    for problem in problems:
        print(problem)
    if not problems:
        print("check-test-changes: no risky changes to tests")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
