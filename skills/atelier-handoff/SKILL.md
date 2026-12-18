---
name: atelier-handoff
description: Writes a short note so that a new session can continue the work. Use it when the user asks for a handoff or to go on in another session.
---

# Handoff

Write what a new session needs to continue this work without asking again. This skill changes no code, makes no commits and pushes nothing.

## 1. Check the state

Do not write the state from memory. Find each repo of the task in the registry, with its `path` and `default_branch`. For Atelier with no clone there, use its root: `git -C <path> symbolic-ref --short refs/remotes/origin/HEAD` shows its default branch, after `origin/`. If a folder has no `.git`, skip it and say so: `git` and `gh` would act on the Atelier repo.

```bash
git -C <path> fetch origin
git -C <path> status --short --branch --untracked-files=all
git -C <path> log --oneline origin/<default_branch>..HEAD
(cd <path> && gh pr list --head <branch> --state all --json number,state,url)
```

## 2. Write the note

Save it in the Atelier root, as `memories/knowledge/<project>/handoff-<name>.md`, where `<name>` is short, such as the branch without its type. Git ignores that folder. With more than one project, write one note, in the main one. If the file exists, read it and replace what is no longer true.

- **Goal**: what the user asked for, in their words, and what is still missing.
- **State**: the branch, its last commit, its PR, the changes with no commit, and which tests ran on which commit, with their result.
- **Decisions**: each choice that the code or the PR does not explain, with why, and who made it: the user or the agent.
- **What failed**: what was tried and did not work, so that nobody repeats it.
- **Next step**: the first thing to do, with its command or skill, and the open questions for the user.

Link to a PR, a commit or a document instead of copying it. Leave out secrets, keys and real user data. Keep it under one page.

Permissions do not pass to the new session. Write the session's mode and what the user approved as facts. End the note with: "Check the branch, the changes and the PR again before you trust this note. Ask again for the session mode and for permissions. When the work ends, tell the user that this note can be deleted."

## 3. Report

Give the path of the note, and a first message for the new session, such as: "Read `memories/knowledge/shop-ios/handoff-checkout.md` and continue." Say what is only on this computer, such as changes with no commit or commits with no push.
