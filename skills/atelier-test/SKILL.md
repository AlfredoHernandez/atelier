---
name: atelier-test
description: Runs the tests of an Atelier project with the commands in its AGENTS.md. Fast ones first; slow ones only before the PR. Use it when the user asks to run tests or to check that something still works.
---

# Test

Run the tests and say exactly what happened.

## 1. Prepare

Follow "Working on a project" in Atelier's `AGENTS.md`. Use `Fast tests` and `Slow tests` in `## Project commands`.

If the command you need is missing, or `Fast tests` is `none`, ask. Do not invent a command.

To write or change tests, follow the platform rule. While you work on a task, keep a list of each test that you add or change, with whether it failed before the code was written, and on what. Write it down when you run the test, in a file in the temporary folder, outside Atelier, such as `${TMPDIR:-/tmp}/atelier-<project>-<branch>-tests.md`, with `-` for each `/` of the branch, not from memory at the end. If the file is lost, say in the PR that nobody knows which tests failed first. `atelier-finish-feature` puts the list in the PR, and a test that passed the first time is a gap to name there.

## 2. Choose what to run

Run only the tests that the change can affect. List the changed files with `git -C <path> status --short --no-renames --untracked-files=all` and `git -C <path> diff --name-only --no-renames <base>...HEAD`. `--no-renames` also lists the old path of a moved file. `<base>` is `origin/<default_branch>` before the PR. While you work, it is the commit of the last full run; if there is none, or you do not know it, use `origin/<default_branch>`.

1. If every changed file matches a pattern in `Skip tests for`, run no tests. That field is in `## Project commands`. Its patterns are git glob pathspecs from the project root, such as `README.md` (only the root file) or `docs/**` (`docs/*` leaves out subfolders). To check, add `-- . ':(exclude,glob)<pattern>'` for each pattern to both commands above. All the files match only when both commands exit with 0, neither prints a file, and without the patterns they print at least one. If a command fails, run the tests. Say which files changed. Without the field, or with `none`, this step never applies. Never guess that a file is safe to skip: a test or the build may read it, such as a text file that a test checks.
2. If there are new or changed tests, run only those first. Start from the `Fast tests` command and limit which tests it runs.
3. If `## Project commands` has `Module tests` that is not `none`, and every changed file is inside a module, run that command while you work for the changed modules and for every module that uses them, directly or through another one. Put the module's path where the command has `<module>`, such as `core:network` in Gradle. To find who uses a module, search every build file for it: in Gradle, each `*.gradle` and `*.gradle.kts`, also in `build-logic/`, for the path `:core:network` in single or double quotes, and for its accessor, where hyphens become camelCase (`:core:network-api` is `projects.core.networkApi`); in Swift, each `Package.swift` and the app's `project.pbxproj`, for the package's product names as its `Package.swift` lists them (`productName = <Product>`). A change in `build-logic/` runs all the fast tests. If the app uses one of them and `Module tests` cannot run the app's tests, such as an Xcode app target, or you are not sure, run all the fast tests.
4. Otherwise, run all the fast tests.
5. Run `Slow tests` only before the PR, when the feature is ready, or if the user asks.

If `Slow tests` is `none`, say so when it would be time to run them.

### Ask before a run that removes the app

Gradle's connected tests, such as `connectedDebugAndroidTest`, can uninstall the app when they finish, and its data is lost. An emulator keeps that data when it is off, so this also applies to one that you booted. Without `ANDROID_SERIAL`, these tests run on every connected device, also on those of other sessions: always set it.

Reserve the emulator first, with `--new` in step 4 of the `atelier-device` skill. When the script prints `"created": true`, the emulator has no data of the user: run the tests there with no question, in every session mode, and skip the rest of this section.

Use another emulator only if the user wants the tests on their own one, or if the script cannot create one. The checks below are then on the serial of that reserved emulator, never on one that was already running, unless the user told you to use that one. Before every such run:

1. Check whether the app is installed on the device. Run this as a command on its own, and read its result before you run anything else:

   ```bash
   adb -s <serial> shell pm list packages <base-id>
   ```

   `<base-id>` is an `applicationId` without suffixes. Run the check for the one of each application module and flavor that the command tests. The app is installed if a line starts with `package:<base-id>`: this also finds IDs with a suffix, such as `.debug`.
2. If it is installed, or the check fails, ask the user and wait. Ask even if you installed the app: the user may have used it since. A yes covers one run, unless the user says that it covers more.

In unattended mode, on an emulator that the script did not create, the main agent does not ask when step 2 would: the user's yes to the request already covers these runs, but only on the emulator that the hook's line names after "Slow tests may uninstall the app and its data on". Before each such run, the first line of `adb -s <serial> emu avd name` must be exactly that name; a physical device cannot print one. Otherwise, or when the line names no device, the feature is blocked.

In an automatic session that is not in unattended mode, do not run them when step 2 would ask: the app's data is not yours to lose. List the run as not done in the report.

An agent that cannot ask the user does not run those tests when step 2 says to ask. It tells its caller. The caller asks the user, or in unattended mode follows the paragraph above, and runs them itself, after its own check. A caller that cannot ask either tells its own caller.

When you ask an agent to write or run tests, pass it this section. If it writes tests, ask it to return this list for its tests, the one of step 1, and add it to your file. If the tests use a simulator or emulator, also reserve and boot the device for it, and give it what step 4 of `atelier-device` says and the first paragraph of step 3 below. An agent that got no device does not run those tests: it tells its caller.

## 3. Run

If the command runs on a simulator or emulator, reserve one with the `atelier-device` skill, also when the device in the command is installed: another session may be using it. Boot it with the script. In the command you run, put the reserved one: `id=<udid>` in place of `name=` and `OS=` in `-destination`, or `ANDROID_SERIAL=<serial>` before Gradle. Unit tests that run on the computer, such as `testDebugUnitTest`, need no device.

Keep the device while the task still needs it, such as for the next run. Then release it, as step 7 of `atelier-device` says. During a feature, `atelier-finish-feature` does it at the end.

From the project root, with the output in a log in the temporary folder, outside Atelier, for example `${TMPDIR:-/tmp}/atelier-<project>-test.log`:

```bash
(cd <path> && set -o pipefail && <command>) > <log> 2>&1; echo "exit $?"
```

The parentheses leave your terminal in the folder it was in. `pipefail` keeps the failure when the command has a pipe (`|`). Do not add pipes after it: the exit code must be the command's.

Exit code 0 is not enough. Find how many tests ran: a command can succeed without running any, for example with a wrong filter. If none ran, do not accept it.

### Xcode

The log says how many tests ran. There may be one summary per test framework. Check them all: "Executed 0 tests" is the XCTest one and does not count Swift Testing tests, which appear in "Test run with N tests".

### Gradle

- When nothing changed since its last run, Gradle skips a test task and the build still succeeds. The log marks the task `UP-TO-DATE`. Put `--rerun` after each task that runs tests. It applies only to the task right before it. If the project's command lacks it, add it to the command you run.
- In an Android module, `test` and `check` only group other tasks: with `--rerun` after them, the tests can still be skipped. To find the test tasks they run, add `--dry-run`, which lists the tasks without running them. Then run those test tasks instead, each followed by `--rerun`. If the command also did other work, such as the checks of `check`, run it too.
- To limit which unit tests run, put `--tests '<package>.<Class>'` after the task that runs them, such as `testDebugUnitTest`. In an Android module, `test` rejects this option, and so does `connectedDebugAndroidTest`.
- A successful log does not say how many tests ran. Read the XML results:
  - Unit tests: `<module>/build/test-results/<task>/`
  - Instrumented tests: `<module>/build/outputs/androidTest-results/connected/`, in a folder for each variant
- XML files from an earlier run can stay, for example when a compile error stops the build before the tests. Before you run, `touch <marker>`, a file in the temporary folder. After the run, this lists the files written since then:

  ```bash
  find <results folder> -name '*.xml' -newer <marker>
  ```

  Count only those, and none from a task that the log marks `UP-TO-DATE` or `FROM-CACHE`: with the build cache, Gradle can restore old results as new files.
- In each `<testsuite>` of those files, the tests that ran are `tests` minus `skipped`, and the ones that failed are `failures` plus `errors`. Instrumented files wrap them in a `<testsuites>` element with the same totals: do not count it too. Add them up for every module and test task in the command. With no such file or a total of 0, no tests ran, even if the build succeeded.

## 4. If something fails

- Tell a compile error apart from a failing test. For the first, fix it as step 3 of the `atelier-build` skill says, but check it with the same test command: `Build` may not compile the tests.
- Read the message and the test before changing code.
- Do not change, disable or delete a test just to make it pass. If you think the test is wrong, explain why and ask. In unattended mode, ADR 0011 says when a test may change after a merge of the default branch; otherwise the feature is blocked.
- If a test sometimes passes and sometimes fails, say so. Do not keep rerunning it until it passes. If the rule below lets you fix it, follow "Flaky tests".

Fix the code only if the user asked for the tests to pass or if the failure comes from your change. Otherwise, report it.

### Flaky tests

A flaky test passes and fails with the same code. Something it depends on is not under its control: work that it does not wait for, state that another test left, the order of the tests, or a real clock, network or device. To fix one:

1. Read the failure. If the machine failed and not the test, such as a simulator that did not boot or a lost network, say so and leave the test alone.
2. Make it fail again before you change anything: run only that test many times, such as 50, and then its whole class. A test that fails only with the others points to shared state. With Xcode, use `-test-iterations 50 -run-tests-until-failure`. With Gradle, put `--rerun` after the test task and repeat the command. For a run that can remove the app, follow "Ask before a run that removes the app" first, and ask once for the whole series, with its number of runs. If the test never fails, say so and stop: a fix would be a guess.
3. Say the cause in one sentence, with the line that does not wait or that shares state. Put it in the commit message.
4. Remove the cause: wait for the event itself, inject the clock or the dispatcher, or give each test its own state. The cause may be in the app's code: then it is a bug, with its own failing test.
5. Run it again as many times as in step 2. It must pass every time.

A sleep, a longer timeout, a retry, a weaker assertion or a skipped test is not a fix. After three attempts that still fail, stop and report the cause that you suspect and what you saw.

## 5. Report

Say which commands you ran, how many tests ran, how many failed or were skipped and why, and what you did not run.
