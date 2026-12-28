#!/usr/bin/env python3
"""Exit 0: compared, whatever changed. Exit 2: it could not compare."""
import json
import sys
from collections import defaultdict
from math import comb
from pathlib import Path

USAGE = "usage: compare-evals.py <folder-before> <folder-after>"
CHANCE_LIMIT = 0.05


class ResultsError(Exception):
    pass


def read_cases(folder):
    try:
        cases = json.loads((Path(folder) / "results.json").read_text())["cases"]
        valid = all(isinstance(case["name"], str) and isinstance(case["passed"], bool) for case in cases)
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ResultsError(f"cannot read the results in {folder}: {error}")
    if not valid:
        raise ResultsError(f"not the results of agent-evals.py: {folder}")
    return cases


def finished_outcomes(cases):
    outcomes = defaultdict(list)
    for case in cases:
        if case.get("finished", True):
            outcomes[case["name"]].append(case["passed"])
            for mark, right in case.get("marks", {}).items():
                outcomes[f"{case['name']}: {mark}"].append(right)
    return outcomes


def unfinished_counts(cases):
    counts = defaultdict(int)
    for case in cases:
        if not case.get("finished", True):
            counts[case["name"]] += 1
    return counts


def rate(outcomes):
    return sum(outcomes) / len(outcomes)


def chance_of_difference(before, after):
    """Two-sided p-value of Fisher's exact test."""
    passed = sum(before) + sum(after)
    total = len(before) + len(after)

    def ways(passed_before):
        return comb(len(before), passed_before) * comb(len(after), passed - passed_before)

    possible = range(max(0, passed - len(after)), min(len(before), passed) + 1)
    return sum(ways(count) for count in possible if ways(count) <= ways(sum(before))) / comb(total, passed)


def change_line(name, before, after):
    label = "better" if rate(after) > rate(before) else "worse "
    note = " (may be chance)" if chance_of_difference(before, after) >= CHANCE_LIMIT else ""
    return f"{label} {name}: {sum(before)} of {len(before)} -> {sum(after)} of {len(after)}{note}"


def change_lines(before, after):
    shared = sorted(before.keys() & after.keys())
    if not shared:
        return ["no case ran on both sides"]
    changed = [name for name in shared if rate(before[name]) != rate(after[name])]
    return [change_line(name, before[name], after[name]) for name in changed] or ["no pass rate changed"]


def unfinished_lines(side, cases):
    return [f"{side}: {name}: {count} did not finish" for name, count in sorted(unfinished_counts(cases).items())]


def unmatched_lines(side, names):
    return [f"only {side}: {', '.join(sorted(names))}"] if names else []


def report(cases_before, cases_after):
    before, after = finished_outcomes(cases_before), finished_outcomes(cases_after)
    return [
        *change_lines(before, after),
        *unfinished_lines("before", cases_before),
        *unfinished_lines("after", cases_after),
        *unmatched_lines("before", before.keys() - after.keys()),
        *unmatched_lines("after", after.keys() - before.keys()),
    ]


def main(arguments):
    if len(arguments) != 2:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        lines = report(*map(read_cases, arguments))
    except ResultsError as error:
        print(f"compare-evals: {error}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
