# 0008. Change Atelier from its clone

Date: 2026-12-09. Status: accepted.

## Context

Atelier was changed in its own root, the same checkout that runs the tools. A skill changed on a task branch was already the one the session used, half done. The root also had to leave `main` for each change, so it was not the stable version.

## Decision

Atelier can be a project in its own registry: `./scripts/add-project.sh` with Atelier's remote clones it in `repositories/atelier`.

- When the registry has a project whose remote is Atelier's own, Atelier is changed there, with the same flow as any project: `atelier-start-task`, tests first, `atelier-commit` and `atelier-finish-feature`.
- The root stays on its default branch and runs the tools. A merged change reaches it with `./scripts/update.sh`, after a release, or `--main` to follow `main`.
- `AGENTS.md` has a `## Project commands` section, as every project does. A test checks that its `Fast tests` command is the one that CI runs.
- `./scripts/doctor.sh` runs only in the root: a clone has no registry or local configuration.
- With no clone, Atelier is still changed in the root, as before.

The budget of `AGENTS.md` went from 12288 to 12800 bytes and from 100 to 120 lines, to make room for the section. The fast tests now check the line limit too, with the same value as `./scripts/doctor.sh`: the doctor does not run in the clone, so before this only CI found a file with too many lines.

## Discarded

- A git worktree of the root: the user's rules ask for no worktrees unless they ask.
- Commands only in the skills that handle Atelier: every skill that reads `## Project commands` would need its own case for Atelier.

## Limits

- The clone's own skills, hooks and settings do not load in a session opened at the root. The root's versions run, which is the point.
- `config/repositories.local.json` is local, so each machine adds the clone itself.
