# 0007. A script that updates Atelier

Date: 2026-12-04. Status: accepted.

## Context

To get a new version, a user had to fetch, pick a tag, move `main` and run `./setup.sh` again by hand. Without that last step, a new rule has no links and the tools do not load it.

## Decision

`scripts/update.sh` updates the Atelier checkout.

- It follows releases: the newest `v*` tag, in version order. `--main` follows `origin/main` instead.
- It first shows what is new: the added lines of `CHANGELOG.md` or, with none, the commits, and the top folders that changed.
- `--check` changes nothing. `--yes` applies without asking. Without either, it asks only in a terminal. Anywhere else it says to run it with `--yes`, because reading could wait forever.
- It only fast-forwards `main`. It never merges, stashes, resets or creates commits. It stops and changes nothing on another branch, with uncommitted changes in tracked files, or when `main` has commits that the target does not have.
- After the update it runs `./setup.sh` with no terminal, so it adds new links and hooks and asks nothing.
- The whole script is in one function that runs at the end. Bash reads a function before it runs it, so the update can rewrite the file that is running.

## Discarded

- A merge: it creates merge commits on the user's `main`. A user's own changes go in files that git ignores, so `main` should not have commits of its own.
- Stashing uncommitted changes: a failed `stash pop` can leave conflicts in Atelier's files.
- A channel for each remote branch, such as `nightly`: there is none yet.
- An `atelier-update` skill: Atelier adds a skill only after the task was done by hand 2 or 3 times. An agent can run the script with `--check` and then `--yes`.

## Limits

- It does not run `./scripts/doctor.sh`. `setup.sh` says to run it.
- It does not update the projects in `repositories/`. `atelier-start-task` updates a project's default branch.
- A hook config that already exists is not rewritten. If the template changed, `setup.sh` warns.
