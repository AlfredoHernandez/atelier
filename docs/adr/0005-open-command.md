# 0005. A command that opens Atelier

Date: 2026-11-26. Status: accepted. The `atelier` command has subcommands since [ADR 0012](0012-atelier-subcommands.md).

## Context

Atelier's rules and hooks load in sessions opened at its root. Opening one meant going to that folder first and then starting Claude Code or Cursor.

## Decision

`scripts/open.sh` opens the Atelier root with one of four openers: `claude` (Claude Code in the terminal), `claude-desktop` (the Claude desktop app), `cursor` (the Cursor app) or `cursor-agent` (Cursor in the terminal).

- With a name, it opens that one. Without a name, it opens the favorite.
- `setup.sh` asks for the favorite in a terminal when there is none. `./setup.sh --favorite [name]` changes it. It is saved in `config/open.local.json`, which git ignores.
- There is no default favorite. Without one, the script says how to choose it.
- `claude-desktop` opens the link `claude://code/new?folder=<Atelier root>` with the macOS `open` command. The folder is URL-encoded with `jq`.
- The script adds no other options to the tools, such as `--trust` or `--force`. Extra arguments are an error.

The short command `atelier` is optional, because it changes the user's home folder.

- `./setup.sh --install-command` creates the link `~/.local/bin/atelier` to `scripts/open.sh`. `./setup.sh --uninstall-command` removes it.
- A plain `./setup.sh` does not install it. It only says how.
- It never replaces a file or another link. Undo removes only a link that points to this Atelier.
- It does not edit shell files. If `~/.local/bin` is not in the `PATH`, it warns.

## Discarded

- An alias in `~/.zshrc`: `setup.sh` would edit a user file, and it works only in zsh.
- `claude --desktop`, for `claude-desktop`: in a trial on 2026-11-26 with Claude Code 2.1.332, it did not open a session in the Atelier folder. The cause is not known.
- Only printing a line to copy: more manual work, and nothing to test or undo.
- A command named `ide`: it was considered, and `atelier` says what it opens.

## Limits

- The link has a fixed path. If you move the Atelier folder, it breaks. Delete `~/.local/bin/atelier` and install again.
- `doctor.sh` does not check the link or the favorite.
- `claude-desktop` works only on macOS. Claude's [help](https://support.claude.com/en/articles/14729294-open-claude-desktop-with-a-link) says the app always asks to confirm a folder that comes from a link. It does not show how to use the link from a terminal. Using it with `open` worked in a trial on 2026-11-26. This repo's tests use a fake `open`.
- `claude-desktop` sends no message. In a trial of `scripts/open.sh claude-desktop` on 2026-11-26 with the Claude desktop app 7.37095.0, the app showed a new session with the Atelier folder chosen and an empty message box. In an earlier try that day, the session was listed under the folder after the first message. The first try looked like it had not chosen the folder. The cause is not known.
- The `cursor` opener uses Cursor's `cursor` shell command. Without it, on macOS, it runs `open -a Cursor <Atelier root>`. Elsewhere, it needs the command. The tests use a fake `open` and a fake `uname`. In a trial on 2026-11-26 with Cursor 3.32.4, the script ran with a `PATH` that did not include the `cursor` command, and the Cursor app showed the Atelier folder chosen for a new chat. Atelier had been opened in Cursor before, and it was not recorded whether Cursor was closed before the run.
- It does not choose the folder of the Claude or Cursor desktop sessions that are already open.
