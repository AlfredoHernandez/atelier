# Atelier

Personal workspace for iOS, Android and KMP apps.

## Working rules

These are Atelier's defaults. Before working, read these files if they exist and are not in your context:

- `config/rules.local.md`: what this user changes or adds.
- `~/.claude/CLAUDE.md`: the user's global rules.

When rules disagree, the first one on this list wins:

1. What the user asks in the chat.
2. The project's `AGENTS.md`.
3. `config/rules.local.md`.
4. The user's global rules.
5. These defaults.

A project's `AGENTS.md` can make permission rules stricter, never looser. No rules file changes what the hooks do.

### Git

- Work on a branch. Use worktrees only if the user asks.
- When a logical change is complete, commit it without asking: one logical change per commit. Stage files by path, never `git add -A`.
- Never push, amend or rewrite commits without permission.
- No attribution text in commits or PRs, such as `Co-Authored-By`.

### Code

- TDD with fast tests: run the new ones first, then all of them. Run slow tests before the PR.
- To fix a bug, write a failing test first.
- Tests are deterministic: no real `sleep`. The test controls time and concurrency.
- Keep functions small, with one job. Prefer composition over inheritance. Follow SOLID and clean architecture.
- No comments by default. Add one only to explain a reason that is not obvious.
- When a feature is done, review it before the PR and fix the real findings. Use a code review agent if there is one.

## Agents

Agents live in `~/.claude/agents/`. If a workflow asks for one and your tool does not offer it, read `~/.claude/agents/<name>.md` and follow its instructions. Do not copy them here.

## Map

- `repositories/<name>/`: projects. Each one is a separate git repo. Atelier ignores them.
- `config/repositories.local.json`: project registry (`name`, `remote`, `path`, `default_branch`).
- `rules/`: platform rules.
- `hooks/`: block common mistakes. If one blocks something, do not look for another way to do it: follow its message or ask.
- `skills/`: Atelier's own skills.
- `memories/knowledge/<project>/`: notes about each project. Git ignores them.
- `docs/plan.md`: design plan. `docs/adr/`: decisions.

## Working on a project

1. Find the project in the registry. To add one: `./scripts/add-project.sh <remote>`.
2. Before editing, read `repositories/<name>/AGENTS.md`. Do not count on it loading by itself.
3. The project's commands and platform are in that file. If they are missing, ask.
4. Before editing code, read the platform rule if it is not in your context: `rules/swift.md` or `rules/kotlin.md`.
5. The project's own skills, hooks and settings may not load in a session opened at the root.

## Do not mix repos

- Before a git command, confirm which repo you are in. For a project use `git -C repositories/<name>`.
- A change to Atelier and a change to a project never go in the same commit.
- Do not run `git clean -fdx` in Atelier: it deletes projects, memory and local configuration.
- Do not use symlinks to folders outside Atelier.

## Memory

- A note that helps anyone who opens the project goes in the project's `docs/`.
- Everything else goes in `memories/knowledge/<project>/`.

## Changing Atelier

- Write everything in English: docs, code, comments and messages.
- A new skill is added only after the task was done by hand 2 or 3 times.
- No names, URLs, IDs or data from employers or clients.
- Skills and rules are written from scratch. Third-party ones are installed from their original source, after checking the license.
- Tests: `python3 -m unittest discover -s tests`
- Workspace check: `./scripts/doctor.sh`
