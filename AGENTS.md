# Atelier

Personal workspace for iOS, Android and KMP apps. Only the rules specific to the workspace live here.

## Global rules

The general rules (language, commits, PRs, releases, simulators, quality, TDD and comments) live in `~/.claude/CLAUDE.md`. If they are not already in your context, read that file before working. Do not copy them here.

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
