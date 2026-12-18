#!/usr/bin/env python3
"""Lists risky changes to the tests of a branch: real sleeps and clocks, skipped tests,
and fewer tests or assertions than before. Exit 0: none. Exit 1: some. Exit 2: it could not run."""
import re
import sys
from collections import Counter

from branch_diff import BranchDiffError, is_test_file, line_problems, source_changes

USAGE = "usage: check-test-changes.py <project-path> <base-ref>"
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


def find_problems(branch_changes):
    changes = [change for change in branch_changes if is_test_file(change.path)]
    added = [change for change in changes if change.sign == "+"]
    return [problem for change in added for problem in line_problems(change, LINE_CHECKS)] + loss_problems(changes)


def main(arguments):
    if len(arguments) != 2:
        raise BranchDiffError(USAGE)
    problems = find_problems(source_changes(*arguments))
    for problem in problems:
        print(problem)
    if not problems:
        print("check-test-changes: no risky changes to tests")
    return 1 if problems else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (BranchDiffError, OSError) as error:
        print(f"check-test-changes: {error}", file=sys.stderr)
        sys.exit(2)
