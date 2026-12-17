# Atelier

Personal workspace for building iOS and Android apps with AI agents: Claude Code and Cursor.

Status: phase 4 done. It has rules, scripts, hooks and the skills of version 1. A plain request for a code change, with no skill names, ran the flow up to the question about the PR in the Claude Code CLI and in the Cursor CLI, with some gaps and not with every model: see "Phases" in `docs/plan.md`. Phase 4 added Android support. Phase 5 started with `atelier-verify-feature`, which ran on one real task in Claude Code on iOS.

## Skills

- `atelier-start-task`: picks a project from the registry, reads its `AGENTS.md`, updates the default branch and creates the task branch.
- `atelier-commit`: saves the work as atomic commits, with messages from the `git-commit-messages` role.
- `atelier-build`: builds a project and fixes compile errors.
- `atelier-test`: runs the fast tests first. The slow ones, only before the PR.
- `atelier-format`: formats only the changed files.
- `atelier-finish-feature`: formats, tests and reviews, then pushes the task branch and opens the PR. It never merges it itself: in an automatic session, `babysit` merges it once it is ready.
- `atelier-device`: picks a simulator or emulator that is already installed. It asks before it creates one.
- `atelier-verify-feature`: walks through a feature on a simulator or emulator and writes a pass or fail report with screenshots. It changes no code.
- `atelier-compare-platforms`: compares one feature in the iOS and Android apps of one product, row by row: screens, texts and translations, states, rules, data, flags, analytics and accessibility. It lists each difference with the file and line in each app. It changes no code.
- `atelier-ci-check`: finds why a CI run failed, in GitHub Actions or Xcode Cloud, and proposes a fix. It changes no code and asks before it reruns a workflow. For a failing GitHub Actions check on an open PR, it suggests `babysit`.
- `atelier-remove-dead-code`: removes code that nothing uses, during a feature or when you ask. It adds tests for the behavior that stays first, then removes one piece at a time, with a build, the fast tests and a commit after each one. It asks before it removes code that the change did not touch.
- `atelier-record-demo`: records screenshots, a video or a GIF of the app on a simulator or emulator, to add to a PR. You drag the files into the PR: it never uploads them.
- `atelier-release`: makes the `release/X.Y.Z` branch with the changelog and the version, and opens its PR with your permission. Once the store publishes the version, or once its CI passes for a project with no store such as Atelier, it tags the release and creates its GitHub release. It never merges the release PR on its own.

The `atelier-` prefix keeps a personal skill with a common name, such as `build`, from hiding Atelier's one.

Each project's commands come from its `AGENTS.md`.

## How a code change works

Ask for a change in a project in your own words, without naming skills. `AGENTS.md` asks the agent to create the branch, write the tests first, commit each change, and format, test and review. Asking for a change also asks for its commits. Then it pushes the task branch and opens the PR. The PR text ends with the version of Atelier that made it, taken from Atelier's git tags, such as `v0.1.0`, or `v0.1.0-3-gabc1234` for 3 commits after that tag. These are instructions: the agent may not follow all of them. Only the [hooks](#hooks) are checked by a program.

At the start of each session, the agent asks whether it is automatic or supervised, and works as supervised until you answer. Supervised asks as described here. Automatic works alone on its task branch and PR: it also amends or reorders its commits that were not pushed yet, updates the PR text and, once the PR's checks finish, starts `babysit` on it without asking, up to three runs. `babysit` merges the PR when its checks pass and no review asks for changes. Neither mode force pushes, merges anything else without your request, installs software without asking or changes what the hooks do. When a hook asks, the action waits; if nobody answers, it does not run and the report lists it. See [ADR 0010](docs/adr/0010-session-mode.md).

## Getting started

You need `git`, `jq` and `python3`.

Atelier's agents are in `agents/`, so Claude Code and Cursor offer them in a session opened in Atelier. To use them in your other projects too, see [Agents in your other projects](#agents-in-your-other-projects).

```bash
./setup.sh
```

```bash
./scripts/add-project.sh <remote> [--name <name>]
```

The project is cloned into `repositories/`. Anything not committed and pushed does not reach the clone. Files ignored by git do not either.

## Updating Atelier

```bash
./update.sh [--check | --yes | --status] [--main] [--no-fetch]
```

It fetches from `origin` and shows what the latest release (the newest `v*` tag on `main`) brings: the new lines of `CHANGELOG.md`, or the commits, and the changed folders. It asks before it applies them. Then it moves `main` forward to that release and runs `./setup.sh`, which adds the links of new rules. `./update.sh --help` lists the options. The old command, `./scripts/update.sh`, still works.

- `--check` only shows what is new. `--yes` applies it without asking, for agents and other places with no terminal. Without a terminal and without `--yes`, it fails and changes nothing.
- `--main` follows the tip of `origin/main` instead of the latest release.
- `--no-fetch` does not fetch from `origin`. It uses what git already has, so it works with no network.
- On another branch that exists on `origin` and has no `/` in its name, such as `nightly`, it follows that branch instead: it moves your branch forward to `origin/<branch>`. Task and release branches, such as `feature/x` or `release/1.0.0`, are not followed. `--main` works only on `main`.
- `--status` prints one line only when your branch can move forward to a newer version, and never fails. `AGENTS.md` asks the agent to run it once per session and tell you. It fetches at most once every 6 hours, with no password prompts from git. Over SSH it gives up after a few seconds; over https it stops when the transfer stalls. If you set your own SSH command, it uses it as it is, so ssh may still ask. Then it uses what git already has. With `--no-fetch`, it never fetches. It is quiet on a branch that it does not follow.
- It only moves your branch forward. It stops and changes nothing when you are on a branch that it does not follow, when tracked files have uncommitted changes, or when your branch has commits that its target does not have. Your own settings are in files that git ignores, so an update keeps them.

## Opening Atelier

Atelier's rules and hooks load in sessions opened at its root. This script opens one there:

```bash
./scripts/open.sh [claude|claude-desktop|cursor|cursor-agent]
```

| Name | Opens | Needs |
|---|---|---|
| `claude` | Claude Code in the terminal | The `claude` command |
| `claude-desktop` | A new session in the Claude desktop app | macOS and the [Claude desktop app](https://support.claude.com/en/articles/14729294-open-claude-desktop-with-a-link). Claude's help says the app asks you to confirm the folder |
| `cursor` | The Cursor app | The `cursor` command. In the app, run "Shell Command: Install 'cursor' command". On macOS, without the command, it asks the system to open the app |
| `cursor-agent` | Cursor in the terminal | The `cursor-agent` command |

`claude-desktop` only prepares the new session: it chooses the folder, shown under the message box, and sends nothing. Send your first message to start the session.

Without a name, it opens your favorite. In a terminal, `./setup.sh` asks for it if there is none. To choose or change it, with or without a name:

```bash
./setup.sh --favorite
```

To use a short command from any folder, install `atelier`. It is optional:

```bash
./setup.sh --install-command
```

Then `atelier` opens your favorite, and `atelier cursor` opens Cursor only this time. To undo it:

```bash
./setup.sh --uninstall-command
```

- It creates one link, `~/.local/bin/atelier`. That folder must be in your `PATH`, the list of folders where the terminal looks for commands. It does not edit your shell files.
- It never replaces a file. If you move the Atelier folder, delete the link and install again. See [ADR 0005](docs/adr/0005-open-command.md).

## Agents in your other projects

In a terminal, `./setup.sh` asks whether to install the agents for all your projects. The default is no. Without a terminal it does not ask or install. To install without the question, or to undo it:

```bash
./setup.sh --install-agents
```

```bash
./setup.sh --uninstall-agents
```

- It creates one link per agent in `~/.claude/agents/`, so there is only one copy of each file. Claude Code and the Cursor app read that folder. The Cursor CLI does not.
- It never replaces a file. If you already have an agent with the same name, move yours out of that folder first, not into a subfolder, and install again.
- The links show the branch that is checked out in Atelier. If you move the Atelier folder, install again.
- Undo removes only links that point to Atelier.
- After an install, `doctor.sh` reports a link that is missing, broken or replaced by a copy.
- The agents are the author's and are not edited for you: some mention a global rules file (`~/.claude/CLAUDE.md`), some save memory in your home folder, and `babysit` can push and merge when you ask for it. Read an agent before you install it.

## Your own rules

Atelier's default rules are in [AGENTS.md](AGENTS.md). To change or add rules, write them in `config/rules.local.md`, which git ignores. Write only what is different. For example:

```markdown
- Ask me before every commit. Show me the message and the files.
- Start commit messages with the ticket ID.
```

Claude Code loads this file by itself, because `CLAUDE.md` imports it. Start a new session after you change it. In Cursor, `AGENTS.md` asks the agent to read it. `AGENTS.md` also says which rule wins when two disagree. These are instructions: the agent may not follow them. The file does not change what the hooks do.

Cursor's own default is to commit only when asked. `AGENTS.md` says that a request for a code change asks for its commits, but Cursor may still ask. If it does, you can add a rule that says to commit without asking to your Cursor User Rules.

## Roles

A role is a job that needs an agent, such as `code-review`. By default each one uses Atelier's agent with the same name. To use your own agent or skill instead:

```bash
./setup.sh --choose
```

Press Enter to keep a role as it is, or type a name. Only your replacements are saved, in `config/roles.local.json`, which git ignores. `doctor.sh` warns when it cannot find one. It does not search plugins.

Skills and platform rules ask for a role when they need an agent. "Roles" in [AGENTS.md](AGENTS.md) tells the agent how to find who does it. Atelier's agents are not edited, so they still name each other; `AGENTS.md` asks to treat those names as roles too. These are instructions: the agent may not follow them. Outside Atelier, its rules are not loaded, so your replacements do not apply. See [ADR 0004](docs/adr/0004-agent-roles.md).

## Swift format on commit

In a project with Swift files, a git pre-commit hook (a script that git runs before each commit) formats the Swift files of that commit with [SwiftFormat](https://github.com/nicklockwood/SwiftFormat). It covers your commits and the agent's. Install it with `brew install swiftformat`.

`add-project.sh` installs the hook. For a project that you added before, or to remove it:

```bash
./scripts/swift-hook.sh --install <project>
```

```bash
./scripts/swift-hook.sh --uninstall <project>
```

- Settings: [config/swift/](config/swift/). A `.swiftformat` or `.swift-version` at the root of a project wins.
- To leave out generated or copied code, use `--exclude <path>`, relative to the project root.
- Your own options go in `config/swift.local.swiftformat`, which git ignores. For example, a file header: `--header "//\n//  Copyright © {year} Your Name. All rights reserved.\n//"`. **Careful:** it replaces the header of every Swift file that you commit, also someone else's copyright notice. Do not use it if you work on other people's code in a project without its own `.swiftformat`.
- It never replaces another pre-commit hook.
- A partly staged file is not changed: the commit goes on only if that part is already formatted. To format before a commit, run `../../scripts/swift-format.sh <file.swift>...` from the project root.
- Some rules change code, not only layout. See the limits in [ADR 0006](docs/adr/0006-swift-format-on-commit.md).

## Hooks

A hook is a script that runs on its own. `setup.sh` installs them in Atelier, without touching your user settings.

- Asks for permission before `git reset --hard`, `clean -f`, `add -A` and a forced push.
- Asks for permission before a `git push` that is not a lone `git push [-u] origin <branch>:refs/heads/<branch>` of a local `feature/`, `fix/`, `chore/` or `docs/` branch. That push and `gh pr create` go out without the hook asking; your tool's own permission settings may still ask. See [ADR 0009](docs/adr/0009-push-the-task-branch-without-asking.md). It does not see every way to publish.
- Rejects commits with attribution text.
- Does not let a project's code be edited before its `AGENTS.md` is read.
- Rejects `gh pr merge --admin`, which bypasses branch protection.
- In Claude Code, keeps the state of unattended mode: it shows you a request that the agent wrote, turns the mode on only after your short yes in the next message, shows the mode again after compaction and ends it with the session. It is still a trial. See [ADR 0011](docs/adr/0011-unattended-mode.md).

Details and limits are in [ADR 0003](docs/adr/0003-hooks.md).

## Checking

```bash
./scripts/doctor.sh
```

```bash
python3 -m unittest discover -s tests
```

GitHub runs both on Ubuntu for each pull request and each push to `main`. The check runs after a clean `./setup.sh`.

To see the risky changes to the tests of a project's branch, such as real sleeps, skipped tests or fewer assertions:

```bash
python3 scripts/check-test-changes.py repositories/<name> origin/main
```

`atelier-finish-feature` runs it before the review.

## Improving Atelier

To change Atelier itself, add it as one of your projects:

```bash
./scripts/add-project.sh <Atelier's remote>
```

It clones Atelier in `repositories/<name>`, named after the remote, such as `repositories/atelier`. The agent then changes Atelier there, with the same flow as any project, and the root stays on `main` and runs the tools. A merged change reaches the root with `./update.sh` after a release, or with `./update.sh --main` before one. See [ADR 0008](docs/adr/0008-change-atelier-from-its-clone.md).

## Documents

- [Changelog](CHANGELOG.md)
- [Design plan](docs/plan.md)
- [Decisions](docs/adr/)
