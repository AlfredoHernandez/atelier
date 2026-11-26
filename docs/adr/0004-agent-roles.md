# 0004. Atelier ships its own agents, chosen by role

Date: 2026-11-25. Status: accepted, not built yet. Tool behavior comes from the docs and is not verified yet.

Replaces the "Agents" decision in [ADR 0002](0002-sharing-rules.md) and the part about agents in section 5 of the [plan](../plan.md). Until it is built, those still describe how Atelier works.

## Context

Atelier should be useful to anyone. Today it depends on agents in `~/.claude/agents/`, which only exist on the author's machine. At the same time, a user may already have their own code review or testing agent and want to keep using it.

## Decision

### Source

- The author's agents move into Atelier, in `agents/`, one at a time. This is their only editable copy.
- Each one is reviewed before it comes in: English, no personal, employer or client data, origin and license. Content that cannot be redistributed is not copied; Atelier explains how to install it.
- Atelier never changes anything in the user's home folder.

### Names

- Atelier's agents and skills are named `atelier-<name>`, including the existing skills.
- Reason: a tool shows one definition per name. In Claude Code a project agent hides a user agent with the same name, and a personal skill hides a project skill. With the prefix, both stay available.

### Roles

- Skills and agents ask for a **role**, such as `code-review`, not for a specific agent. This also covers agents that hand work to another agent.
- The default for a role is `atelier-<role>`.
- A local file ignored by git, `config/roles.local.json`, holds only the user's replacements:

```json
{ "roles": { "kotlin-testing": "my-kotlin-testing" } }
```

- A replacement is the name of an agent or a skill.
- `./setup.sh` uses the defaults without asking. `./setup.sh --choose` asks role by role. The file can also be edited by hand.
- The user types the name. The script does not try to guess which agents are similar.
- `doctor.sh` warns when it cannot find a replacement. It cannot check every source, such as plugins.

### Contracts

A replacement must respect what its role is allowed to do. Atelier cannot enforce this on someone else's agent.

| Role | Returns or does | Limits |
|---|---|---|
| `code-review` | Findings ordered by severity | No file edits, nothing posted to GitHub |
| `commit-message` | Messages and the files of each commit | Does not commit |
| `pr-description` | Title, body and labels | Does not create the PR |
| `release-notes` | Notes for a range of commits | No file edits |
| `design-patterns` | A recommendation; applies it when asked | No commits |
| `swift-testing`, `kotlin-testing` | Writes tests | No commits |
| `swift-test-doubles-architect`, `kotlin-test-doubles-architect` | Designs test doubles; says so before changing production code | No commits |
| `swift-docs` | Documentation comments | Does not change code logic |
| `swift-tdd-architect`, `kotlin-tdd-architect` | Builds a feature test first | May commit, never pushes |
| `babysit` | Moves open PRs forward | Open question below |

No role pushes without the user's permission. `babysit` is the one that does not fit yet.

### Rules

- Rules that every Atelier user needs (for example TDD, atomic commits and asking before a push) are written in Atelier.
- Personal preferences (for example reply language or tool choices) stay in the user's own global rules. They are not copied.

## What the docs say

| Topic | Claude Code | Cursor |
|---|---|---|
| Same agent name in project and user folders | Project wins | Project wins; `.cursor/` wins over `.claude/` |
| Same skill name in personal and project folders | Personal wins | Not documented |
| Agents in the home folder | Loaded | Loaded by the editor, not by the CLI |
| Symlinked agent folder | Not documented | Not documented |
| `tools`, `memory`, `effort` in an agent | Supported | Not documented |

Sources: [Claude Code subagents](https://code.claude.com/docs/en/sub-agents), [Claude Code skills](https://code.claude.com/docs/en/skills), [Cursor subagents](https://cursor.com/docs/subagents), [Cursor skills](https://cursor.com/docs/skills).

## Consequences

- The skills are renamed, so the way to call them changes.
- Agents will be linked from `.claude/agents` and `.cursor/agents` to `agents/`, like the skills. Both tools must be tested with those links before any agent depends on them.
- A role that must not edit files cannot rely on `tools` in Cursor. Cursor documents `readonly`, which also blocks commands that change state. Test this with `code-review`.
- Agents that mention `~/.claude/CLAUDE.md` or the global rules must point to Atelier's rules and the project's `AGENTS.md`.
- Some agents save memory under their name (`memory: user`). Renaming them leaves the old memory behind. Decide per agent whether to keep memory and where.
- If the author keeps a copy in the home folder to use it outside Atelier, there are two copies again.
- A replacement from the home folder may not be offered by the Cursor CLI.

## Open questions

- `babysit` pushes and merges when it is invoked. Decide, before bringing it in, whether invoking it is enough permission or it must ask.

## Order of work

1. This ADR.
2. Roles file, `setup.sh --choose` and `doctor.sh` checks. Test the links in both tools.
3. Review and bring the agents, one at a time.
4. Change the skills and rules to use roles and the new names.
5. Create `commit`, `finish-feature` and `device`.
