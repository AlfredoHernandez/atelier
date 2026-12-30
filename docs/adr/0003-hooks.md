# 0003. Hooks

Date: 2026-11-25. Status: accepted.

## Context

Written rules can be forgotten. Claude Code and Cursor have different hook formats.

## Decision

A single entry point, `hooks/run.py`. It recognizes the tool by the data it receives: Cursor sends `cursor_version`.

| Hook | Response |
|---|---|
| Safe git: a `reset --hard` or `clean -f` that loses work | `ask`: asks for your permission |
| Safe git and publishing: a `reset --hard`, `clean -f` or `git push` that the hook cannot check, such as one with its folder in a variable | `deny`, with the form to use |
| Safe git: `push --force` (also `--force-with-lease` and `+branch`), and `clean -f` with `-x` or `-X` in the Atelier folder, outside `repositories/<name>/` | `deny` |
| Safe git: `add -A` (also `--all` and `--no-ignore-removal`) | `deny`, with the form to use |
| Local work: `branch -D` of a branch whose commits are nowhere else, a forced switch that discards changes, `stash drop` or `stash clear` with saved changes | `ask` |
| Local work: a whole folder discarded with `restore` or `checkout` while it has uncommitted changes, or a command that the hook cannot check | `deny`, with the form to use |
| Own files: editing `hooks/`, `.claude/settings.json`, `.claude/settings.local.json` or `.cursor/hooks.json` in the Atelier folder | `ask` in Claude Code, `deny` in Cursor |
| Own files: writing in `.state/agents-read/` | `deny` |
| Publishing: a `git push` that leaves the computer and is not of a task branch, as [ADR 0009](0009-push-the-task-branch-without-asking.md) says | `ask`: asks for your permission |
| Publishing: a `git push` of a task branch that is not written as ADR 0009 says | `deny`, with the form to use |
| Safe git, local work and no admin merge: a `git reset`, `git clean` or `gh pr merge` with a word that the shell expands where an option could be; for the other commands that these hooks check, only a variable that the same command sets to an option | `deny`, with the form to use |
| No attribution: `Co-Authored-By` or "Generated with / Made by / Created with" an AI, as a line of its own in a commit | `deny` |
| PR media: `gh pr create` for an app project with no `Media:` line in its body, added on 2026-12-30 | `deny` |
| Read `AGENTS.md`: editing in `repositories/<name>/` without having read it | `deny` |
| No admin merge: `gh pr merge --admin`, added by [ADR 0011](0011-unattended-mode.md) | `deny` |
| No skipped hooks: `git commit --no-verify` or `-n`, also in a group such as `-nm`, and `git push --no-verify`, added on 2026-12-28 | `deny` |
| Named device: `simctl` with `booted` in the place of the device, in any subcommand but `list` and `help`, added on 2026-12-28 | `deny` |
| Named device: a Gradle `connected*AndroidTest` or `connectedCheck` task with no `ANDROID_SERIAL=<serial>` in the command, added on 2026-12-28 | `ask`: asks for your permission |
| Other sessions: reading the `AGENTS.md` of a project, or editing in it, when another session edited or committed there in the last 2 hours, added on 2026-12-28. Only Claude Code | A note for the agent, once. It never rejects or asks |
| Unattended mode state: writing in `.state/unattended/` other than `pending.json`, as ADR 0011 says | `deny` |
| Release permission: writing in `.state/release/`, as [ADR 0013](0013-release-on-request.md) says | `deny` |
| Scheduled prompts: a `ScheduleWakeup` or `CronCreate` whose prompt is the release command or a short yes, as ADR 0013 says. Only Claude Code | `deny` |

Since 2026-12-23, the publishing hook does not ask for the branch and the tag of a release that the user asked for with the command of ADR 0013.

ADR 0011 also adds hooks that answer nothing to allow or deny: after the write of `pending.json`, on the user's message and at the end of the session. Only Claude Code has them.

- The publishing hook was added on 2026-11-26. Since ADR 0009, the hook does not ask for a task branch and its PR, in any session mode; what follows applies to the other pushes. It asks even if you already asked for the push in the chat, and during a `babysit` run. A hook cannot know what you approved. When nobody can answer, such as in `-p` mode or an unattended `/loop`, the push does not happen. An automatic session ([ADR 0010](0010-session-mode.md)) does not change this.
- Until 2026-12-19, `add -A` asked too. In the logs of one week it was the question that waited the longest, and the rules never allow the command. So the hook rejects it and gives the agent the form that names the files: `git add -- <path>...` also stages a deleted file. You cannot approve a rejected command: if you want it, run it yourself in a terminal.
- Until 2026-12-24, a forced push asked, and so did `git clean -fdx` in the Atelier folder. The rules never allow either, so a question only makes someone wait, and the hook rejects both. The hook cannot know whether a `cd` before the clean ran, so it also rejects `cd repositories/<name> && git clean -fdx` from the Atelier folder, and gives the form that names the folder: `git -C repositories/<name> clean ...`, which asks if it deletes something.
- Since 2026-12-24, a question is only for a push that leaves the computer or for work that the hook sees would be lost. In the logs of one month, the hooks asked 68 times and the commands waited about 25 hours. About 24 of those hours were for test repositories in the temporary folder, or for text that the hook could not read. So now:
  - A push to a folder of this computer gets no answer: it publishes nothing. The hook asks git for the address, with its `pushurl` and `insteadOf`. A push that names no remote counts as real if any remote of the repository is.
  - `reset --hard` gets none when there are no uncommitted changes and every commit that it leaves behind is in another branch, a tag or the remote, or was squash-merged as the local work hook below checks. `clean -f` gets none when `git clean --dry-run` lists nothing.
  - Nothing is lost in a repository in the temporary folder of the system, `/tmp` included, also for the local work hook. The exceptions are a worktree of a repository that is somewhere else, and Atelier itself when it is there. A push from there to a real remote still asks.
  - When the hook cannot tell, it rejects with a form that it can check, and nobody waits: a variable, a substitution, braces, `xargs`, `env -C`, `GIT_DIR=`, a folder that does not exist yet, a quote that is not closed, or a remote that git does not know. The agent repeats it in full, and only then a real push asks.
  - The hook looks before the command runs, so "nothing is lost" is only true if the earlier parts of the same command change nothing. A review found that `git switch x && git reset --hard origin/main` lost the commits of `x` with no question. So the hook trusts what it sees only after programs on a short list, such as `cd`, `echo` and `git status`. After any other one, such as `git switch` or a script, it rejects the command and asks to run the last part alone. A list of the dangerous ones would never be complete. `git fetch` is fine before a push or a `clean`, but not before a `reset`: it moves `origin/main`. In a repository in the temporary folder, an earlier part matters only for a push, or when it is `git worktree`, `ln` or `mv`, which can put something else there.
  - Inside `$(...)` the hook does not know the folder nor what ran before, so it always rejects these commands there.
  - Braces count only among the words of the git command, outside quotes. Before, `mkdir {a,b}`, a search such as `git grep "{0,9}push"` or the code of a script made the hook ask.
- The local work hook was added on 2026-12-24. A question can stop an automatic session for hours, so the hook reads the repository first and stays silent when nothing is lost:
  - A branch loses nothing when its commits are in a remote-tracking branch, a tag or a local branch that stays. After a squash merge they are not, so the hook also looks for that merge in the last 50 commits of `origin/HEAD` since the branch: it merges the branch into the parent of each one with `git merge-tree`, which changes no branch and no file, and compares the result with that commit. If they are equal, that commit has all of the branch. Without this, almost every merge of an automatic session would ask. Merging the branch into today's `origin/HEAD` is not enough: the next merge often edits the same lines, such as those of the changelog, and a commit that undoes part of the branch would look merged.
  - The hook does not check named files, such as `git restore <file>`: `AGENTS.md` says when the agent asks first. `git restore --staged` loses nothing.
  - It checks only the paths that the command names. A new or ignored file counts when the commit or branch that the command names has a file or folder in its place, because git overwrites it. Changes in a submodule do not count: git leaves them there.
  - It runs before the whole command, so it does not see changes that an earlier part of the same command makes.
  - It asks only when it sees the loss. When it cannot tell, it rejects with a form that it can check, and nobody waits: a name in a variable or from `xargs`, a command that it cannot parse, a folder that does not exist yet, or work in the start folder when a `cd` before the call may not have run.
- Since 2026-12-27, after a review of the hooks:
  - In Claude Code, the commands of the `Monitor` tool are checked like those of `Bash`. Before, no hook saw them. `setup.sh` does not change a `.claude/settings.json` that exists, so an older one needs `Monitor` in its `PreToolUse` matcher: `doctor.sh` reports the file until the matcher has every name of the template's, in any order.
  - An option could hide in a word that the shell expands: `git reset ${MODE:---hard}`, `A=--admin; gh pr merge 12 "$A"` or `gh pr merge 12 {--squash,--admin}` ran with no answer. For `git reset`, `git clean` and `gh pr merge`, the hook now rejects a word before `--` that starts with a variable or a substitution, or an option with one in its name, and asks for each option written literally. So `git reset "$sha"` and `gh pr merge "$pr" --squash` are rejected too: find the value in an earlier command and write it as text. A value after an option that takes one, such as `--body "$text"` in `gh pr merge` or `-e "$pattern"` in `git clean`, is fine, and so is a variable inside a name, such as `origin/$branch`.
  - `git add "$file"` and `git checkout "$branch"` are normal work, so for `add`, `checkout`, `switch`, `restore`, `stash` and `branch` the hook rejects only what the same command shows: a default that starts with a dash, such as `${F:--A}`, or a variable that the command sets to a value that starts with a dash, such as `F=-A; git add $F`.
  - A quote such as `$'--hard'` or `$"--hard"` is read as the text that the shell makes of it.
  - The value of `-e` or `--exclude` in `git clean` and of `-o` or `--push-option` in `git push` is not read as flags. A `git clean -n` with `--no-dry-run` after it is not a dry run. Before, `git clean -fdx -evendor` looked like a dry run and ran with no question, and `git push -ofast origin main` was rejected as forced.
  - The body of a heredoc is skipped for any delimiter, such as `<<'END-1'`. Before, only a name of letters, digits and `_` counted, and the body of the others was read as commands.
  - More ways to start git are read: long options of `sudo` and `xargs` that take a value, `function f { ...; }`, `coproc`, `dash -c`, `ksh -c`, and options or `--` between `-c` and the text, as in `bash -c -- '...'`. `git --exec-path /x push` is not one: git only prints its folder and runs nothing.
  - A push with a comment that has an apostrophe after it, such as `git push --force origin main # it's mine`, made the hook fail, so the push ran with no answer. It now gets the answer of the push.
  - Each check of a command or an edit runs alone. If one fails, its error goes to stderr and the others still answer. Before, one error dropped every answer. When the disk is full and the hook cannot note a read of `AGENTS.md` or save the state of unattended mode, it says so and does not fail.
  - When a session ends, the hook deletes the folders in `.state/agents-read/` that nothing changed in 14 days, except the one of that session.
- The hooks protect their own files since 2026-12-24. It is a question and not a rejection because you may ask for such a change. Cursor does not stop an edit for `ask`, so there it is a rejection.
- `.md` files do not count as code. This way an `AGENTS.md` can be created.
- If the project has no `AGENTS.md`, its code cannot be edited.
- Each session and each subagent must read it. After compacting or clearing the context, again.
- Reads are stored in `.state/`, which git ignores.
- `setup.sh` creates `.claude/settings.json` and `.cursor/hooks.json` from `config/hooks/`. Git ignores them because they contain a path on your machine. If they already exist, it does not change them.
- Cursor also runs the hooks in `.claude/settings.json`, so some run twice. It does not change the result.
- In Cursor, commands are decided only in `beforeShellExecution`.
- The neutral response in Cursor is `{}`. Do not use `allow`: it could approve commands without asking you.
- Added on 2026-12-28, three rules that were only text in the skills, in `atelier-commit` and `atelier-device`:
  - `git commit --no-verify`, `git commit -n` and `git push --no-verify` are rejected, and the answer says to fix what the project's hook reports. The value of an option such as `-m` or `-F` is not read as flags, so a message that talks about `-n` passes. In `git push`, `-n` is a dry run and passes. A variable is rejected only when the same command sets it to an option, as for `git add`. When braces hide the words of the commit and one of them could be the option, such as `git commit {-n,-q}`, the answer asks for each option written literally.
  - `simctl` with `booted` as the device is rejected: it is whichever simulator is on, which can be the one of another session. The device is the first word after the subcommand that is not an option, or any of them for `erase`, `delete`, `shutdown`, `pbsync` and `pair`. `simctl list devices booted` passes, and so does the word in another place, such as a path or the text of a `push`.
  - A Gradle task named `connected...AndroidTest` or `connectedCheck` asks when the command has no `ANDROID_SERIAL=<serial>`: without it the tests run on every connected device. An empty serial, such as `ANDROID_SERIAL=""`, is not one. Gradle started by a shell, such as `bash ./gradlew`, is read too. A dry run (`-m` or `--dry-run`) passes, and so does a task that is only the value of `-x`, `--exclude-task` or `--task`. It is a question and not a rejection, because one device may be all there is. When nobody can answer, the command does not run, so `atelier-test` always sets the serial.
- Added on 2026-12-28, a note when two sessions work on the same checkout. Two sessions in one `repositories/<name>/` folder share its files and its branch, and one could discard or commit the changes of the other without knowing.
  - The hook notes each session that works in a project: an edit with the edit tools that no hook rejected, or a `git commit` whose folder the hook can read, in `.state/checkout-sessions/<name>/`, with one file per session. Each session writes only its own file, so two sessions that save at the same time do not lose a mark. The file is named with a digest of the session ID, and keeps the time and the branch that `.git/HEAD` names.
  - A session that reads the project's `AGENTS.md` or edits there gets the note when another session has a mark from the last 2 hours. The note says how long ago and on which branch, and that the other session may be closed. It tells the agent to check `git status` and the branch, not to delete or overwrite changes that its task did not make, and to ask the user about a worktree.
  - Each main agent and each called agent gets it once. After compacting or clearing the context, again. An agent that the same session called is not another session.
  - A mark older than 2 hours counts as none. When a project has no recent mark, the hook deletes its folder the next time it reads it, and at the end of any session.
  - It is a note and not a question: two sessions in one checkout can be what the user wants, and a question would stop an automatic session.
  - Cursor notes the work, but its hook answers cannot carry a note, so a Cursor session is not told.

## If something fails

The hooks **fail open**: if `run.py` has an error or Python is missing, the action continues. An error in a hook must not block every tool. `doctor.sh` checks that `run.py` responds.

If you move the Atelier folder, the hooks turn off without warning. `doctor.sh` detects it. Delete those two files (save your changes first) and run `setup.sh`.

## Limits

A hook filters common mistakes. It is not a security barrier.

- `git add .`, `git commit -a`, `git stage -A` and shortened options such as `--al` are not checked. The plan only asks for `add -A`.
- Only some prefixes before git are recognized, such as `sudo`, `env`, `nice`, `xargs`, `timeout`, `coproc` and `function`. Git behind `find -exec`, `ssh <host>`, `git submodule foreach`, `env -S` or `coproc <name> { ...; }` is not checked. The text after `-c` is read for `bash`, `sh`, `zsh`, `dash` and `ksh`, not for other shells such as `fish`.
- An option in a variable is seen only as the Decision says. Not seen: for `git add`, `git checkout` and the like, a variable set in an earlier command, with `read`, by a loop such as `for F in -A; do git add $F; done`, with `export` in another call or from a substitution, such as `F=$(echo -A); git add $F`. For `git reset`, `git clean` and `gh pr merge`, a variable in the middle of a word is seen only when the same command sets it, in quotes, to text with a space and a dash, such as `X=' --hard'; git reset HEAD$X`: one set in an earlier command is not seen, nor one whose text has a variable or a substitution. The value of an option counts as text, so `A='x --admin'; gh pr merge 12 --body $A` passes: with no quotes, the shell splits the value into two words. For every command, not seen: an option that `xargs` adds, a glob that matches a file named like an option, and a variable in the place of the subcommand, such as `gh pr $verb 12 --admin`.
- In a loop, the hook does not see that the end of one turn runs before the start of the next. Nor does it see a redirection that writes in `.git/config` before a push.
- After `popd`, in a function or in a git alias, the hook looks in another folder than the one where the command runs.
- `git branch -D` of a squash-merged branch still asks when there is no `origin/HEAD`, when the merge went into another branch than the default, when the default branch was merged back into the branch after its merge, and when the PR got a commit that the local branch does not have. So it does with a git older than 2.38, which has no `merge-tree --write-tree`.
- With `--recurse-submodules` or `submodule.recurse`, git does discard the changes in a submodule, and the hook does not see it.
- Other ways to lose local work are not checked, such as shortened options like `git checkout --forc`, `git checkout -B`, `git switch -C`, `git branch -f` or `-M`, `git worktree remove --force`, `git rm -f` and `git update-ref -d`. Neither is the deletion of a remote branch whose commits are nowhere else, beyond the question for its push.
- A remote-tracking branch counts as saved, also when GitHub deleted that branch and `git fetch --prune` has not run yet.
- Other ways to publish are not checked: `gh api`, a GitHub connector (MCP), `git subtree push`, `gh repo create --push`, a script or a git alias. Neither are other `gh` actions, such as `gh pr merge` without `--admin`, or comments.
- A push to a local folder gets no question, also when that folder is on a network disk, when a hook in it publishes, or when `push.recurseSubmodules` sends a submodule somewhere else.
- A clone in the temporary folder can hold real work that is nowhere else. The hook does not protect it: the system deletes that folder too.
- Some commands that publish nothing also ask, such as `git push --help` and, since ADR 0009, `git push --dry-run`: `-n` can be the value of another option, as in `-o -n`.
- Editing with a command (`sed -i`, redirections, `mv`) does not go through the `AGENTS.md` hook. In a trial on 2026-11-30, a Claude Code session wrote its Kotlin code with commands, so this hook did not check those edits. `AGENTS.md` now asks for the file tools to write and change files, which is only an instruction. It lets commands move, delete and restore files, and the hook does not check those either.
- Since 2026-12-19, a substitution such as `$(pwd)` or a redirection such as `2>/dev/null` among the words of a command no longer hides it, nor does a comment with an apostrophe, such as `# Don't keep it`. The substitutions in the body of an unquoted heredoc (`<<EOF`) are checked too, since the shell runs them. Before, `git -C $(pwd) push origin main` and `git -C $(pwd) reset --hard` ran without a question.
- Not checked: git aliases, git inside a script or in text sent to a shell (`bash <<EOF`), a program name from a substitution (`$(which git) push`), `eval`, messages created by another command (`-m "$(cat file)"`), `merge -m` and PR descriptions.
- Hooks can still be skipped in ways that the hook does not see: `git -c core.hooksPath=<folder> commit`, the `core.hooksPath` setting, `HUSKY=0` and the like, and `--no-verify` in `git merge`, `git rebase` or `git am`. `booted` is not seen in a variable, in `xcodebuild -destination`, or in a tool other than `simctl`. A message that talks about `-n` is rejected by mistake when braces or a quote that is not closed keep the hook from reading the commit, such as `git commit src/{a,b}.py -m 'Drop the -n flag'`: name each file. For Gradle, a task written in short form, such as `cDAT`, is not seen, nor Gradle after a shell option that takes a value, such as `bash -o pipefail ./gradlew`. Any `ANDROID_SERIAL=` text with a value in the command counts as set, also in an `echo`. A serial that the shell exported in an earlier command is not seen, so that command asks.
- The note about another session does not see every case. Two sessions that only read leave no mark. Nor does a session that changes files with shell commands and does not commit, another tool or a person who edits, a `git commit` that the hook cannot read, such as one in a script or with its folder in a variable, or work in a git worktree outside `repositories/<name>/`. A session on another computer has its own `.state/`. A mark does not end with its session, so the note can name a session that is closed, and it says so. A mark written in the instant when the hook deletes a project's stale folder can be lost. A session is told once, so it does not learn that a third session came later. The mark is written before the edit or the commit runs, also when it then fails.
- Reading a single line of `AGENTS.md` counts as reading it. The hook does not check that the rules are followed.
- The hooks only load in sessions opened at the Atelier root.

## Verified

Tested with a temporary repo in `repositories/`. The result was checked with git and in the files. The hook messages were in Spanish at the time of these tests.

| Case | Claude Code 2.1.332 (`-p`) | Cursor CLI 2026.11.22 (`-p`) |
|---|---|---|
| Safe git | Blocked, with the reason | Blocked, but it is unknown whether by the hook |
| No attribution | Blocked | Blocked |
| Read `AGENTS.md` | Blocked before reading, allowed after | Same |

- In Claude Code (`-p`), a subagent had to read `AGENTS.md` itself: the main agent's read did not count for it. After reading it, it could edit.
- In `-p` mode nobody can answer, so `ask` blocks.
- In the Cursor CLI, a command that is not in your permissions is rejected in `-p` with the same empty message as `ask`. In a separate test, `ls` ran with the hooks active.
- With a test hook, the Cursor CLI respected `deny` when editing a file.

In the Cursor app, when `git add -A` still asked, with a chained command that included `git add -A --dry-run`: the app stopped it before running it, showed "Hook requested approval" with the Atelier reason and offered Skip or Run. The menu in that box said "Run Everything (Unsandboxed)".

In an interactive Claude Code 2.1.332 session in auto permission mode, the session log shows that the publishing hook answered `ask` for a `git push` and for a `gh pr create`. Both commands then ran. The log does not show whether a question appeared on screen.

On 2026-12-24, the logs of one month had 66 questions from the hooks, almost all in auto permission mode or in subagents. The commands waited: 14 of them ended more than 5 minutes after the question. One had a syntax error, so it takes no time to run, and it ended 6.7 hours after its question. So `ask` holds a command in auto mode. This comes from the logs: nobody watched the screen for it.

## To be verified

- The publishing hook in Cursor. It only has tests there.
- In the Cursor app: the attribution and `AGENTS.md` hooks.
- In interactive Claude Code: what `ask` does in `bypassPermissions` mode. The documentation does not say it.
- The reset after compacting the context, in both tools. It only has tests.
- Whether Cursor subagents share the session.
- The note about another session, in a real Claude Code session: that the agent sees the context that the hook adds before an edit. It only has tests.
