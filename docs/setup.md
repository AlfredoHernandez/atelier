# Setup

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
- It never replaces a file. If you move the Atelier folder, delete the link and install again. See [ADR 0005](adr/0005-open-command.md).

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
