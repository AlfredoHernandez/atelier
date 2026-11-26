# 0005. A command that opens Atelier

Date: 2026-11-26. Status: accepted.

## Context

Atelier's rules and hooks load in sessions opened at its root. Opening one meant going to that folder first and then starting Claude Code or Cursor.

## Decision

`scripts/open.sh` opens the Atelier root with one of three openers: `claude` (Claude Code in the terminal), `cursor` (the Cursor app) or `cursor-agent` (Cursor in the terminal).

- With a name, it opens that one. Without a name, it opens the favorite.
- `setup.sh` asks for the favorite in a terminal when there is none. `./setup.sh --favorite [name]` changes it. It is saved in `config/open.local.json`, which git ignores.
- There is no default favorite. Without one, the script says how to choose it.
- The script passes no other options to the tools, such as `--trust` or `--force`. Extra arguments are an error.

The short command `atelier` is optional, because it changes the user's home folder.

- `./setup.sh --install-command` creates the link `~/.local/bin/atelier` to `scripts/open.sh`. `./setup.sh --uninstall-command` removes it.
- A plain `./setup.sh` does not install it. It only says how.
- It never replaces a file or another link. Undo removes only a link that points to this Atelier.
- It does not edit shell files. If `~/.local/bin` is not in the `PATH`, it warns.

## Discarded

- An alias in `~/.zshrc`: `setup.sh` would edit a user file, and it works only in zsh.
- Only printing a line to copy: more manual work, and nothing to test or undo.
- A command named `ide`: it was considered, and `atelier` says what it opens.

## Limits

- The link has a fixed path. If you move the Atelier folder, it breaks. Delete `~/.local/bin/atelier` and install again.
- `doctor.sh` does not check the link or the favorite.
- The `cursor` opener needs Cursor's `cursor` shell command.
- It does not choose the folder of the Claude or Cursor desktop sessions that are already open.
