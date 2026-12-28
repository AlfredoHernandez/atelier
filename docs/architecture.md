# Architecture

Atelier is a folder that you open with an AI agent. It has no server, and your apps do not depend on it. It gives the agent instructions to read, and programs that check some of what the agent does.

```mermaid
flowchart TB
    you([You]) -- "ask in your own words" --> main

    subgraph tool["Claude Code or Cursor, opened at the Atelier root"]
        main["Main agent"]
        called["Called agents<br/>review, tests, commit messages, PR text, babysit"]
        main -- "calls a role" --> called
    end

    subgraph instructions["Instructions: the agent reads them and may not follow all"]
        rules["AGENTS.md<br/>working rules, session mode, roles"]
        skills["skills/<br/>one for each step: start, test, commit, finish, release"]
        platform["rules/<br/>Swift, Kotlin and architecture"]
        agents["agents/<br/>one file for each role"]
        rules -- "names the skill of each step" --> skills
    end

    subgraph checks["Programs: they run the same way each time"]
        hooks{{"hooks/<br/>ask, reject or say nothing"}}
        scripts["scripts/<br/>doctor, update, add-project,<br/>reserve a simulator, checks for the PR"]
    end

    subgraph yours["Your files: git ignores them"]
        projects["repositories/<br/>your apps, each one its own git repo<br/>with its own AGENTS.md and commands"]
        config["config/*.local.*<br/>your rules, roles and list of projects"]
        notes["memories/knowledge/<br/>the memory and the notes of each project"]
    end

    outside["GitHub, simulators<br/>and emulators"]
    tracker["Issue tracker"]

    main -. reads .-> rules
    main -. reads .-> platform
    called -. "are defined in" .-> agents
    config -. "changes the defaults" .-> rules
    main -. "reads and writes" .-> notes
    skills -- "tell the agent to run" --> scripts

    tool == "each command and edit" ==> hooks
    hooks == "if not rejected" ==> projects
    hooks == "if not rejected" ==> outside
    main -- "through its connector, no hook" --> tracker

    classDef checked stroke-width:4px
    class hooks,scripts checked
```

Dotted lines are text that the agent reads or writes. Thick lines are the path of each command and each edit. Thin lines are the other steps. The boxes with a thick border are programs. The agent also reads the `AGENTS.md` of a project: a hook rejects an edit to its code before that.

## The parts

| Part | What it does | Who makes it happen |
|---|---|---|
| [`AGENTS.md`](../AGENTS.md) | The rules for every session: git, tests, when to ask, and who does each role | The agent |
| `skills/` | The steps of one job, such as testing or opening a PR. The agent loads one when it needs it. See [Skills](how-it-works.md#skills) | The agent |
| `rules/` | How to write Swift and Kotlin code, and the architecture for both | The agent |
| `agents/` and `config/roles.json` | A role is a job that needs an agent, such as `code-review`. You can [use your own](customizing.md#roles) | The agent |
| `hooks/` | Look at each shell command and each edit before it runs, and at a few other moments, such as when the tool shortens a long conversation. They do not see what goes through a connector, such as the one of an issue tracker. See [Hooks](hooks.md) | A program |
| `scripts/` | Set up, update and check Atelier, add a project, reserve a simulator or emulator, and check a branch before its PR | A program, when you or the agent run it |
| `config/*.local.*` | Your rules, your roles and the list of your projects. An update never changes them | You |
| `repositories/` | Your apps. The `AGENTS.md` of each one gives its platform and its commands to build and test | You |
| `memories/knowledge/` | For each project, a `MEMORY.md` that each session reads, with its links, related repos, learnings and open tasks, and the other notes. See [ADR 0014](adr/0014-project-memory.md) | The agent, and you when you ask |

`.claude/` and `.cursor/` hold no rules of their own: they link to `skills/`, `agents/` and `rules/`, so both tools read the same files. `setup.sh` writes the hook settings of each tool.

## Why it is split this way

- **Instructions are easy to change, but the agent can forget one.** So a hook also checks the most common ways to lose work or to publish something by mistake. The hooks do not see everything: [ADR 0003](adr/0003-hooks.md) lists their limits.
- **The skills do not know your app.** They read its commands from its `AGENTS.md`, so the same skill works for an iOS and an Android app.
- **The skills ask for a role, not for an agent.** You can change who does a job without changing a skill.
- **Your files are apart from Atelier's.** An update replaces Atelier's files and leaves yours.

For the steps of a code change, see [How Atelier works](how-it-works.md#session-mode). The reasons for each decision are in the [ADRs](adr/).
