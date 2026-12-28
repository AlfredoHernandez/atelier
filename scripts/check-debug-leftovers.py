#!/usr/bin/env python3
"""Lists the debug prints and logs that a branch adds to Swift, Kotlin and Java code outside tests.
Exit 0: none. Exit 1: some. Exit 2: it could not run."""
import re
import sys

from branch_diff import BranchDiffError, line_problems, source_changes, test_file_check

USAGE = "usage: check-debug-leftovers.py <project-path> <base-ref>"
LINE_CHECKS = [
    (
        "debug print",
        re.compile(
            r"(?<![.\w])(?<!func )(?<!fun )(?<!void )(?:print|println|debugPrint|dump|NSLog)\s*\("
            r"|\bSystem\.(?:out|err)\.print|\bprintStackTrace\s*\(|\b_(?:print|log)Changes\s*\("
            # Combine's print starts a line of a chain; printer.print(page) does not.
            r"|\bSwift\.(?:print|debugPrint|dump)\s*\(|^\s*\.print\s*\("
        ),
    ),
    ("debug log", re.compile(r"\b(?:Log|Timber(?:\.tag\([^)]*\))?)\.[dv]\s*\(|\b\w*[Ll]ogger\.debug\s*\(")),
]


def find_problems(changes, is_test_file):
    added = [change for change in changes if change.sign == "+" and not is_test_file(change.path)]
    return [problem for change in added for problem in line_problems(change, LINE_CHECKS)]


def main(arguments):
    if len(arguments) != 2:
        raise BranchDiffError(USAGE)
    changes = source_changes(*arguments)
    problems = find_problems(changes, test_file_check(arguments[0], sorted({change.path for change in changes})))
    for problem in problems:
        print(problem)
    if not problems:
        print("check-debug-leftovers: no debug prints or logs added")
    return 1 if problems else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (BranchDiffError, OSError) as error:
        print(f"check-debug-leftovers: {error}", file=sys.stderr)
        sys.exit(2)
