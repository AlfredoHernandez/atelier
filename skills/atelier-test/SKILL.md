---
name: atelier-test
description: Runs the tests of a project in the Atelier registry with the commands in its AGENTS.md. Fast ones first; slow ones only before the PR. Use it when the user asks to run tests or to check that something still works.
---

# Test

Run the tests and say exactly what happened.

## 1. Prepare

Follow "Working on a project" in Atelier's `AGENTS.md`. Use `Fast tests` and `Slow tests` in `## Project commands`.

If the command you need is missing, or `Fast tests` is `none`, ask. Do not invent a command.

To write or change tests, follow the platform rule.

## 2. Choose what to run

1. If there are new or changed tests, run only those first. Start from the `Fast tests` command and limit which tests it runs.
2. Then run all the fast tests.
3. Run `Slow tests` only before the PR, when the feature is ready, or if the user asks.

If `Slow tests` is `none`, say so when it would be time to run them.

## 3. Run

If the device in the command is not installed, pick another one with the `atelier-device` skill and say so.

From the project root, with the output in a log in the temporary folder, outside Atelier, for example `${TMPDIR:-/tmp}/atelier-<project>-test.log`:

```bash
(cd <path> && set -o pipefail && <command>) > <log> 2>&1; echo "exit $?"
```

The parentheses leave your terminal in the folder it was in. `pipefail` keeps the failure when the command has a pipe (`|`). Do not add pipes after it: the exit code must be the command's.

Exit code 0 is not enough. Look in the log for how many tests ran: with a wrong filter, a command can succeed without running any. If none ran, do not accept it.

There may be one summary per test framework. Check them all: in `xcodebuild`, "Executed 0 tests" is the XCTest one and does not count Swift Testing tests, which appear in "Test run with N tests".

## 4. If something fails

- Tell a compile error apart from a failing test. For the first, fix it as step 3 of the `atelier-build` skill says, but check it with the same test command: `Build` may not compile the tests.
- Read the message and the test before changing code.
- Do not change, disable or delete a test just to make it pass. If you think the test is wrong, explain why and ask.
- If a test sometimes passes and sometimes fails, say so. Do not keep rerunning it until it passes.

Fix the code only if the user asked for the tests to pass or if the failure comes from your change. Otherwise, report it.

## 5. Report

Say which commands you ran, how many tests ran, how many failed and why, and what you did not run.
