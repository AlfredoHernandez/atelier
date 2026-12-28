<p align="center">
  <img src="docs/assets/logo.svg" alt="Atelier logo: the letter A drawn as an easel" width="128">
</p>

# Atelier

A personal workspace for building iOS and Android apps with AI agents (Claude Code and Cursor).

You keep all your app repos in one place. You ask the agent for a change in your own words. Atelier gives it the rules, skills and safety checks to follow the same steps for each change. The rules are instructions that the agent may not always follow; only the hooks are checked by a program.

Website: [alfredohdz.io/atelier](https://alfredohdz.io/atelier/).

Status: before version 1.0, still being tried on real tasks. See [Working on Atelier](docs/development.md).

## What it does

- **One flow for every change.** The agent creates a branch, writes the tests first, makes small commits, reviews the code and opens the PR, after asking you in a supervised session.
- **Skills for common jobs.** Build, test, format, check CI, record a demo, compare the iOS and Android apps, and release.
- **Safety hooks.** Scripts that ask before a git command that would lose work, such as `git reset --hard`, and block a few others, such as a forced push.
- **Your own rules.** Change the defaults in files that git ignores, so updates keep them.

## Quick start

You need `git`, `jq` and `python3`.

```bash
./setup.sh                    # set up Atelier
./setup.sh --install-command  # add the `atelier` command
atelier add-project <remote>  # add an app repo
atelier                       # open a session in Claude Code or Cursor
```

If the terminal does not find `atelier`, add `~/.local/bin` to your `PATH` (see [Setup](docs/setup.md#the-atelier-command)), or run `./scripts/add-project.sh` and `./scripts/open.sh` instead.

Then ask for what you need, for example: "Add a logout button to the settings screen in my-app-ios".

Other commands: `atelier update` gets a new version, `atelier doctor` checks the workspace, `atelier backup <folder>` copies your notes and local config, which git ignores, and `atelier help` lists them all.

## Documentation

- [How it works](docs/how-it-works.md): the flow of a code change, session modes and the skills.
- [Architecture](docs/architecture.md): a diagram of the parts of Atelier and how they work together.
- [Setup](docs/setup.md): install, open Atelier, back up your notes and use its agents in other projects.
- [Project commands](docs/project-commands.md): what each project's `AGENTS.md` declares, the draft for a new project and its check.
- [Updating](docs/updating.md): get new versions of Atelier.
- [Your own rules and roles](docs/customizing.md)
- [Hooks](docs/hooks.md)
- [Swift format on commit](docs/swift-format.md)
- [Working on Atelier](docs/development.md): status, checks and how to improve Atelier.
- [Changelog](CHANGELOG.md), [design plan](docs/plan.md) and [decisions](docs/adr/)
