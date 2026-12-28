---
name: atelier-handoff
description: Writes a note about the state of a project to share with a person, with no private facts. Use it when the user asks for a handoff or a summary to give to someone.
---

# Handoff

Write a note that the user can give to another person, such as a colleague or a client, about where a project or a task stands. This skill changes no code, makes no commits and pushes nothing. It does not send the note: the user does.

A new session does not need a handoff to continue the work: it reads the project's memory, as `atelier-memory` says.

## 1. Know who reads it

If the user did not say who the note is for and what it is about, ask once. The reader changes how much detail the note has and its language: a colleague wants branches and next steps, a client wants what is done and what is left. In an automatic session, do not ask: write for a colleague, in the language of the user's request, and say so.

## 2. Check the state

Do not write the state from memory. Read the project's `memories/knowledge/<project>/MEMORY.md`, then check it against git. Find each repo of the task in the registry, with its `path` and `default_branch`. For Atelier with no clone there, use its root: `git -C <path> symbolic-ref --short refs/remotes/origin/HEAD` shows its default branch, after `origin/`. If a folder has no `.git`, skip it and say so: `git` and `gh` would act on the Atelier repo.

In each repo, run the commands of step 7 of `atelier-memory`, all but the `switch` and the `pull`: the handoff changes no branch and no file. They fetch, list the task's branch and its PRs, and show the status and the commits that the default branch does not have.

## 3. Write the note

Save it in the Atelier root, as `memories/knowledge/<project>/handoff-<name>.md`, where `<name>` is short, such as the topic or the branch without its type. Git ignores that folder. With more than one project, write one note, in the main one. If the file exists, read it, replace what is no longer true and set its `expires` date again.

The note starts with the day that it expires, 7 days after today, so that an old copy is not taken for the current state:

```markdown
---
expires: 2026-01-31
---
```

Then, in this order:

- **For**: who the note is for, and its date.
- **Summary**: where the project or the task stands, in two or three sentences.
- **Done**: what is finished, with a link to each PR.
- **In progress**: each open task, with its branch, its PR and what is missing.
- **Important to know**: the choices and the limits that the reader needs, and who decided each one.
- **Next**: what comes next, and the questions that are still open.

Link to a PR, a commit or a document instead of copying it. Keep it under one page.

## 4. Take out what is not to share

The memory is private. The note is not. Before you save it, leave out:

- Secrets, keys and real user data.
- Security and privacy findings that are not fixed yet.
- What the project's memory marks `(private)`, and any fact from such an entry.
- Links that only the user can open, such as a private artifact or a dashboard, unless the user asks for them.
- What a tool's own memory says about the user.
- Names, URLs, IDs or data from employers or clients that the reader should not see.

If you are not sure about a fact, leave it out, and list it for the user in the report. In a supervised session, ask instead.

## 5. Report

Give the path of the note and the day that it expires. Say what you left out and why. Say what is only on this computer, such as changes with no commit or commits with no push: the reader cannot see them.

Add a line for the note under `Notes` in the project's memory. Delete the handoffs of the project that expired, without asking, and name each one, as step 8 of `atelier-memory` says.
