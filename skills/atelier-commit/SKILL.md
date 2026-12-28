---
name: atelier-commit
description: Commits the changes of an Atelier project, or of Atelier itself, as atomic commits with messages from the git-commit-messages role. Use it when the user asks to commit or when a logical change is complete.
---

# Commit

Save the work as atomic commits: one logical change per commit. This skill does not push, amend or rewrite commits.

## 1. Prepare

Find the repo: a project in the registry, or Atelier itself. If the changes are in both, they go in separate commits.

For a project, follow "Working on a project" in Atelier's `AGENTS.md`. If its folder has no `.git`, stop: git would act on the Atelier repo.

Every git command uses `git -C <path>`. For Atelier, `<path>` is its clone in the registry, or its root if there is none.

Follow "Working rules" in Atelier's `AGENTS.md`, with the rules that win over them. If a rule asks for permission before a commit, show the files and the message of each commit and wait.

## 2. Check the state

```bash
git -C <path> status --short --branch --untracked-files=all
```

The short status does not show every operation in progress. This prints one line for each:

```bash
for f in MERGE_HEAD CHERRY_PICK_HEAD REVERT_HEAD rebase-merge rebase-apply; do if [ -e "$(git -C <path> rev-parse --path-format=absolute --git-path "$f")" ]; then echo "in progress: $f"; fi; done
```

- With nothing to commit, say so and stop.
- If a merge, rebase, cherry-pick or revert is in progress, or a file has conflicts, stop and say so.
- If it says `HEAD (no branch)`, stop and ask.
- Never commit on the default branch. For a project it is `default_branch` in the registry. For Atelier, `git -C <path> symbolic-ref --short refs/remotes/origin/HEAD` shows it, after `origin/`. If you are on it, create a branch first, named as step 6 of the `atelier-start-task` skill says.
- Changes that were already staged may be the user's choice. If they are not part of your task, ask before you commit them or take them out.

Read the changes with `git -C <path> diff` and `git -C <path> diff --cached`, and read the new files.

Leave out secrets, local configuration and generated files, such as `.env` files, keys, tokens and logs. If one of them is not ignored by git, say so. Changes that are not part of your task stay out too, unless the user asks for them.

## 3. Get the messages

Ask the `git-commit-messages` role. "Roles" in Atelier's `AGENTS.md` says how to find who does it. Ask it each time you commit, even for one small fix after a review. Ask it also when you already know what the message should say. Give it:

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
- The message has no fact from a `(private)` entry of the project's memory.

## 4. Commit, one at a time

Stage only the files of this commit, by path. Never use `git add -A`, `git add .` or `git commit -a`.

```bash
git -C <path> add -- <file> <file>
```

If one file holds two changes, stage only some of its parts. Interactive commands such as `git add -p` may not work in your tool. Instead, save the diff of the file to a patch in the temporary folder, outside Atelier, delete from the patch the parts that do not belong, and apply it to the staged files only:

```bash
git -C <path> diff --no-color --no-ext-diff --src-prefix=a/ --dst-prefix=b/ -- <file> > <patch>
git -C <path> apply --cached --recount <patch>
```

A project with Atelier's Swift hook formats during the commit. It cannot format a file that is partly staged, so format it before you split it, as `rules/swift.md` says.

You can delete a whole block, from its `@@` line to the next one. Inside a block, delete a `+` line that does not belong. Do not delete such a `-` line: replace its `-` with a space.

Check what is staged before each commit. It must be exactly this change:

```bash
git -C <path> diff --cached
```

It must also add no secret, such as a key, a token, a password or a URL with credentials, even in a file of the task. If it does, stop and ask.

Write the message to a file in the temporary folder, so that quotes and backticks stay as they are. Give `-F` the full path of the file, written out, not a variable such as `$TMPDIR`: the attribution hook can only read a path like that.

```bash
git -C <path> commit -F <message-file>
```

If a hook rejects the commit, fix the cause. Do not use `--no-verify` or look for another way around it. If a hook changed files, show them before you stage them.

## 5. Report

Say which commits you made, with their short hash and subject, and what is still not committed and why. Say that nothing was pushed.

If a commit closed a choice or recorded a try that failed, update the block of the task in the project's memory, as step 5 of `atelier-memory` says.
