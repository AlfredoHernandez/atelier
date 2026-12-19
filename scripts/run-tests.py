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


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-s", "--start", default="tests", help="folder with the tests (default: tests)")
    parser.add_argument("-p", "--pattern", default="test*.py", help="test files to run (default: test*.py)")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="processes (default: one per core)")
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


def discover(start, pattern):
    return [runnable_name(test_id) for test_id in flatten(unittest.defaultTestLoader.discover(start, pattern))]


def shares(names, jobs):
    """Neighbors go to different jobs: the slow tests of one file spread over all of them."""
    return [share for share in (names[index::jobs] for index in range(max(jobs, 1))) if share]


def run_share(names, start):
    path = os.pathsep.join(filter(None, [os.path.abspath(start), os.environ.get("PYTHONPATH")]))
    return subprocess.run(
        [sys.executable, "-m", "unittest", *names],
        env=dict(os.environ, PYTHONPATH=path),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )


def tests_ran(result):
    return sum(int(count) for count in RAN.findall(result.stderr))


def main():
    arguments = parse_arguments()
    started = time.monotonic()
    names = discover(arguments.start, arguments.pattern)
    jobs = shares(names, arguments.jobs)
    with ThreadPoolExecutor(max_workers=len(jobs) or 1) as pool:
        results = list(pool.map(lambda share: run_share(share, arguments.start), jobs))

    failed = [result for result in results if result.returncode != 0]
    for result in failed:
        sys.stderr.write(result.stdout + result.stderr)
    ran = sum(tests_ran(result) for result in results)
    if ran != len(names):
        print(f"error: {len(names)} tests were found", file=sys.stderr)
    passed = not failed and ran == len(names) and ran > 0

    elapsed = time.monotonic() - started
    print(f"Ran {ran} test{'' if ran == 1 else 's'} in {elapsed:.1f}s with {len(jobs)} job{'' if len(jobs) == 1 else 's'}")
    print("OK" if passed else "FAILED")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
