# 0012. Subcommands for the `atelier` command

Date: 2026-12-17. Status: accepted. Changes the command part of [ADR 0005](0005-open-command.md).

## Context

The `atelier` command only opened a session. To add a project, update Atelier or check the workspace, the user had to go to the Atelier folder and run a script by its path, such as `./scripts/add-project.sh`.

## Decision

`~/.local/bin/atelier` now points to `scripts/atelier.sh`, which runs the script for each subcommand:

| Subcommand | Script |
|---|---|
| none, or a tool name such as `cursor` | `scripts/open.sh` |
| `open` | `scripts/open.sh` |
| `add-project` | `scripts/add-project.sh` |
| `update` | `update.sh` |
| `doctor` | `scripts/doctor.sh` |
| `setup` | `setup.sh` |
| `friction` | `scripts/friction-report.py` |
| `backup`, added on 2026-12-28 | `scripts/backup.py` |
| `check-project`, added on 2026-12-28 | `scripts/check-project-commands.py` |
| `help`, `-h`, `--help` | prints the list |

- The arguments after the subcommand go to the script as they are. It runs in the folder where the user is, so a relative path to a local remote still works.
- `atelier` alone and `atelier <tool>` work as before.
- An unknown subcommand fails and prints the list.
- The scripts stay where they are, and agents and docs can still run them by path.
- A link to `scripts/open.sh` of this Atelier, made before this change, is Atelier's own: `./setup.sh` and `./setup.sh --install-command` replace it with the new link, and `--uninstall-command` removes it. Any other file or link is still never replaced.

## Discarded

- All scripts as subcommands, such as `swift-hook`, roles and favorite: they are rare, and `setup.sh` options already cover most of them.
- Subcommands in `scripts/open.sh`: that script would do two jobs.

## Limits

- An old link knows no subcommands until `./setup.sh` runs, for example through `./update.sh`.
- Going back to a version before this one breaks the link: it points to a `scripts/atelier.sh` that no longer exists, and the old setup neither replaces nor removes it. Delete `~/.local/bin/atelier` and install again.
- The scripts' own messages, such as the usage line of `add-project.sh`, still name the script, not the subcommand.
