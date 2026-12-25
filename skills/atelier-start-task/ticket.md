# Write a ticket

Create the ticket of a task in the project's tracker, or rewrite one when the user asks. This file changes no code, makes no commits and pushes nothing.

## 1. When to create one

- The user asks for a ticket in the chat.
- A task that ends in a PR starts with no ticket, also a small one. `atelier-start-task` sends you here before it creates the branch, and `atelier-release` before the release branch.

`Tickets` in the project's `AGENTS.md` is the permission to create it: do not ask whether to create it, also in a supervised session.

Create none in these cases:

- `Tickets` is `none`, or the tracker's connector is missing. Go on with the task and say so in the report.
- The task has a ticket: the one that the user gave, or the one of the task branch that you stay on. A new request on that branch uses the ticket of its task. It creates no second one.

## 2. Find where it goes

The `Tickets` line names the place after the tracker and a comma, with the tracker's own word: `Tickets: plane, project ABC`, `Tickets: linear, team Mobile` or `Tickets: jira, project MOB`. A place that the user names in the chat wins.

If nothing names the place:

- Supervised session: ask once where to create it, and show the line to write in the project's `AGENTS.md`.
- Automatic session and unattended mode: create no ticket, go on with the task and say so in the report.

Never guess the place from old branches, PRs or tickets.

## 3. Read, then ask

Read first, as step 1 of [plan.md](plan.md) says. Do not ask the user what the code, the docs or the request already answer.

The questions are the choices that step 2 of [plan.md](plan.md) lists. `Ticket review` in `## Project commands` says whether to ask them: `yes` or `no`. Without the line it is `yes`.

- Supervised session with `yes`: ask in rounds of up to four, first the ones that the others depend on, each with the answer that you recommend and why. Stop when the questions left would not change the ticket, or when the user says so. A simple ticket, such as a bug with clear steps, gets no questions.
- Supervised session with `no`: ask nothing. Choose yourself.
- Automatic session, with `yes` or `no`: ask nothing about the ticket. Choose yourself. Ask only when you cannot tell what the user wants built.
- Unattended mode: never ask. Choose yourself, and create the ticket.
- A release: no questions.

When a large task also needs a plan, the questions of both are the same: ask them once.

## 4. Write it

Write the title and these sections, in this order, with no secrets or real user data:

- **Goal**: what changes for the person who uses the app, in one or two sentences.
- **Problem**: what happens today, and what shows it.
- **Done when**: a list. Each point is something that a person or a test can check. "The PR is merged" is not one.
- **Out of scope**: what a reader could expect and this ticket leaves out.
- **Decisions**: each choice, and who made it: the user or the agent. Write each choice of yours here as made by the agent, and in your report.

Leave out "Problem", "Out of scope" or "Decisions" when it would be empty. Write it in English, unless the project's rules name another language. Use short sentences. Set only the title and the text: no priority, estimate or label, unless the user asks.

## 5. Show the link

Right after you create the ticket, before you create the branch or change a file, write its ID, its title and its link to the user, as text in the chat, in every session mode. Do not wait for an answer: go on with the task. If the tracker gives no link, write the ID and say that there is no link. The report of `atelier-start-task` and your final report have the link too.

If the tracker refuses to create it, say so in the report and go on with no ticket.

## 6. Refine a ticket that exists

Only when the user asks, such as "refine ABC-5". Read the ticket, follow steps 3 and 4, and replace its text. Keep what it already decided, unless the user changes it. Then show its link. Without that request, never change the text of a ticket that already exists.
