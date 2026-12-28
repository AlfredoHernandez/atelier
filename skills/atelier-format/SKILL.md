---
name: atelier-format
description: Formats only the changed files of an Atelier project, with the command in its AGENTS.md. Use it when the user asks to format the code.
---

# Format

Format the files you changed, and no others.

## 1. Prepare

Follow "Working on a project" in Atelier's `AGENTS.md`. Use the `Format` command in `## Project commands`.

For Swift files, use the command in `rules/swift.md` instead, also when `Format` is `none` or missing: it matches what the commit applies. Give it only the files of the two lists in step 2. The other steps stay the same.

If it is missing, ask. If it is `none`, say so and stop. Do not use another formatter or format the whole project.

If the project folder has no `.git`, stop: git would act on the Atelier repo.

## 2. Save the state

Every git command uses `git -C <path>`.

```bash
git -C <path> status --short --untracked-files=all
```

That list is the files with uncommitted changes. Changes already committed on the branch count too:

```bash
git -C <path> fetch origin
git -C <path> diff --name-only origin/<default_branch>...HEAD
```

`default_branch` is in the registry. If both lists are empty, there is nothing to format.

Copy the files in both lists that exist, keeping their folders, to a new temporary folder outside Atelier. This way you can see only what the formatter changed.

## 3. Format

Before running anything, check that the `Format` command picks only files from those lists. If it would pick others or the whole project, do not run it and say so.

A common mistake is comparing against the tip of `origin/<default_branch>`, or against the local `<default_branch>`, which may be old. If the branch on the remote moved ahead, the command also picks files that changed only there. The comparison must start at `git merge-base origin/<default_branch> HEAD`, the point where the branch was created.

Then run it without changing it, from the project root, with the log in the temporary folder, outside Atelier:

```bash
(cd <path> && set -o pipefail && <command>) > <log> 2>&1; echo "exit $?"
```

If the exit code is not 0, stop and show the error from the log. Even if no file changed, that does not prove the formatting is correct.

## 4. Check

Run `git -C <path> status --short --untracked-files=all` again.

If a file shows up that was in neither list, stop and show it. Do not undo it without permission.

Compare each file with its copy:

```bash
git diff --no-index -- <copy> <file>
```

Do not use `git diff` without `--no-index` for this: it mixes in the changes that were already there and does not show new files. If the formatter changed code and not just formatting, build and run the fast tests.

## 5. Report

Say which files the formatter changed. If the formatter uses a config from outside the repo, say so: on another machine the result may differ.
