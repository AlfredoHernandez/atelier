# 0007. A script that updates Atelier

Date: 2026-12-04. Status: accepted.

## Context

To get a new version, a user had to fetch, pick a tag, move `main` and run `./setup.sh` again by hand. Without that last step, a new rule has no links and the tools do not load it.

## Decision

`./update.sh`, in the root next to `./setup.sh`, updates the Atelier checkout. It only runs `scripts/update.sh`, which has the logic, so the old command keeps working. `--help` lists the options.

- On `main`, it follows releases: the newest `v*` tag that `origin/main` contains, in version order, with `v0.2.0` after `v0.2.0-rc1`. `--main` follows `origin/main` instead.
- On another branch that exists on `origin` and has no `/` in its name, such as `nightly`, it follows `origin/<branch>`. This lets a user test a channel that is not released yet. Task and release branches, such as `feature/x` or `release/1.0.0`, all have a `/`: the root can be on one when Atelier has no clone (ADR 0008), and new commits on a PR branch are not a version. `--main` there is an error, because it would move that branch to `main`.
- `--no-fetch` uses the refs that git already has, with no network.
- A release tag goes on a commit of `main`. PRs are squash-merged, so the head of a release branch never joins `main`: tag the squash commit after the release PR is merged.
- It first shows what is new: the added lines of `CHANGELOG.md` or, with none, the commits, and the top folders that changed.
- `--check` changes nothing. `--yes` applies without asking. Without either, it asks only in a terminal. Anywhere else it fails and says to run it with `--yes`, because reading could wait forever.
- It only fast-forwards the current branch. It never merges, stashes, resets or creates commits. It stops and changes nothing on a detached HEAD or a branch that it does not follow, with uncommitted changes in tracked files, or when the branch has commits that the target does not have. `--check` stops in the same cases, so it does not promise an update that `--yes` cannot apply.
- When git fails, its own message is shown, such as a local tag that a fetched tag would clobber.
- `--status` tells the user about a new release. `AGENTS.md` asks only the main agent to run it, once per session, and to show its line once: subagents would fetch again and repeat the line. It prints one line only when the branch can fast-forward to the target, and is quiet with exit 0 in every other case, also on a branch that it does not follow or after an error.
- `--status` fetches only when `FETCH_HEAD` is older than 6 hours, and never with `--no-fetch`. A failed fetch also writes `FETCH_HEAD`, so an offline machine does not wait at each session. The fetch turns off git's password prompts: `GIT_TERMINAL_PROMPT=0`, an empty `GIT_ASKPASS`, `SSH_ASKPASS_REQUIRE=never` and `GCM_INTERACTIVE=never`. Credential helpers still run, so a keychain keeps working. Unless the user set `GIT_SSH_COMMAND`, `GIT_SSH` or `core.sshCommand`, SSH runs in batch mode with a 5-second connect timeout and a keep-alive check. Over https, a transfer slower than 1 KB/s for 5 seconds stops. If the fetch fails, it uses the refs that git already has.
- After the update it runs `./setup.sh` with no terminal, so it adds new links and hooks and asks nothing.
- The whole script is in one function that runs at the end. Bash reads a function before it runs it, so the update can rewrite the file that is running.

## Discarded

- A merge: it creates merge commits on the user's `main`. A user's own changes go in files that git ignores, so `main` should not have commits of its own.
- Stashing uncommitted changes: a failed `stash pop` can leave conflicts in Atelier's files.
- Moving the logic to the root: every other script is in `scripts/` and shares `scripts/lib.sh`, and old instructions name `./scripts/update.sh`.
- A `SessionStart` hook for `--status`: `setup.sh` does not rewrite a hook config that exists, so current installs would never get it.
- `--status` with no fetch at all: nothing else fetches Atelier, so its refs would stay old and it would almost never report.
- An `atelier-update` skill: Atelier adds a skill only after the task was done by hand 2 or 3 times. An agent can run the script with `--check` and then `--yes`.

## Limits

- It does not run `./scripts/doctor.sh`. `setup.sh` says to run it.
- It does not update the projects in `repositories/`. `atelier-start-task` updates a project's default branch.
- A hook config that already exists is not rewritten. If the template changed, `setup.sh` warns.
- A tag made only in the user's clone, on a commit of `main`, can still be picked. It cannot be newer than `main`, so the script only says that Atelier is up to date.
