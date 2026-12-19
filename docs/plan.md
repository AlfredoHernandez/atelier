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
4. **Everything external is optional.** Without Linear, Figma or Firebase, the workflow still works.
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
  hooks/
  config/
    workspace.template.json
    repositories.template.json
    *.local.json       ignored by git
  templates/           AGENTS.md for a project (ios, android)
  scripts/doctor.sh    checks that everything is fine
  scripts/add-project.sh   clones a project and registers it
  scripts/atelier.sh   the `atelier` command and its subcommands (ADR 0012)
  scripts/open.sh      opens Atelier in Claude Code or Cursor (ADR 0005)
  scripts/swift-hook.sh    installs the Swift format hook in a project (ADR 0006)
  scripts/update.sh    the logic of ./update.sh
  memories/knowledge/  ignored by git
  repositories/        your projects, ignored by git
  tests/               tests for hooks and scripts
  docs/                guides and this plan, linked from the README
  docs/adr/            decisions (ADR: short note with a decision and its reason)
```

Each tool reads platform rules in its own format. Phase 1 has to decide how to connect `rules/` to both, without keeping two editable copies.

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
- Tickets: linear | none
- CI: github-actions | xcode-cloud | none
- Checks: <command> | none (optional: the project's own rules that a script can check; a failure blocks the PR)
```

## 7. Skills

### Version 1 (the basic workflow)

| Skill | What it does | Uses |
|---|---|---|
| `atelier-start-task` | Picks the project from the registry, reads its `AGENTS.md` and creates the branch. With a Linear ticket or just a description. Plans a large task first | git, Linear optional |
| `atelier-commit` | Atomic commits (one logical change per commit) | `git-commit-messages` role |
| `atelier-build` | Builds and fixes errors | `xcodebuild` or Gradle |
| `atelier-test` | Fast tests first. Slow ones only before the PR | `xcodebuild` or Gradle |
| `atelier-format` | Formats only the changed files | swiftformat, ktlint |
| `atelier-finish-feature` | Tests, the project's `Checks`, review, screens before and after, push of the task branch and PR | `code-review` and `pr-description` roles, `atelier-record-demo`, `gh` |
| `atelier-device` | Picks a simulator or emulator that is already installed | `simctl`, `adb`, `emulator` |

"Changing a project's code" in `AGENTS.md` chains them for any request that changes code, so you do not have to name them.

### Version 2 (once v1 works)

| Skill | What it does |
|---|---|
| `atelier-release` | `release/X.Y.Z` branch, CHANGELOG, and tag from the commit uploaded to the store, or the commit that the project's rules name |
| `atelier-ci-check` | Finds why a run failed in GitHub Actions or Xcode Cloud, and proposes a fix, or says what a PR does or still needs. It changes no code |
| `atelier-handoff` | Writes a note so that a new session can continue the work |
| `atelier-remove-dead-code` | Removes unused code in small steps, with tests for the behavior that stays first |
| `atelier-record-demo` | Screenshots, video, and a GIF with ffmpeg, from a simulator or emulator |
| `atelier-verify-feature` | Walks through a feature and writes a pass or fail report |
| `atelier-compare-platforms` | Compares one feature in the iOS and Android apps of one product and lists where they differ. It changes no code |
| `atelier-figma-screen` | SwiftUI or Compose screen from Figma. Optional |
| `atelier-firebase` | Remote config and Crashlytics |

To clean up branches or review PRs, use your rules and the `babysit` role first. Do not create a skill yet.

Adding a project is a script (`add-project.sh`), not a skill.

**Target:** fewer than 15 skills of our own. To stay under it, planning a large task and explaining a PR, added on 2026-12-19 at the user's request, are parts of `atelier-start-task` and `atelier-ci-check`, and not new skills.

## 8. Hooks

| Hook | What it does | Phase |
|---|---|---|
| Safe git | Blocks `push --force`, `reset --hard` and `clean -f` without permission, and always `git add -A` | 2 |
| Publishing | Asks for permission before a `git push` that is not of a task branch (ADR 0009) | 3 |
| No attribution | Rejects `Co-Authored-By` and "Generated with" text in commits | 2 |
| Read `AGENTS.md` first | Blocks editing code in `repositories/<name>/` if the session did not read that project's `AGENTS.md` | 2 |
| No admin merge | Rejects `gh pr merge --admin` (ADR 0011) | 5 |
| Unattended mode | Shows the request, checks the user's yes, keeps and ends the mode's state (ADR 0011) | 5 |
| Format | After editing, formats only that file | Later, and only if needed |

- Hooks are installed only in Atelier's local configuration. They do not change your user settings.
- The `AGENTS.md` hook only checks that the file was read. It does not check that the agent follows the rules.
- A hook filters common mistakes. It is not a complete security barrier.
- Claude Code and Cursor have different hook formats. A single logic, with a small adapter for each. Cursor's current format has to be verified before writing it.
- **Language:** Python only for hooks, without external libraries. Bash for scripts. No Node. The agent can read JSON, and tests are easy to write in Python.

## 9. Memory

- **Knowledge:** in Atelier's `memories/knowledge/<project>/`. Git ignores it, so it needs a separate backup. If a note helps anyone who opens the project, it goes in the project's `docs/`. A note can start with a `sources` list, one `<project> <commit> <path>` for each file or folder that it depends on: `doctor.sh` then warns when one of them changed on the default branch, as of the last fetch.
- **Your preferences:** the general ones stay in your global configuration. The workspace ones go in `config/rules.local.md`.
- **Per-ticket notes and journal:** not in v1. They are added if you miss them. `atelier-handoff`, added on 2026-12-18 because the user asked for it and not after doing it by hand, writes one only on request.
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
| Linear | MCP connector (MCP: a standard way to connect tools to the agent). Reads the ticket and changes its status following your rules | `feature/<description>` branch and PR without ID |
| Figma | MCP connector | Use a screenshot or a description |
| CodeGraph | If the project has `.codegraph/`: agents read code through it, and `atelier-remove-dead-code` lists callers with it. `doctor.sh` and `add-project.sh` show how to index a project; only the user decides to | Normal search |
| Firebase | Only in projects that use it | Ignored |

## 12. Phases

| Phase | Work | Done when |
|---|---|---|
| 0 | Create the repo | New repo with README, `.gitignore` and the first ADR (option B) |
| 1 | `AGENTS.md`, adapters, `setup.sh`, registry, `add-project.sh`, `doctor.sh` | Claude Code and Cursor load the rules, and a test project is cloned and registered |
| 2 | Three hooks with tests | The tests pass and each hook blocks a real case in both tools |
| 3 | v1 skills on iOS | A plain request for a code change, with no skill names, runs from the new branch to the question about the PR, in Claude Code and in Cursor |
| 4 | Android support | The same on an Android project |
| 5 | v2 and optional skills | Each one was used on a real task |

Phase 3 was marked done on 2026-11-26. What its trials on an iOS project showed:

- The plain request ran from the new branch to the question about the PR in the Claude Code CLI, and in the Cursor CLI with Grok 4.7 (the model the user reported). No trial in the Cursor app passed.
- Not every role rule was followed. In Claude Code, some commit messages did not come from the `git-commit-messages` role, and the run said so. In the later Cursor trial, general agents did role jobs, and some role agents were not tried first.
- With Composer 2.5, earlier Cursor runs skipped parts of the flow, such as the failing test first, the review or the commits. Composer 2.5 was not tried again with the latest rules.
- A second change in the same session was only tried in Cursor. After it, the PR text was not written again.
- Some rules came after the last trial and have not been tried, such as writing the PR text again after new commits, and skipping an agent's start after a model error.
- The publishing hook was not fully checked in a tool. See "Verified" and "To be verified" in ADR 0003.

See "Verified" in ADR 0004 for the trials.

Phase 4 was marked done on 2026-12-02. It covers Android only: KMP is left out of the first stable version (see "Decisions"). The flow ran on Android in Claude Code and in the Cursor app (Grok 4.7). The rule changes made after the last Cursor run, such as the clearer failing test first, were not tried again. Trials on Android (2026-12-02):

- A first Android project went through the flow in Claude Code, and then in the Cursor app. The Cursor run broke rules: it installed a library with `pip` without asking and did not report it, it wrote a test that only compared a constant with its own value, and a general agent approved that test in review. Rules for these cases were added and reviewed, but they were not tried in Cursor again.
- Two real apps, one iOS and one Android, went through the flow in Claude Code with two tasks each: removing a shared contract, and a periodic refresh of the home screen. From the plain request to the question about the push, the flow ran with the right roles. The agents reported what failed first, listed the gaps, and installed nothing. Some of those first failures were only compile errors, and some changes made after a review had no failing test, because they changed no behavior. The reviews found real bugs, and each was fixed with a failing test first. A review of a task was also reported as not repeated after its last fix.
- When tests failed, the run checked whether they also failed on the default branch before blaming the change. The first task said so in its PR text. The second task said it in its final report, and its PR text was not written yet.
- The Android project's `AGENTS.md`, written before the first task, said that CI runs on pull requests, but that workflow was disabled on GitHub. The run found it and ran the checks by hand. When writing `AGENTS.md` for a project, check whether its CI is enabled.
- Small slips: the first PR text came before the CI check and was wrong until fixed. The final report of the first task did not say what the formatter did. To compare tests with the default branch, the run switched branches in the project's checkout without first checking that it was clean.
- The two apps then went through the flow in the Cursor app (Grok 4.7, medium effort), with one task each: show when the dashboard report was updated. It asked for no extra permission, because the request asked for the PRs. It used general agents for the roles whose models were not available, added almost no comments, and looked at the screenshots it recorded. On Android it wrote the test and the code together and never saw the test fail. It also ran a script that would `pip install` a library without asking, though the library was already there. Cursor added a "Made with Cursor" line to the Android PR text by itself, so a hook cannot catch it. The rule about a failing test first was made clearer after this run, and was not tried again.
- Not tried: the Cursor app with the latest rules, a rule for a slow test that must fail first, and a check by eye of a change in how something looks. The home screen refresh was not seen on screen.

Phase 5 started on 2026-12-02 with `atelier-verify-feature`, after three checks by hand in Claude Code (Android and iOS):

- An Android app, a merged PR that adds a caption: English, Spanish and offline passed, in a demo mode and with a real account. Comparing it with the iOS app found a name that was not translated. It was fixed with a failing test first.
- The iOS app, the same caption: English and Spanish passed. The offline case was not verified: a simulator uses the Mac's network.
- A second iOS app, a bottom sheet with a search: 9 cases passed, including some that its PR had not checked. Dark mode showed labels that may have low contrast.

The skill was written from those checks. It first ran on a real task the same day, in Claude Code on iOS, from a plain request to check a merged PR on the simulator, with no skill names:

- It loaded `atelier-verify-feature` and `atelier-device`, built the merge commit, used a demo mode, said which app version it replaced, and left the project on its default branch. 4 cases passed and 3 were not verified, each with its reason.
- It said that the demo data would give the same result with the old code, so the run did not prove the fix. The skill now asks for that check.
- It saw a doubt outside the cases and did not ask whether to look into it. The skill now asks for that too.
- Not tried: these two changes, Cursor, and Android.

A change in how something looks then went through the flow in Claude Code on iOS. It wrote no test, said that the project has no screenshot tests, and looked at the screen before and after. It switched the simulator to dark mode without asking and did not note which mode it had. Switching the appearance now needs no permission, but the agent notes it and puts it back.

A second change in the same session, after the PR was open, stayed on the same branch and asked for a new PR text, as the flow asks. To see large text, it changed the simulator's text size without asking. The rule now covers any setting that changes how the device shows things, such as the text size. Not tried: noting and putting back these settings, and Android.

Phase 5 counts `atelier-verify-feature` as used on a real task.

`atelier-release` was added on 2026-12-05. It was written from releases made by hand on two apps, one iOS and one Android: four versions each, and a fifth one in progress. Those releases showed:

- Each project keeps its own release rules: where the version lives, and whether a push of the release branch publishes the app. On Android, the version came from the branch name, and a second push would publish the same version code again.
- Both projects' rules tag the merge commit on the default branch. The user's global rule tags the head of the release branch. The project's rules win, so the skill reads them first.
- A release PR from a feature branch was closed and opened again from a `release/` branch.

Not tried: the skill on a real release, Cursor, and the step after the store publishes.

On 2026-12-07 the skill released Atelier 0.3.0, in Claude Code. It read ADR 0007 before it tagged, so the tag went on the squash commit on `main`. It asked for the version, and for permission to push, merge and tag. Atelier has no store, so the skill had no step for it: the PR text said so by hand, and the wait was skipped. The skill now names Atelier's paths, tests and tag commit, and skips the wait when there is no store. Not tried: an app release, Cursor, and these new lines.

`atelier-record-demo` was added on 2026-12-07. Screenshots had been added by hand to about 16 PRs of two apps, one iOS and one Android, often side by side at a width of 300. No video had been made by hand: the user asked for video and GIF anyway. `ffmpeg` is only needed for the GIF, so the skill asks before it installs it. `gh` cannot upload images, so the user drags the files into the PR. Not tried: the skill on a real task, Android, and Cursor.

`atelier-ci-check` was added on 2026-12-08. An internal build workflow on Android had failed about 7 times on the default branch, and an iOS release build had failed in Xcode Cloud. The `babysit` role already fixes a failing GitHub Actions check on an open PR, so the skill only finds the cause, and covers what `babysit` does not: Xcode Cloud, runs with no PR, and a diagnosis with no change. Xcode Cloud writes its errors and failed tests to the GitHub check, where `gh api` reads them. Its full log is only in App Store Connect. The budget of skill descriptions went from 2048 to 2560 bytes, to make room for it.

The same day it ran on real failures in Claude Code, from a request to try it, with no failure named. It listed the latest failures in each project of the registry:

- Atelier's CI had failed on a feature branch because `AGENTS.md` reached 100 lines. The skill found the cause in the log, but the next run on that branch had passed and its PR was merged. The skill now checks for a later passing run before it reads a failure.
- The Android internal build had last failed in October: a job cancelled after 15 minutes, with no failed step, so the failed log was empty and the cause could not be read. Every run since late November had passed. The skill now reads the jobs when the log is empty.
- An empty folder in `repositories/`, not in the registry and with no `.git`, made `gh` list Atelier's runs as if they were that folder's. The skill now skips a folder with no `.git`, and says so.

Not tried: the new checks on a real run, Xcode Cloud (no iOS project had a failing check), and Cursor.

`atelier-remove-dead-code` was added on 2026-12-08, at the user's request in the chat, before the task was done by hand 2 or 3 times. It runs during a feature, for the code that the change left unused, or on a request, for a scope that the user names. A search for the name is not enough on iOS and Android: storyboards, selectors, XML layouts, dependency injection and keys saved on disk use code by name, so the skill lists those checks. Tests for the behavior that stays come first. They pass before the removal, because removing dead code changes no behavior: this is the one case where a new test does not fail first. Not tried: the skill on a real task, and Cursor.

On 2026-12-09 it ran on Atelier itself in Claude Code, at the user's request. It removed an unused import and an unused test helper, with the full suite after each step, and kept 4 imports that look unused but change the import path when they load. Three lessons went into the skill:

- A first script to count names had a bug and reported every name as unused. The skill now checks a search on a name that is known to be used.
- Imports that run code when they load, and tests that the runner finds by name, were missing from the checks. So were scripts and docs that name a file by its path.
- Atelier has no build. A `Build` of `none` is now skipped instead of asking.

On 2026-12-09 it also ran on an iOS and an Android project in Claude Code, on the whole project, with the build and the fast tests after each step. Both were almost clean. On iOS it removed an unused import and an empty color. On Android it removed the template's colors, its commented-out code and a repeated activity label. In both, the `code-review` role approved the removals and found what the search had missed:

- On Android, an unused import stayed. The search relied on the Kotlin compiler and Android Lint, and neither reports one. The skill now checks the imports of every file.
- On Android, the activity also repeated the application's theme, and the manifest declared a namespace that it did not use. Four libraries had no direct use. The skill now looks for repeated settings and unused dependencies, and keeps the dependencies as Unsure.
- On iOS, the empty color was first kept because it "may be used by name". No build setting named it. The skill now does the check that settles a doubt, and says what it could not check.
- Lint failed on an error that was not dead code, but its report was complete. The skill now reads the report.

The review of these changes compiled two Swift files, only one of them with the import that both needed. The build passed. So the skill does not take a passing build as proof that a Swift import is unused.

Not tried: the new checks on a real run, a project with a lot of dead code, a removal that needs a new test first, a run during a feature, and Cursor.

Phases 1 to 5 do not require migrating all your projects. Each one comes in when you are going to use it.

### How to test Atelier

- Unit tests for hooks and scripts. The test first, then the code.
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
