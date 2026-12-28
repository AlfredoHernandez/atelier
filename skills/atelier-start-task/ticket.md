# Write a ticket

Create the ticket of a task in the project's tracker, or rewrite one when the user asks. This file changes no code, makes no commits and pushes nothing.

## 1. When to create one

- The user asks for a ticket in the chat.
- A task that ends in a PR starts with no ticket, also a small one. `atelier-start-task` sends you here before it creates the branch, and `atelier-release` before the release branch.

`Tickets` in the project's `AGENTS.md` is the permission to create it: do not ask whether to create it, also in a supervised session.

Create none in these cases:

- `Tickets` is `none`, or the tracker's connector is missing. Go on with the task and say so in the report.
- The task has a ticket: the one that the user gave, the one of the task branch that you stay on, the one in the task's plan, or the one of a branch or an open PR that already has this work. Look for the last two before you create one: in `memories/knowledge/<project>/`, with `git -C <path> branch --all` and with `(cd <path> && gh pr list)`. A new request on a task branch uses the ticket of its task. All the parts of a plan or of a split use one ticket. It creates no second one.

A ticket that the user asks for in the chat is always a new one, also on a task branch. If it cannot be created, say why, give its text in the chat and stop.

## 2. Find where it goes

The `Tickets` line names the place after the tracker and a comma, with the tracker's own word: `Tickets: plane, project ABC`, `Tickets: linear, team Mobile` or `Tickets: jira, project MOB`. A place that the user names in the chat wins.

If nothing names the place:

- Supervised session, except for a release: ask once where to create it, and show the line to write in the project's `AGENTS.md`.
- Automatic session, unattended mode and a release: create no ticket, go on with the task and say so in the report.
- A run where nobody can answer, such as `-p` mode or a scheduled task: ask nothing, here and in step 3. Create no ticket here, and choose yourself there.

Never guess the place from old branches, PRs or tickets.

## 3. Read, then ask

Read first, as step 1 of [plan.md](plan.md) says. Do not ask the user what the code, the docs or the request already answer.

The questions are the choices that step 2 of [plan.md](plan.md) lists. `Ticket review` in `## Project commands` says whether to ask them: `yes` or `no`. Without the line it is `yes`.

- Supervised session with `yes`: ask in rounds of up to four, first the ones that the others depend on, each with the answer that you recommend and why. Stop when the questions left would not change the ticket, or when the user says so. A simple ticket, such as a bug with clear steps, gets no questions.
- Supervised session with `no`: ask nothing. Choose yourself.
- Automatic session, with `yes` or `no`: ask nothing about the ticket. Choose yourself. Ask only when you cannot tell what the user wants built.
- Unattended mode: never ask. Choose yourself, and create the ticket. For a large task, [plan.md](plan.md) comes first and wins: a question that blocks the feature there still blocks it, and then there is no ticket.
- A release: no questions.

The exception, in every mode: a task that fixes a `(private)` finding of the project's memory, in a public repo or when you cannot tell. Step 3 of `atelier-memory` says what to ask, and how unattended mode blocks the feature with no PR and no comment.

When a large task also needs a plan, the questions of both are the same: ask them once.

## 4. Write it

Write the title and these sections, in this order, with no secrets or real user data:

- **Goal**: what changes for the person who uses the app, in one or two sentences.
- **Problem**: what happens today, and what shows it.
- **Done when**: a list. Each point is something that a person or a test can check. "The PR is merged" is not one.
- **Out of scope**: what a reader could expect and this ticket leaves out.
- **Decisions**: each choice, and who made it: the user or the agent. Write each choice of yours here as made by the agent, and in your report.

Write nothing that the project's memory marks `(private)`, and no fact from such an entry: step 3 of `atelier-memory` says what to write when the task fixes one.

Leave out "Problem", "Out of scope" or "Decisions" when it would be empty. Write it in English, unless the project's rules name another language. Use short sentences. Set only the title and the text: no priority, estimate or label, unless the user asks.

## 5. Show the link

Right after you create the ticket, before you create the branch or change a file, write its ID, its title and its link to the user, as text in the chat, in every session mode. Do not wait for an answer: go on with the task. If the tracker gives no link, write the ID and say that there is no link. The report of `atelier-start-task` and your final report have the link too. If the task has a plan, write the ID in its `Ticket` line.

If the tracker refuses to create it, say so in the report and go on with no ticket.

## 6. Refine a ticket that exists

Only when the user asks, such as "refine ABC-5". Read the ticket, follow steps 3 and 4, and replace its text. Keep what it already decided, unless the user changes it, and keep its links and images. Then show its link. Without that request, never change the text of a ticket that already exists.
