---
name: atelier-commit
description: Commits the changes of a project in the Atelier registry, or of Atelier itself, as atomic commits with messages from the git-commit-messages role. Use it when the user asks to commit or when a logical change is complete.
---

# Commit

Save the work as atomic commits: one logical change per commit. This skill does not push, amend or rewrite commits.

## 1. Prepare

Find the repo: a project in the registry, or Atelier itself. If the changes are in both, they go in separate commits.

For a project, follow "Working on a project" in Atelier's `AGENTS.md`. If its folder has no `.git`, stop: git would act on the Atelier repo.

Every git command uses `git -C <path>`. For Atelier, `<path>` is its root.

Follow "Working rules" in Atelier's `AGENTS.md`, with the rules that win over them. If a rule asks for permission before a commit, show the files and the message of each commit and wait.

## 2. Check the state

```bash
git -C <path> status --short --branch --untracked-files=all
```

- With nothing to commit, say so and stop.
- If a merge, rebase or cherry-pick is in progress, or a file has conflicts, stop and say so.
- If it says `HEAD (no branch)`, stop and ask.
- Never commit on the default branch. If you are on it, create a branch first, named as step 6 of the `atelier-start-task` skill says.
- Changes that were already staged may be the user's choice. If they are not part of your task, ask before you commit them or take them out.

Read the changes with `git -C <path> diff` and `git -C <path> diff --cached`, and read the new files.

Leave out secrets, local configuration and generated files, such as `.env` files, keys, tokens and logs. If one of them is not ignored by git, say so. Changes that are not part of your task stay out too, unless the user asks for them.

## 3. Get the messages

Ask the `git-commit-messages` role. "Roles" in Atelier's `AGENTS.md` says how to find who does it. Give it:

- The repo path and the files that belong to the task.
- The commit format from the rules that apply, such as `config/rules.local.md` or the project's `AGENTS.md`.
- Its limit: it does not commit.
- No attribution text, such as `Co-Authored-By`.

It returns the commits in order, each with its files and its message.

Check the proposal against the diff:

- Each commit has one logical change. A change and its tests go together.
- Every file of the task is in a commit.
- The message says only what that diff does. Fix or remove claims that the diff does not show.
- The message follows the format you passed.

## 4. Commit, one at a time

Stage only the files of this commit, by path. Never use `git add -A`, `git add .` or `git commit -a`.

```bash
git -C <path> add -- <file> <file>
```

If one file holds two changes, stage only some of its parts. Interactive commands such as `git add -p` may not work in your tool. Instead, save the diff of the file to a patch in the temporary folder, outside Atelier, delete from the patch the parts that do not belong, and apply it to the staged files only:

```bash
git -C <path> diff -- <file> > <patch>
git -C <path> apply --cached <patch>
```

Check what is staged before each commit. It must be exactly this change:

```bash
git -C <path> diff --cached
```

Write the message to a file in the temporary folder, so that quotes and backticks stay as they are:

```bash
git -C <path> commit -F <message-file>
```

If a hook rejects the commit, fix the cause. Do not use `--no-verify` or look for another way around it. If a hook changed files, show them before you stage them.

## 5. Report

Say which commits you made, with their short hash and subject, and what is still not committed and why. Say that nothing was pushed.
