#!/usr/bin/env python3
"""Lists risky changes to the tests of a branch: real sleeps and clocks, skipped tests, tests that expect to fail,
test files moved to where they do not run, and fewer tests or assertions than before.
Exit 0: none. Exit 1: some. Exit 2: it could not run."""
import re
import sys
from collections import Counter

from branch_diff import BranchDiffError, file_at_base, line_problems, renames, source_changes, test_file_check

USAGE = "usage: check-test-changes.py <project-path> <base-ref>"
LINE_CHECKS = [
    (
        "real sleep",
        re.compile(
            r"\b(?:Thread|SystemClock|Task(?:<[^>]*>)?)\.sleep\s*\(|\bTimeUnit\.\w+\.sleep\s*\("
            r"|(?<![.\w])(?<!fun )(?<!func )u?sleep\s*\(|\bRunLoop\.(?:current|main)\.run\s*\("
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
    (
        "skipped test",
        re.compile(
            r"\bXCTSkip\w*|@(?:Test|Suite)\b.*\.disabled\(|@(?:[\w.]+\.)?(?:Ignore\b|Disabled\w*)"
            # A trait takes a comment or `if:`; the view modifier of the same name takes a Bool.
            r"|\.disabled\(\s*(?:\"|if:|\))|\.enabled\(\s*if:\s*false\b"
        ),
    ),
    ("expected failure", re.compile(r"\bXCTExpectFailure\s*[({]|\bwithKnownIssue\b")),
]
REAL_TIME_SCOPE = re.compile(r"\brunBlocking\b")
VIRTUAL_TIME_SCOPE = re.compile(r"\brunTest\b")
DELAY = re.compile(r"(?<![.\w])(?<!fun )delay\s*\(")
FUNCTION = re.compile(r"\bfun\s")
TEST_DECLARATION = re.compile(
    r"@(?:Parameterized|Repeated)?Test\b|@Test(?:Factory|Template)\b|\bfunc\s+test\w*\s*\("
)
ASSERTION = re.compile(
    r"\bXCTAssert\w*|\bXCTFail\b|#expect\b|#require\b|\bassert\w*\s*[(<{]|\bfail\s*\("
    # Kotest's verbs only: shouldAdd can be the name of a test, and shouldReload = true sets a property.
    r"|(?<!fun )(?<!func )\bshould(?:Not)?(?:Be|Equal|Throw|Have|Contain|Match|Start|End)(?![a-z])\w*\b(?!\s*=(?!=))"
)


def real_delay_problems(added):
    """A delay waits for real time under runBlocking and skips it under runTest.
    Only the added lines of one hunk say which one it is, up to the next function:
    a delay added to a scope that was there before is not seen."""
    problems = []
    real_time, last = False, None
    for change in added:
        follows = last is not None and (change.path, change.hunk) == (last.path, last.hunk)
        if REAL_TIME_SCOPE.search(change.text):
            real_time = True
        elif not follows or VIRTUAL_TIME_SCOPE.search(change.text) or FUNCTION.search(change.text):
            real_time = False
        if real_time and DELAY.search(change.text):
            problems.append(f"{change.path}:{change.number}: real sleep: {change.text.strip()}")
        last = change
    return problems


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


def find_problems(branch_changes, is_test_file):
    changes = [change for change in branch_changes if is_test_file(change.path)]
    added = [change for change in changes if change.sign == "+"]
    line_findings = [problem for change in added for problem in line_problems(change, LINE_CHECKS)]
    return line_findings + real_delay_problems(added) + loss_problems(changes)


def holds_tests(text):
    return bool(TEST_DECLARATION.search(text) or ASSERTION.search(text))


def tests_moved_out(project, base, is_test_file):
    return [
        f"{old}: moved to {new}, where it does not run as a test"
        for old, new in renames(project, base)
        if is_test_file(old) and not is_test_file(new) and holds_tests(file_at_base(project, base, old))
    ]


def main(arguments):
    if len(arguments) != 2:
        raise BranchDiffError(USAGE)
    project, base = arguments
    changes = source_changes(project, base)
    is_test_file = test_file_check(project, sorted({change.path for change in changes}))
    problems = find_problems(changes, is_test_file) + tests_moved_out(project, base, is_test_file)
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
