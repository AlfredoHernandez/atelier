# Working on Atelier

## Status

Phase 4 done. It has rules, scripts, hooks and the skills of version 1. A plain request for a code change, with no skill names, ran the flow up to the question about the PR in the Claude Code CLI and in the Cursor CLI, with some gaps and not with every model: see "Phases" in [the plan](plan.md). Phase 4 added Android support. Phase 5 started with `atelier-verify-feature`, which ran on one real task in Claude Code on iOS.

## Checking

```bash
./scripts/doctor.sh
```

```bash
python3 -m unittest discover -s tests
```

```bash
python3 scripts/check-markdown-links.py .
```

The last one lists the relative links and images in Markdown files that point to a missing file or heading. It reads only links written as `[text](path)`, not `[text][name]` or HTML, and only headings that start with `#`. Put sample links in a fenced code block: it reads an indented one as text. GitHub runs the three on Ubuntu for each pull request and each push to `main`. `doctor.sh` runs after a clean `./setup.sh`.

To see the risky changes to the tests of a project's branch, such as real sleeps, skipped tests or fewer assertions, and the debug prints and logs that it adds outside tests:

```bash
python3 scripts/check-test-changes.py repositories/<name> origin/main
python3 scripts/check-debug-leftovers.py repositories/<name> origin/main
```

`atelier-finish-feature` runs both before the review.

## Improving Atelier

To change Atelier itself, add it as one of your projects:

```bash
./scripts/add-project.sh <Atelier's remote>
```

It clones Atelier in `repositories/<name>`, named after the remote, such as `repositories/atelier`. The agent then changes Atelier there, with the same flow as any project, and the root stays on `main` and runs the tools. A merged change reaches the root with `./update.sh` after a release, or with `./update.sh --main` before one. See [ADR 0008](adr/0008-change-atelier-from-its-clone.md).
