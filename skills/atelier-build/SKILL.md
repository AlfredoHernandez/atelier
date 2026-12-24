---
name: atelier-build
description: Builds an Atelier project with the command in its AGENTS.md and fixes compile errors. Use it when the user asks to build a project or to fix a failing build.
---

# Build

Build the project and fix errors until it builds.

## 1. Prepare

Follow "Working on a project" in Atelier's `AGENTS.md`. Use the `Build` command in `## Project commands`.

If it is missing or `none`, ask. Do not invent a command.

## 2. Build

Run the command from the project root. Save the output to a log in the temporary folder, outside Atelier, for example `${TMPDIR:-/tmp}/atelier-<project>-build.log`:

```bash
(cd <path> && set -o pipefail && <command>) > <log> 2>&1; echo "exit $?"
```

The parentheses leave your terminal in the folder it was in. `pipefail` keeps the failure when the command has a pipe (`|`). Do not add pipes after it: the exit code must be the command's.

The exit code decides whether it built. `Build` may not compile the tests: if the error is in a test file, check it with the test command.

If it fails, look for the errors in the log. Start with the first one: the others may be its consequence.

If a simulator or emulator is missing, get another one with the `atelier-device` skill. A build that only compiles does not use the simulator in its `-destination`, so it needs no reservation. If the failure has another cause outside the code (SDK, tool or signing), explain it and ask.

## 3. Fix

- Fix the cause with the smallest change.
- Do not hide the error: do not delete code or tests, do not turn off warnings or checks, and do not force types just to make it build.
- Ask before changing dependencies, signing, project settings, minimum versions or platforms.
- Build again after each fix.

If the same error remains after 3 attempts, stop and explain what you tried.

## 4. Report

Say which command you used, whether it built, what you fixed and what is still pending. Mention new warnings that come from your changes.
