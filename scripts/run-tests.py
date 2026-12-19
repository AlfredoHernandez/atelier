#!/usr/bin/env python3
"""Runs the unit tests in parallel: each job is a Python process with its share of the tests.
Exit 0: every test passed. Exit 1: a test failed, a file could not be imported, or no test ran."""
import argparse
import os
import re
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

FAILED_IMPORT = "unittest.loader._FailedTest."
RAN = re.compile(r"^Ran (\d+) tests? in", re.MULTILINE)
# The folder goes in `sys.path` and not in PYTHONPATH, which the scripts that the tests start would inherit.
RUN_SHARE = "import sys, unittest; sys.path.insert(0, sys.argv[1]); unittest.main(module=None, argv=sys.argv[1:])"


def positive(text):
    number = int(text)
    if number < 1:
        raise argparse.ArgumentTypeError("it must be 1 or more")
    return number


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("names", nargs="*", help="tests to run, such as test_update or test_update.Class.test_name")
    parser.add_argument("-s", "--start", default="tests", help="folder with the tests (default: tests)")
    parser.add_argument("-p", "--pattern", default="test*.py", help="test files to run (default: test*.py)")
    parser.add_argument("--jobs", type=positive, default=os.cpu_count() or 1, help="processes (default: one per core)")
    return parser.parse_args()


def flatten(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from flatten(item)
        else:
            yield item.id()


def runnable_name(test_id):
    """A file that cannot be imported is run by its module name, so that its job shows the import error."""
    return test_id[len(FAILED_IMPORT) :] if test_id.startswith(FAILED_IMPORT) else test_id


def load(arguments):
    loader = unittest.defaultTestLoader
    if not arguments.names:
        return loader.discover(arguments.start, arguments.pattern)
    sys.path.insert(0, arguments.start)
    return loader.loadTestsFromNames(arguments.names)


def shares(names, jobs):
    """Neighbors go to different jobs: the slow tests of one file spread over all of them."""
    return [share for share in (names[index::jobs] for index in range(jobs)) if share]


def run_share(names, start):
    return subprocess.run(
        [sys.executable, "-c", RUN_SHARE, start, *names],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )


def tests_ran(result):
    return sum(int(count) for count in RAN.findall(result.stderr))


def report_lost_tests(share, result):
    lost = len(share) - tests_ran(result)
    if result.returncode == 0 and lost:
        print(f"error: a job ended without running {lost} of its tests: {' '.join(share)}", file=sys.stderr)
    return lost


def main():
    arguments = parse_arguments()
    arguments.start = os.path.abspath(arguments.start)
    started = time.monotonic()
    names = [runnable_name(test_id) for test_id in flatten(load(arguments))]
    jobs = shares(names, arguments.jobs)
    with ThreadPoolExecutor(max_workers=len(jobs) or 1) as pool:
        results = list(pool.map(lambda share: run_share(share, arguments.start), jobs))

    for result in results:
        if result.returncode != 0:
            sys.stderr.write(result.stdout + result.stderr)
    lost = sum(report_lost_tests(share, result) for share, result in zip(jobs, results))
    ran = len(names) - lost
    passed = ran > 0 and not lost and all(result.returncode == 0 for result in results)

    elapsed = time.monotonic() - started
    print(f"Ran {ran} test{'' if ran == 1 else 's'} in {elapsed:.1f}s with {len(jobs)} job{'' if len(jobs) == 1 else 's'}")
    print("OK" if passed else "FAILED")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
