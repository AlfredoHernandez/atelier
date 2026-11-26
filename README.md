# Atelier

Personal workspace for building iOS, Android and KMP (Kotlin Multiplatform) apps with AI agents: Claude Code and Cursor.

Status: phase 3 in progress. It has rules, scripts, hooks and the first skills.

## Skills

- `start-task`: picks a project from the registry, reads its `AGENTS.md`, updates the default branch and creates the task branch.
- `build`: builds a project and fixes compile errors.
- `test`: runs the fast tests first. The slow ones, only before the PR.
- `format`: formats only the changed files.

Each project's commands come from its `AGENTS.md`.

## Getting started

You need `git`, `jq` and `python3`.

`AGENTS.md`, the platform rules and the plan also refer to agents in `~/.claude/agents/`. Most of them are not in this repo yet, so you need your own (see [ADR 0004](docs/adr/0004-agent-roles.md)).

```bash
./setup.sh
```

```bash
./scripts/add-project.sh <remote> [--name <name>]
```

The project is cloned into `repositories/`. Anything not committed and pushed does not reach the clone. Files ignored by git do not either.

## Your own rules

Atelier's default rules are in [AGENTS.md](AGENTS.md). To change or add rules, write them in `config/rules.local.md`, which git ignores. Write only what is different. For example:

```markdown
- Ask me before every commit. Show me the message and the files.
- Start commit messages with the ticket ID.
```

Claude Code loads this file by itself, because `CLAUDE.md` imports it. Start a new session after you change it. In Cursor, `AGENTS.md` asks the agent to read it. `AGENTS.md` also says which rule wins when two disagree. These are instructions: the agent may not follow them. The file does not change what the hooks do.

Cursor may ask before a commit even though Atelier's default is to commit without asking.

## Roles

A role is a job that needs an agent, such as `code-review`. By default each one uses the agent with the same name: Atelier's own, or yours until Atelier has it. To use your own agent or skill instead:

```bash
./setup.sh --choose
```

Press Enter to keep a role as it is, or type a name. Only your replacements are saved, in `config/roles.local.json`, which git ignores. `doctor.sh` warns when it cannot find one. It does not search plugins.

This is not finished: only one agent is here so far (`git-commit-messages`, in `agents/`), and the skills do not use roles. See [ADR 0004](docs/adr/0004-agent-roles.md).

## Hooks

A hook is a script that runs on its own. `setup.sh` installs them in Atelier, without touching your user settings.

- Asks for permission before `git push --force`, `reset --hard`, `clean -f` and `add -A`.
- Rejects commits with attribution text.
- Does not let a project's code be edited before its `AGENTS.md` is read.

Details and limits are in [ADR 0003](docs/adr/0003-hooks.md).

## Checking

```bash
./scripts/doctor.sh
```

```bash
python3 -m unittest discover -s tests
```

## Documents

- [Design plan](docs/plan.md)
- [Decisions](docs/adr/)
