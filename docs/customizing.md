# Your own rules and roles

## Your own rules

Atelier's default rules are in [AGENTS.md](../AGENTS.md). To change or add rules, write them in `config/rules.local.md`, which git ignores. Write only what is different. For example:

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

Skills and platform rules ask for a role when they need an agent. "Roles" in [AGENTS.md](../AGENTS.md) tells the agent how to find who does it, and [roles.md](roles.md) what to pass to that agent. Atelier's agents are not edited, so they still name each other; `AGENTS.md` asks to treat those names as roles too. These are instructions: the agent may not follow them. Outside Atelier, its rules are not loaded, so your replacements do not apply. See [ADR 0004](adr/0004-agent-roles.md).
