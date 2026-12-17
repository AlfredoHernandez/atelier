# Agent behavior evals

The unit tests check scripts and hooks. They do not check what an agent does with Atelier's rules and skills. The evals do: each case starts a real agent session with a prompt and grades what the session did.

## Run them

```bash
python3 scripts/agent-evals.py evals/cases.json --dry-run
python3 scripts/agent-evals.py evals/cases.json --yes
python3 scripts/agent-evals.py evals/cases.json --yes --case routing-test
```

- `--dry-run` lists the cases and starts nothing.
- Without `--yes` nothing starts: each session uses your model's usage, and a flow case can take several minutes.
- `--out <folder>` keeps the sandboxes, the transcripts and `results.json` there. By default they go to a new temporary folder.
- Exit 0: every case passed. 1: a case failed. 2: it could not run.

It runs Claude Code (`claude`). To run another CLI with the same options, set `ATELIER_EVALS_CLI`. Cursor is not supported yet.

Run the cases that a change touches before and after it, and compare. One run is a sample, not a proof: a model can pass a case once and fail it the next time.

## What each session gets

- A copy of Atelier's tracked files, as they are on disk, set up with `./setup.sh` and a temporary `HOME`, so the hooks are installed.
- `repositories/demo`, from `evals/fixture/demo`, the only project in the registry. Its `origin` is a bare repo in the sandbox, so a push stays on this machine.
- A `gh` stub that logs each call and returns empty results.
- `--permission-mode bypassPermissions` and `--setting-sources project,local`: the session does not ask, and it does not load your user settings.

It is not a full sandbox: the session runs as you, with your `HOME`, so that the CLI can sign in, and with your network. Write cases that act only on `demo`.

## Write a case

A case in `evals/cases.json` has a `name` (`a-z`, `0-9` and `-`), a `prompt` written as a user would type it, and `checks`. Each check is one of:

| Check | Passes when |
|---|---|
| `{"skill": "<name>"}` | The first skill that the session loads is this one |
| `{"command": "<regex>"}` | A shell command of the session matches |
| `{"no_command": "<regex>"}` | No shell command of the session matches |
| `{"file_has": ["<path>", "<regex>"]}` | The file, relative to the sandbox's Atelier root, matches when the session ends |
| `{"file_lacks": ["<path>", "<regex>"]}` | The file does not match, or does not exist |
| `{"gh": "<regex>"}` | A `gh` call matches, such as `^pr create` |
