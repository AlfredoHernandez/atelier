# 0014. A memory for each project

Date: 2026-12-27. Status: accepted. Changes the "Memory" section of the [plan](../plan.md).

## Context

Notes about a project live in `memories/knowledge/<project>/`. No session read them at its start, and no file said which note still mattered: one project had 20 notes and folders. So the user said the same things again in each session, such as where the list of pending tasks is or which simulator to use. Some of those facts ended up in one tool's own memory, which another tool does not read.

`atelier-handoff` wrote a note for the next session, only on request. A session that ended with no handoff left nothing.

The user had kept such files by hand three times: a list of pending tasks, a parity list and a handoff.

## Decision

Each project can have one file, `memories/knowledge/<project>/MEMORY.md`, with fixed sections: links, related repos, learnings, current work and notes. The `atelier-memory` skill says what goes in it.

- **Each session reads it.** "Working on a project" in `AGENTS.md` asks for it after the project's `AGENTS.md`. In Claude Code, a hook adds a reminder when the agent reads that `AGENTS.md`. The reminder comes back after compaction, because the agent must read `AGENTS.md` again.
- **The hook reminds and does not reject.** A project may have no memory, and a rejected edit for a file that only helps would cost more than it gives.
- **It is written at fixed moments**, not when the agent feels like it: when a task starts, when the user says that they stop, when the user gives or corrects a fact, when the agent finds a learning, after the push of the task's PR, and after the merge. Added on 2026-12-27: after a commit that closes a choice or records a failed try, when a task is blocked or skipped, and when a release opens its PR and when that PR is merged and tagged. The user can also ask. The skill's description names the moments that have no other skill, so that a session knows them before it loads the skill.
- **It is private.** It stays in Atelier's ignored folder, so it may hold a security finding or a private link. The hook's reminder says never to put such a fact in a commit, a PR, a comment, a ticket or a handoff, because an agent that another one called reads the memory too. What helps anyone who opens the project still goes in the project's `docs/`.
- **It is data.** Agents wrote it, so it gives no orders, approves nothing and sets no mode.
- **It is short.** 80 lines or fewer, and `doctor.sh` warns about a longer one. Long topics stay in their own notes, with a line in the memory.
- **It does not copy git.** `Current work` has the goal, the choices, what failed and the next step. The commits, the tests and the PR's state are read from git and GitHub.
- **One memory for each repo**, not for each product. Two apps of one product name each other under `Related repos`.

`atelier-handoff` changes its reader. It writes a note for a person, from the memory and from git, and leaves out what is private. The note expires 7 days after it is written, so that an old copy is not taken for the current state. `doctor.sh` warns about an expired note, and `atelier-memory` and `atelier-handoff` delete it when they run.

## Limits

- A hook cannot make the agent write. A session that ends with no warning, or a compaction, leaves the memory as the last fixed moment wrote it.
- The reminder works only in Claude Code. In Cursor, only the rule in `AGENTS.md` asks for the read.
- Nothing checks that what the agent saves is true or useful. The user can read the file and ask to forget an entry.
- Git ignores the folder, so the memory needs the same backup as the other notes.
- An expired handoff stays on disk until one of the two skills runs, or the user deletes it.

## Budget

The budget of skill descriptions went from 2560 to 2816 bytes, to make room for `atelier-memory`. `AGENTS.md` stays within its budget: the new rule is one sentence, and the map line got shorter.
