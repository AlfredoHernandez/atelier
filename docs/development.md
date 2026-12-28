# Working on Atelier

## Status

Phase 5 in progress. Phases 0 to 4 are done: rules, scripts, hooks, the skills of version 1, and Android support. A plain request for a code change, with no skill names, ran the flow up to the question about the PR in the Claude Code CLI and in the Cursor CLI, with some gaps and not with every model. Phase 5 added these skills: `atelier-verify-feature`, `atelier-release`, `atelier-record-demo`, `atelier-ci-check`, `atelier-remove-dead-code`, `atelier-compare-platforms`, `atelier-handoff` and `atelier-memory`. See "Phases" in [the plan](plan.md#12-phases), and [Trials](trials.md) for what ran on real tasks and what was not tried.

## Checking

```bash
./scripts/doctor.sh
```

```bash
python3 scripts/run-tests.py
```

It runs the tests in parallel, one process per core. To run only some, name them, such as `test_update` or `test_update.UpdateApplyTests`, or give a file pattern with `-p 'test_hook_*.py'`. `--jobs 1` runs them one after another.

It does not run a file that skips itself when it loads (`unittest.SkipTest`), nor tests that a `load_tests` function builds: it reports them as failed.

```bash
python3 scripts/check-markdown-links.py .
```

The last one lists the relative links and images in Markdown files that point to a missing file or heading. It reads only links written as `[text](path)`, not `[text][name]` or HTML, and only headings that start with `#`. Put sample links in a fenced code block: it reads an indented one as text. GitHub runs the three on Ubuntu for each pull request and each push to `main`. `doctor.sh` runs after a clean `./setup.sh`. Nothing runs on macOS there, so run them on a Mac before the PR: its bash 3.2 and BSD tools differ. In CI, ShellCheck also reads the shell scripts:

```bash
shellcheck -x setup.sh update.sh scripts/*.sh scripts/checks/*.sh
```

To see the risky changes to the tests of a project's branch, such as real sleeps, skipped tests, tests that expect to fail, fewer assertions or a test file moved to where it does not run, and the debug prints and logs that it adds outside tests:

```bash
python3 scripts/check-test-changes.py repositories/<name> origin/main
python3 scripts/check-debug-leftovers.py repositories/<name> origin/main
```

`atelier-finish-feature` runs both before the review.

To see how strict the review of a project's branch will be, and which files and lines of its `AGENTS.md` decide it:

```bash
python3 scripts/review-level.py repositories/<name> origin/main
```

It fails when it cannot read a review line of `## Project commands`: a name that is not written exactly, the same line twice, patterns with no commas between them, a pattern with `{`, or a list under the line. A branch cannot lower the level of a file: the script also reads the `AGENTS.md` of the base and uses the higher of the two.

## The website

The website is in `site/`: plain HTML, CSS and JavaScript, with no framework and nothing to install. `scripts/build-site.py` copies it to a folder and writes the changelog page from `CHANGELOG.md`, so never copy changelog text into `site/` by hand. To see it on your computer:

```bash
python3 scripts/build-site.py _site
python3 -m http.server --directory _site --bind 127.0.0.1 8000
```

Then open `http://127.0.0.1:8000`. Git ignores `_site/`. In a page, the script replaces `<!-- atelier:changelog -->` with the versions, `<!-- atelier:versions -->` with a link to each one, and `<!-- atelier:version -->` with the latest version. The `Pages` workflow builds and publishes the site on each push to `main` that changes it. CI builds it for each pull request, but does not publish it. No test checks how the pages look: after a change to `site/`, open both pages in a narrow and a wide window, in light and dark mode.

## Finding what stops the agent

```bash
atelier friction                     # all the logs
atelier friction --since 2030-01-10  # from that day, in UTC
```

It reads the logs that Claude Code keeps of the sessions opened at the Atelier root, with their subagents. It shows the questions from hooks and from the agent, with how long they waited, and what the hooks rejected, what Claude Code blocked, such as in auto mode, and what you rejected. Hook questions and rejections are grouped by reason, the rest by tool. A hook question that you rejected counts only as a question. It changes nothing and does not print the commands, nor the reasons of hooks that are not Atelier's. Without the `atelier` command, run `./scripts/friction-report.py` in the root. To read the logs of another folder, give its path.

A wait ends when the command ends, so it includes the time that the command took. It also counts the time that you were away. The report does not see:

- Questions that the agent writes at the end of a message.
- Permission questions from Claude Code itself that you accepted.
- Sessions in Cursor, or opened inside a project's folder.
- Logs that Claude Code already deleted.

The format of the logs is internal to Claude Code and can change. The report skips what it does not understand, so if it suddenly finds nothing, check the format first.

## Improving Atelier

To change Atelier itself, add it as one of your projects:

```bash
./scripts/add-project.sh <Atelier's remote>
```

It clones Atelier in `repositories/<name>`, named after the remote, such as `repositories/atelier`. The agent then changes Atelier there, with the same flow as any project, and the root stays on `main` and runs the tools. A merged change reaches the root with `./update.sh` after a release, or with `./update.sh --main` before one. See [ADR 0008](adr/0008-change-atelier-from-its-clone.md).

## Rules for a change

The agent reads these before it changes Atelier. "Changing Atelier" in [AGENTS.md](../AGENTS.md) has the others.

- Write everything in English: docs, code, comments, commit and PR messages, and what scripts print.
- A new skill is added only after the task was done by hand 2 or 3 times.
- Write skills and rules from scratch. Install third-party ones from their original source, after checking the license.
- Workspace check: `./scripts/doctor.sh`, in the root.
