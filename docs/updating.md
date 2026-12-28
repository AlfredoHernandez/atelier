# Updating Atelier

```bash
./update.sh [--check | --yes | --status] [--main] [--no-fetch]
```

With [the `atelier` command](setup.md#the-atelier-command), `atelier update` takes the same options.

It fetches from `origin` and shows what the latest release (the newest `v*` tag on `main`) brings: the new lines of `CHANGELOG.md`, or the commits, and the changed folders. It asks before it applies them. Then it moves `main` forward to that release and runs `./setup.sh`, which adds the links of new rules. `./update.sh --help` lists the options. The old command, `./scripts/update.sh`, still works.

- `--check` only shows what is new. `--yes` applies it without asking, for agents and other places with no terminal. Without a terminal and without `--yes`, it fails and changes nothing.
- `--main` follows the tip of `origin/main` instead of the latest release.
- `--no-fetch` does not fetch from `origin`. It uses what git already has, so it works with no network.
- On another branch that exists on `origin` and has no `/` in its name, such as `nightly`, it follows that branch instead: it moves your branch forward to `origin/<branch>`. Task and release branches, such as `feature/x` or `release/1.0.0`, are not followed. `--main` works only on `main`.
- `--status` prints one line only when your branch can move forward to a newer version, and never fails. `AGENTS.md` asks the agent to run it once per session and tell you. It fetches at most once every 6 hours, with no password prompts from git. Over SSH it gives up after a few seconds; over https it stops when the transfer stalls. If you set your own SSH command, it uses it as it is, so ssh may still ask. Then it uses what git already has. With `--no-fetch`, it never fetches. It is quiet on a branch that it does not follow.
- It only moves your branch forward. It stops and changes nothing when you are on a branch that it does not follow, when tracked files have uncommitted changes, or when your branch has commits that its target does not have. Your own settings are in files that git ignores, so an update keeps them.
- It works only on Atelier's own git clone. If the Atelier folder is not one, for example a copy inside another repo, it fails and changes nothing, and `--status` prints nothing.
- If `./setup.sh` fails after the branch moved, it says "Atelier was updated, but setup failed" and exits with an error: run `./setup.sh` again.

See [ADR 0007](adr/0007-update-command.md).
