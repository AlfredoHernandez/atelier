# Design plan: Atelier

Date: 2026-11-25. Status: decisions approved; under construction.
Repo name: `atelier`.

## 1. Goal

A small repo that teaches the agent your way of working on personal projects: iOS and Android. KMP is left out of the first stable version.

It works with Claude Code and Cursor.

**Not a goal:** backend, web or workflows meant for large teams.

## 2. Principles

1. **Small.** A new skill is added only if you did that task by hand 2 or 3 times.
2. **A single source of truth.** Each rule is written once.
3. **Hooks for what is critical.** A hook is a script that runs on its own. Written rules can be forgotten.
4. **Everything external is optional.** Without a tracker, Figma or Firebase, the workflow still works.
5. **Written from scratch.** See section 3.

## 3. Origin rules

- Everything is written from scratch, based on your own needs.
- Third-party skills are installed from their original source, after checking their license.
- The repo includes no names, URLs, IDs or data from any employer or client.

## 4. Decision made: central workspace (option B)

You open the agent at the Atelier root. Your projects live inside `repositories/`, which git ignores. Each project is still a separate git repo.

The other option (installing the skills in your user folder) was discarded on 2026-11-25.

**Advantages:** everything is isolated. Skills only show up inside Atelier. There is a single place for rules, memory and configuration.

**Costs:** it needs a project registry, path rules and one more hook.

### How a project comes in

- A new project, or one published on GitHub, is **cloned** into `repositories/<name>/`.
- Your current project folder is **not moved or deleted** automatically.
- Before cloning, check the current folder: anything not committed and pushed does not reach the clone. Files ignored by git (for example keys or local configuration) do not either.
- After migrating, work in a single copy so you do not get confused.
- Do not use symlinks to external folders in v1. They can confuse the tools and the hooks.

### Project registry

`config/repositories.local.json` (ignored by git) has one entry per project:

- `name`: short name.
- `remote`: address on GitHub.
- `path`: folder inside `repositories/`.
- `default_branch`: main branch.

The platform and the commands do **not** go here. They go in each project's `AGENTS.md`.

### Rules to avoid mixing repos

- Before any git command, confirm which repo you are in. Use `git -C <path>`.
- A change to Atelier and a change to a project never go in the same commit.
- Before editing a project, the agent reads its `AGENTS.md`. Do not count on it loading by itself from the Atelier root.
- A project's own skills, hooks and settings may not load in a session opened at the root. **To be verified** in Claude Code and in Cursor.

## 5. Agents and roles

Changed by [ADR 0004](adr/0004-agent-roles.md), which also changes what section 9 says about global rules. The first plan left the agents in the user folder.

- Atelier ships its own agents in `agents/`. Installing them for all projects is optional.
- Skills and rules ask for a **role**, not for a specific agent, so each user can choose their own agent or skill. New skills do not repeat the content of an agent.
- The rules that every user needs are in "Working rules" in `AGENTS.md`. Users change them in `config/rules.local.md`. Personal preferences stay in the user's own global rules.
- Some skills visible on a machine come from plugins or other repos. Atelier's skills use the `atelier-` prefix so that names do not repeat.

## 6. Proposed structure

```text
atelier/
  README.md
  AGENTS.md            workspace rules (single source)
  CLAUDE.md            adapter: imports AGENTS.md and the local rules
  setup.sh             local setup and hook installation; safe to run again
  update.sh            updates Atelier to the latest release (ADR 0007)
  skills/atelier-<name>/SKILL.md
  .claude/skills  ->   ../skills
  .cursor/skills  ->   ../skills
  agents/              one agent per role
  .claude/agents  ->   ../agents
  .cursor/agents  ->   ../agents
  rules/               platform rules: swift, kotlin, and architecture for both
  .claude/rules/       one symlink per platform rule (ADR 0002)
  .cursor/rules/       the same, as .mdc
  hooks/
  config/
    roles.json         the roles (ADR 0004)
    repositories.template.json
    hooks/             hook settings for each tool
    swift/             shared Swift format settings (ADR 0006)
    *.local.json       ignored by git
  scripts/doctor.sh    checks that everything is fine
  scripts/add-project.sh   clones a project and registers it
  scripts/atelier.sh   the `atelier` command and its subcommands (ADR 0012)
  scripts/open.sh      opens Atelier in Claude Code or Cursor (ADR 0005)
  scripts/swift-hook.sh    installs the Swift format hook in a project (ADR 0006)
  scripts/update.sh    the logic of ./update.sh
  scripts/run-tests.py runs the tests in parallel
  memories/knowledge/  ignored by git
  repositories/        your projects, ignored by git
  tests/               tests for hooks and scripts
  evals/               agent behavior evals (real sessions, graded)
  docs/                guides and this plan, linked from the README
  docs/adr/            decisions (ADR: short note with a decision and its reason)
```

Each tool reads platform rules in its own format. [ADR 0002](adr/0002-sharing-rules.md) keeps one editable copy in `rules/` and links it to both tools.

A project's `AGENTS.md` has no template file: the format is below. `add-project.sh` and `doctor.sh` warn when it is missing.

### Each project's `AGENTS.md`

Each project declares its own values. This keeps the skills generic.

```markdown
## Project commands
- Platform: ios | android | none
- Build: <command>
- Fast tests: <command>
- Slow tests: <command>
- Skip tests for: <git glob pathspecs> | none (optional: files that no test or build reads, such as docs; a change only to them runs no tests)
- Module tests: <command with `<module>`> | none (optional: the fast tests of one module; while working, they run for the changed modules and every module that uses them)
- Format: <command, changed files only>
- Tickets: <tracker, such as linear, plane or jira>, <place> | none (with a tracker, the agent changes the status of the ticket of its task: in progress when it starts, done when its PR merges; the place says where it creates the ticket of a task that has none, in the tracker's own word, such as `plane, project ABC` or `linear, team Mobile`, and without it a supervised session asks and the others create none)
- Ticket review: yes | no (optional: with `no`, a supervised session asks nothing before it creates a ticket, and writes its own choices in it; without the line it is `yes`)
- CI: github-actions | xcode-cloud | none
- Checks: <command> | none (optional: the project's own rules that a script can check; a failure blocks the PR)
- Review: light | balanced | strict (optional: how strict the code review of this project is; without the line it is `balanced`; a file in no list that matches `Skip tests for` gets `light`)
- Light review for: <git glob pathspecs> | none (optional: files whose changes get a `light` review, such as docs)
- Balanced review for: <git glob pathspecs> | none (optional)
- Strict review for: <git glob pathspecs> | none (optional: files whose changes always get a `strict` review, such as hooks, payments or saved data; when the files of a branch ask for different levels, the highest wins)
- PR artifacts: yes | no (optional: with `no`, the agent does not publish the recorded screens or the report of a check on a device in the PR; without the line it is `yes`, and any other value counts as `no`)
```

## 7. Skills

### Version 1 (the basic workflow)

| Skill | What it does | Uses |
|---|---|---|
| `atelier-start-task` | Picks the project from the registry, reads its `AGENTS.md` and creates the branch. With a ticket, whose status it changes, or just a description: then it creates the ticket, after asking what is open. Plans a large task first | git, a tracker optional |
| `atelier-commit` | Atomic commits (one logical change per commit) | `git-commit-messages` role |
| `atelier-build` | Builds and fixes errors | `xcodebuild` or Gradle |
| `atelier-test` | Fast tests first. Slow ones only before the PR | `xcodebuild` or Gradle |
| `atelier-format` | Formats only the changed files | swiftformat, ktlint |
| `atelier-finish-feature` | Tests, the project's `Checks`, review, screens before and after, push of the task branch and PR, and a proposal to check the change on a device | `code-review` and `pr-description` roles, `atelier-record-demo`, `atelier-verify-feature`, `gh` |
| `atelier-device` | Reserves a free simulator or emulator for the session, or creates one like it when it is busy, boots it, and releases it at the end | `scripts/device.py`, `simctl`, `adb`, `emulator` |

"Changing a project's code" in `AGENTS.md` chains them for any request that changes code, so you do not have to name them.

### Version 2 (once v1 works)

| Skill | What it does |
|---|---|
| `atelier-release` | `release/X.Y.Z` branch, CHANGELOG, and tag from the commit uploaded to the store, or the commit that the project's rules name |
| `atelier-ci-check` | Finds why a run failed in GitHub Actions or Xcode Cloud, and proposes a fix, or says what a PR does or still needs. It changes no code |
| `atelier-memory` | Keeps the memory of each project, which every session reads: links, related repos, learnings and open work |
| `atelier-handoff` | Writes a note about the state of a project to share with a person. It expires after 7 days |
| `atelier-remove-dead-code` | Removes unused code in small steps, with tests for the behavior that stays first |
| `atelier-record-demo` | Screenshots, video, and a GIF with ffmpeg, from a simulator or emulator, published in the PR as an artifact if the `gh-pr-artifact` extension is installed and the project's `PR artifacts` is not `no` |
| `atelier-verify-feature` | Walks through a feature and writes a pass or fail report. For an open PR, it can publish it there as an artifact, as `atelier-record-demo` does |
| `atelier-compare-platforms` | Compares one feature in the iOS and Android apps of one product and lists where they differ. It changes no code |
| `atelier-figma-screen` | SwiftUI or Compose screen from Figma. Optional. Not built |
| `atelier-firebase` | Remote config and Crashlytics. Not built |

The other skills in both tables are built. Atelier has 15 skills, and the target below is at most 15, so building either of the last two would break it. A test compares both numbers with the folders in `skills/`.

To clean up branches or review PRs, use your rules and the `babysit` role first. Do not create a skill yet.

Adding a project is a script (`add-project.sh`), not a skill.

**Target:** at most 15 skills of our own. It was fewer than 15 until 2026-12-27, when `atelier-memory` was added at the user's request as the 15th: the old target was broken by one, so it now says what is true. To stay within it, planning a large task and explaining a PR, added on 2026-12-19 at the user's request, are parts of `atelier-start-task` and `atelier-ci-check`, and not new skills. So is writing a ticket, added on 2026-12-25.

## 8. Hooks

| Hook | What it does | Phase |
|---|---|---|
| Safe git | Asks before a `reset --hard` or `clean -f` that loses work. Always rejects `push --force`, `git add -A` and `clean -x` in the Atelier folder | 2 |
| Publishing | Asks for permission before a `git push` that leaves the computer and is not of a task branch (ADR 0009) | 3 |
| No attribution | Rejects `Co-Authored-By` and "Generated with" text in commits | 2 |
| Read `AGENTS.md` first | Blocks editing code in `repositories/<name>/` if the session did not read that project's `AGENTS.md` | 2 |
| No admin merge | Rejects `gh pr merge --admin` (ADR 0011) | 5 |
| No skipped hooks | Rejects `git commit --no-verify`, `git commit -n` and `git push --no-verify` | 5 |
| Named device | Rejects `simctl` with `booted` as the device. Asks before Gradle's connected tests with no `ANDROID_SERIAL` in the command | 5 |
| Unattended mode | Shows the request, checks the user's yes, keeps and ends the mode's state (ADR 0011) | 5 |
| Format | After editing, formats only that file | Later, and only if needed |

- Hooks are installed only in Atelier's local configuration. They do not change your user settings.
- The `AGENTS.md` hook only checks that the file was read. It does not check that the agent follows the rules.
- A hook filters common mistakes. It is not a complete security barrier.
- Claude Code and Cursor have different hook formats. A single logic, with a small adapter for each. Cursor's format is in `config/hooks/cursor-hooks.template.json`.
- **Language:** Python only for hooks, without external libraries. Bash for scripts. No Node. The agent can read JSON, and tests are easy to write in Python.

## 9. Memory

- **Knowledge:** in Atelier's `memories/knowledge/<project>/`. Git ignores it, so it needs a separate backup. If a note helps anyone who opens the project, it goes in the project's `docs/`. A note can start with a `sources` list, one `<project> <commit> <path>` for each file or folder that it depends on: `doctor.sh` then warns when one of them changed on the default branch, as of the last fetch.
- **Your preferences:** the general ones stay in your global configuration. The workspace ones go in `config/rules.local.md`.
- **Project memory:** `MEMORY.md` in that folder, added on 2026-12-27. Each session reads it before it works on the project, and `atelier-memory` says what goes in it and when it is written. It holds the open tasks too, so it replaces per-ticket notes. See [ADR 0014](adr/0014-project-memory.md).
- **Handoff:** `atelier-handoff`, added on 2026-12-18 because the user asked for it and not after doing it by hand. Since 2026-12-27 it writes a note for a person, not for the next session, and the note expires after 7 days.
- **Journal:** not in v1. It is added if you miss it.
- Session startup must be short. Target: Atelier's `AGENTS.md` under 125 lines.

## 10. Working rules

- **Branches:** by default, a branch in the current folder.
- **Worktrees:** only when you ask for them, for example for two tasks in parallel. This matches your global rule and you can keep using them.
- **TDD:** fast tests at each step. Slow tests before the PR.
- **Push:** when the feature is ready.
- **Code comments:** zero by default.
- **Releases:** your current rules for the App Store and Google Play.

## 11. Optional integrations

| Integration | How it is used | If it is not available |
|---|---|---|
| Tracker, such as Linear, Plane or Jira | MCP connector (MCP: a standard way to connect tools to the agent), when the project's `Tickets` names it. Reads the ticket, or creates it when the task has none, and sets its status when the task starts and when its PR merges | `feature/<description>` branch and PR without ID |
| Figma | MCP connector | Use a screenshot or a description |
| CodeGraph | If the project has `.codegraph/`: agents read code through it, and `atelier-remove-dead-code` lists callers with it. `doctor.sh` and `add-project.sh` show how to index a project; only the user decides to | Normal search |
| Firebase | Only in projects that use it | Ignored |

## 12. Phases

| Phase | Work | Done when | Status |
|---|---|---|---|
| 0 | Create the repo | New repo with README, `.gitignore` and the first ADR (option B) | Done |
| 1 | `AGENTS.md`, adapters, `setup.sh`, registry, `add-project.sh`, `doctor.sh` | Claude Code and Cursor load the rules, and a test project is cloned and registered | Done |
| 2 | Three hooks with tests | The tests pass and each hook blocks a real case in both tools | Done |
| 3 | v1 skills on iOS | A plain request for a code change, with no skill names, runs from the new branch to the question about the PR, in Claude Code and in Cursor | Done on 2026-11-26 |
| 4 | Android support | The same on an Android project | Done on 2026-12-02 |
| 5 | v2 and optional skills | Each one was used on a real task | In progress since 2026-12-02 |

What the trials of each phase showed, and what was not tried, is in [Trials](trials.md).

Phases 1 to 5 do not require migrating all your projects. Each one comes in when you are going to use it.

### How to test Atelier

- Unit tests for hooks and scripts. The test first, then the code. `scripts/run-tests.py` runs them in parallel.
- Agent behavior evals, which start real sessions and grade what they did. See [the evals](../evals/README.md).
- A script that checks that each `SKILL.md` has `name` and `description`, and that its links exist.
- `setup.sh` and `add-project.sh` are tested in a temporary folder.
- Both scripts warn and do not overwrite files or folders that already exist.

## 13. Risks

| Risk | How to reduce it |
|---|---|
| Atelier grows too much | Principle 1 and the 15-skill target |
| Rules duplicated or conflicting with your global configuration | Section 5 |
| Cursor and Claude Code behave differently | Test both at the end of each phase |
| A command runs in the wrong repo | Rules in section 4 and `git -C` |
| A project's `AGENTS.md` does not load | Mandatory read and hook |
| Work is lost when migrating a project | Clone, do not move. First check what is not on GitHub |
| `git clean -fdx` in Atelier deletes ignored projects, memory and configuration | The safe git hook blocks it. Do not run it by hand in Atelier |

## 14. Decisions

All made on 2026-11-25:
1. Option B: central workspace.
2. Name: `Atelier` (repo `atelier`).
3. Worktrees only when you ask for them.
4. Hooks in Python, without external libraries.
5. The repo starts as private.
6. Everything in the repo is written in English, so that anyone can use it.

Made on 2026-12-02:
7. KMP is left out of the first stable version. Phase 4 covers Android only. The rules, the skills and this plan no longer offer it as a platform. Only `agents/kotlin-testing.md` still has a hint about `kotlin.test` for multiplatform tests, because agent files are edited only when the user asks.
