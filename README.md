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

`AGENTS.md`, the platform rules and the plan also refer to global rules in `~/.claude/CLAUDE.md` and agents in `~/.claude/agents/`. They live outside this repo (see [ADR 0002](docs/adr/0002-sharing-rules.md)), so you need your own.

```bash
./setup.sh
```

```bash
./scripts/add-project.sh <remote> [--name <name>]
```

The project is cloned into `repositories/`. Anything not committed and pushed does not reach the clone. Files ignored by git do not either.

## Roles

A role is a job that needs an agent, such as `code-review`. By default each one will use Atelier's own agent. To use your own agent or skill instead:

```bash
./setup.sh --choose
```

Press Enter to keep a role as it is, or type a name. Only your replacements are saved, in `config/roles.local.json`, which git ignores. `doctor.sh` warns when it cannot find one. It does not search plugins.

This is not finished: Atelier's agents are not here yet, and the skills do not use roles. See [ADR 0004](docs/adr/0004-agent-roles.md).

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
