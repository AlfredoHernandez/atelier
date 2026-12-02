# 0002. Share rules between Claude Code and Cursor

Date: 2026-11-25. Status: accepted. Verified in Claude Code and in the Cursor CLI. The Cursor app, only in part.

[ADR 0004](0004-agent-roles.md) replaces the decisions about agents and global rules. The one about global rules is already built, and `CLAUDE.md` now imports `config/rules.local.md` too. The one about agents is built: the agents are in `agents/`, linked, and can be installed in the home folder.

## Context

Each tool reads rules in its own format. We do not want two editable copies. The global rules live in `~/.claude/CLAUDE.md`.

## Decision

- **Workspace rules:** `AGENTS.md`. Cursor reads it directly. `CLAUDE.md` only imports it.
- **Platform rules:** one file in `rules/`, with `paths` (Claude Code) and `globs` (Cursor). It is connected with symlinks: `.claude/rules/<n>.md` and `.cursor/rules/<n>.mdc`.
- **Global rules:** not copied. `AGENTS.md` asks to read `~/.claude/CLAUDE.md` if it is not in context.
- **Agents:** neither copied nor linked. `AGENTS.md` asks to read `~/.claude/agents/<name>.md` if the tool does not offer the agent.
- **Comments:** there is no `rules/comments.md`. The rule is already in the global rules. Since then, it is also a default in `AGENTS.md`, because other users do not share the author's global rules.
- `AGENTS.md` also asks to read the platform rule, in case the tool does not load it by itself.

## Consequences

- `doctor.sh` checks the symlinks and that `paths` and `globs` match.
- `globs` is a comma-separated string, in the same order as `paths`.

## Verified

Claude Code 2.1.329:

- Loads `AGENTS.md` at startup.
- Loads `rules/swift.md` through the symlink when reading a `.swift` file inside `repositories/`, even though git ignores it.
- Offers a skill that is in `skills/`, through the `.claude/skills` symlink.
- Does not load any `CLAUDE.md` that is in a session's temporary folder. Tests are done outside it.

Cursor CLI 2026.11.22:

- Loads `AGENTS.md` at startup.
- Follows the symlinks in `.cursor/rules/`.
- Loads the Swift rule when reading a `.swift` file, also inside `repositories/`.
- Follows the `.cursor/skills` symlink and shows each skill only once.
- Does not load `~/.claude/CLAUDE.md` or the agents in `~/.claude/agents/` by itself.
- With the instruction in `AGENTS.md`, it read both when a task needed them.
- Asks to mark the folder as trusted before working.

In Cursor, the global rules and agents depend on the agent following `AGENTS.md`. It is not guaranteed.

Cursor app:

- Loads `AGENTS.md`: in a new chat it answered with the test command without showing reads or searches.

## To be verified

- In the Cursor app: platform rules, skills, global rules and agents. According to the documentation, the editor does read `~/.claude/agents/`.
