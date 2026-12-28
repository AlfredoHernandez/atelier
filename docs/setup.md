# Setup

## Getting started

You need `git`, `jq` and `python3`.

Atelier's agents are in `agents/`, so Claude Code and Cursor offer them in a session opened in Atelier. To use them in your other projects too, see [Agents in your other projects](#agents-in-your-other-projects).

```bash
./setup.sh
./setup.sh --install-command
```

The second line adds [the `atelier` command](#the-atelier-command). It is optional. Then add a project:

```bash
atelier add-project <remote> [--name <name>]
```

Without [the `atelier` command](#the-atelier-command), run `./scripts/add-project.sh` with the same arguments. The project is cloned into `repositories/`. Anything not committed and pushed does not reach the clone. Files ignored by git do not either. A remote with a password in it, such as `https://user:password@host/app.git`, or with a GitHub or GitLab token as its user, is refused: the registry would keep the secret. A repo that is already in the registry is not added again, also when its remote is written in another form, such as ssh and https.

## Opening Atelier

Atelier's rules and hooks load in sessions opened at its root. This command opens one there:

```bash
atelier open [claude|claude-desktop|cursor|cursor-agent]
```

`atelier cursor` is a short form of `atelier open cursor`. Without the command, run `./scripts/open.sh`.

| Name | Opens | Needs |
|---|---|---|
| `claude` | Claude Code in the terminal | The `claude` command |
| `claude-desktop` | A new session in the Claude desktop app | macOS and the [Claude desktop app](https://support.claude.com/en/articles/14729294-open-claude-desktop-with-a-link). Claude's help says the app asks you to confirm the folder |
| `cursor` | The Cursor app | The `cursor` command. In the app, run "Shell Command: Install 'cursor' command". On macOS, without the command, it asks the system to open the app |
| `cursor-agent` | Cursor in the terminal | The `cursor-agent` command |

`claude-desktop` only prepares the new session: it chooses the folder, shown under the message box, and sends nothing. Send your first message to start the session.

Without a name, `atelier` opens your favorite. In a terminal, `./setup.sh` asks for it if there is none. To choose or change it, with or without a name:

```bash
./setup.sh --favorite
```

## The `atelier` command

To run Atelier from any folder, install the `atelier` command. It is optional:

```bash
./setup.sh --install-command
```

| Command | Does | Same as |
|---|---|---|
| `atelier` | Opens a session with your favorite tool | `./scripts/open.sh` |
| `atelier open [<tool>]` | Opens a session with that tool | `./scripts/open.sh [<tool>]` |
| `atelier add-project <remote> [--name <name>]` | Clones a project and adds it to the registry | `./scripts/add-project.sh` |
| `atelier update [<options>]` | Updates Atelier. See [Updating](updating.md) | `./update.sh` |
| `atelier doctor` | Checks the workspace, and lists the optional tools that are missing | `./scripts/doctor.sh` |
| `atelier setup [<options>]` | Runs the setup again, or changes one setting | `./setup.sh` |
| `atelier friction [<options>]` | Shows what stopped the agent | `./scripts/friction-report.py` |
| `atelier help` | Lists the commands | |

To undo it:

```bash
./setup.sh --uninstall-command
```

- It creates one link, `~/.local/bin/atelier`. That folder must be in your `PATH`, the list of folders where the terminal looks for commands. It does not edit your shell files.
- It never replaces a file. If you move the Atelier folder, delete the link and install again. See [ADR 0005](adr/0005-open-command.md).
- An older link that only opened sessions is updated by `./setup.sh`, which `./update.sh` also runs. Until then, the old link knows no subcommands: run `./update.sh` the first time.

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
- The agents are the author's and are not edited for you: some mention a global rules file (`~/.claude/CLAUDE.md`), some save memory in your home folder, and `babysit` can push, merge and answer PR comments from your GitHub account when you ask for it. Read an agent before you install it.
