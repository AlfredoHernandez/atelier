# Plan a large task

Agree on what to build and split it into parts, before any code. This file changes no code, makes no commits and pushes nothing.

## 1. Read before you ask

Read the code that the task touches, the project's docs and specs, and the ticket. If the feature exists in the app of the other platform, read it there too. Do not ask the user what these already answer: write the answer and where you found it.

## 2. Ask what is still open

List the choices that change what the app does. Look for the ones that a request usually leaves out:

- What the user sees and does, step by step, and where the feature starts.
- The other states: loading, empty, an error, no network, a permission that the user denies.
- What is saved, where, and what happens to the data of people who update the app.
- The texts, in each language that the project has.
- What is out of scope.
- How to know that it is done.

Ask them in rounds of up to four, first the ones that the others depend on. For each one, give the answer that you recommend and why. Use short sentences, and explain technical terms. Stop when the questions left would not change the plan, or when the user says so.

If the task also gets a new ticket, as [ticket.md](ticket.md) says, ask once, and use the answers for the ticket and for the plan. In a supervised session, `Ticket review: no` in the project's `## Project commands` turns off the questions of the ticket, not the ones of this plan.

- Supervised session: ask also about a choice of design that is hard to undo, such as a new module, a library or a format that is saved.
- Automatic session: ask only when you cannot tell what the user wants built, and ask it all before you start. Choose the rest yourself, also the details of the list above, and write each choice in the plan and in your report.
- Unattended mode: do not ask. A question that a supervised session would ask here, and that the confirmed queue does not answer, blocks the feature, as "When a feature is blocked" in ADR 0011 says. There is no branch yet, so open no PR: write the question in the report.

## 3. Split it

A part is something that a reviewer can read and merge alone:

- The app works after each part, with its tests, and shows nothing half done. If the project has feature flags, use one. If not, connect the screen in the last part.
- It has up to about 500 changed lines, the same limit as `atelier-finish-feature`.
- A refactor that the feature needs is its own part, before the feature, with no change in behavior.
- Prefer a thin piece that works from the screen to the data over one layer at a time.
- Put first the part that could prove the plan wrong, such as an API or a library that nobody tried.

One part is a fine answer. Do not split a task to have more PRs.

## 4. Write the plan

Save it in the Atelier root, as `memories/knowledge/<project>/plan-<name>.md`. Git ignores that folder. If the file exists, read it and update it. Keep it under one page, with no secrets or real user data:

- **Goal**: what the user asked for, in their words.
- **Ticket**: its ID, if there is one.
- **Decisions**: each one, why, and who made it: the user or the agent.
- **Out of scope**.
- **Parts**: a table with the order, the goal, the modules it changes, the tests that show it is done, the parts it depends on, and its state.

Show it to the user. If they asked only for a plan, stop here.

- Supervised session: ask whether to start, and whether each part gets its own PR. A yes to the plan is not permission to push: `atelier-finish-feature` asks for each PR.
- Automatic session: go on without asking. Keep one branch and one PR, with the commits grouped by part, in that order, unless the user asked for several PRs.
- Unattended mode: go on without asking, with one PR for the feature.

## 5. Work through it

With several PRs, each part is a task: it runs "Changing a project's code" in Atelier's `AGENTS.md` from step 1, from the updated default branch. If a part needs one whose PR is not merged yet, do another part first, or stop and say what it waits for. In an automatic session, if the user asked for the whole plan, go on with the next part without asking, as "Next task" in `atelier-finish-feature` says.

After each part, update its state in the plan. If the code shows that the plan was wrong, change the plan first and say what changed. If that changes what the app does, ask in a supervised session, choose and report it in an automatic one, and block the feature in unattended mode.
