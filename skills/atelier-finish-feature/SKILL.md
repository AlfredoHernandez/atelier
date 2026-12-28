---
name: atelier-finish-feature
description: Takes a finished task of an Atelier project, or of Atelier itself, to a PR: formats, tests, reviews, then pushes the task branch and opens its PR. Use it when the user says a feature or a fix is done, or asks to open its PR.
---

# Finish feature

Take the task branch to a pull request. This skill never merges the PR itself and never force pushes.

If a step fails or you cannot continue, stop and explain why. Do not skip a step in silence.

## 1. Prepare

Find the repo: a project in the registry, or Atelier itself. For Atelier, `<path>` is its clone in the registry, or its root if there is none.

For a project, follow "Working on a project" in Atelier's `AGENTS.md`. If its folder has no `.git`, stop: git would act on the Atelier repo. `<default_branch>` is `default_branch` in the registry.

For Atelier, `git -C <path> symbolic-ref --short refs/remotes/origin/HEAD` shows the default branch, after `origin/`. The test commands are in `## Project commands` in its `AGENTS.md`, and there is no format step.

Every git command uses `git -C <path>`. Every `gh` command runs from the repo root, as `(cd <path> && gh ...)`.

Follow "Working rules" in Atelier's `AGENTS.md`, with the rules that win over them. In an automatic session, "Session mode" there says which questions below you answer yourself.

## 2. Check the branch

```bash
git -C <path> status --short --branch --untracked-files=all
git -C <path> fetch origin
git -C <path> log --oneline origin/<default_branch>..HEAD
git -C <path> log --oneline HEAD..origin/<default_branch>
```

- If you are on the default branch or on no branch, stop and ask.
- If the branch has no commits of its own and there are no changes, say so and stop.
- If `(cd <path> && gh pr list --head <branch> --state all --json state,url)` shows a merged or closed PR and no open one, stop and ask: a new PR from this branch could repeat merged work.
- If the default branch has new commits, say so. Do not merge or rebase without permission. In an automatic session, do not merge or rebase it yourself: the `babysit` run of step 7 handles conflicts. In unattended mode, ADR 0011 says when to merge the default branch into the task branch.
- For Atelier, also for its clone in the registry, if a user of Atelier would notice the change, add or update its line under `## Unreleased` in `CHANGELOG.md`.
- If the task changed something that the project's `AGENTS.md` describes, such as a command, the CI, where code lives or how a part works, update the facts in that file on this branch, in its own commit. Never change its rules or permissions without the user. For Atelier, change only its `## Project commands`. If `CI` is `github-actions`, check that the workflow that runs on PRs is enabled: `(cd <path> && gh workflow list --all --json name,path,state)`. If it is not `active`, do not enable it without permission: say so in the PR and the report, and in step 7 do not wait for its checks.
- Commit the changes of the task with the `atelier-commit` skill. If other changes remain, show them and ask what to do before step 3: formatting would change them, and the tests would run with code that is not in the PR. Do not stash or discard them without permission. If the user keeps them, do not run a format command that would change them, and say in the PR that the tests ran with those changes and, if so, that the format did not run.
- Then count the changed lines, added plus deleted, with `git -C <path> diff --numstat origin/<default_branch>...HEAD`. Leave out binary files (`-` in the counts), lock files and generated files, such as those marked `linguist-generated` in `.gitattributes`. Over 500, look for parts that a reviewer could read and merge alone, such as a refactor before the feature. If there are some, propose a split: the parts, their order, and which ones depend on others. Ask the user whether to split. A yes means new task branches with `atelier-start-task`, one per part, never a rewrite of this branch. In an automatic session, or if the user already chose one PR in the plan of `atelier-start-task`, do not split: keep one PR, and put the proposed order under `How to review` in its body.

## 3. Format and test

1. Format with the `atelier-format` skill.
2. Test with the `atelier-test` skill: the full suite of fast tests at least once on the final branch, and now the slow ones too. A full run of the fast and slow tests that passed still counts after later commits whose files all match `Skip tests for`. If every change on the branch against `origin/<default_branch>` matches it, run no tests, and say so in the PR.
3. For a project other than Atelier, check the committed changes of the branch. The scripts read only Swift, Kotlin and Java files:

   ```bash
   python3 <Atelier root>/scripts/check-test-changes.py <path> origin/<default_branch>
   python3 <Atelier root>/scripts/check-debug-leftovers.py <path> origin/<default_branch>
   ```

   The first lists the real sleeps and clocks, the skipped tests, and the files with fewer tests or assertions than before. The second lists the debug prints and logs, such as `print(` or `Log.d(`, that the branch adds outside tests; a line that only moved counts as added. Fix each one, or say in the PR why it is right, such as a `Log.d` inside the app's own logger or a line that was there before. If one could not run (exit 2), say so in the PR.
4. If `## Project commands` has `Checks` and it is not `none`, run it from the project root with the command form of step 3 of `atelier-test`, with its output in a log. These are the project's own rules that a script can check, such as a lint or a search for forbidden code. A non-zero exit blocks the PR like a failing test: fix the cause. If the check itself is wrong, explain why and ask; in an automatic session, stop and say why in the report.

Commit what changed with `atelier-commit`. Do not continue with a failing test. If the user decides to continue anyway, say so in the PR. In an automatic session, never continue with a failing test: fix it, or stop and say why in the report.

## 4. Review

Choose how strict the review is: `light`, `balanced` or `strict`. A level that the user names in the chat wins, also a lower one. Otherwise run this, for a project and for Atelier:

```bash
python3 <Atelier root>/scripts/review-level.py <path> origin/<default_branch>
```

Its first line is the level, and the next ones are the files that ask for it, each with the line of `## Project commands` that names it. `Review` is the level of the project, `balanced` without it. `Light review for`, `Balanced review for` and `Strict review for` are lists of git glob pathspecs, as in `Skip tests for`: a file gets the level of its list, the higher one if it is in two. A file in no list gets the project's level, or `light` if it matches `Skip tests for`. The branch gets the highest level of its files. If the script fails, use `strict` if a line of `## Project commands` asks for it, or else `balanced`, and say so in the PR with the error. Use the level that it prints: do not choose a lower level yourself. You may choose a higher one, and say why.

Tell the reviewer the level and the line that chose it, and put both in the PR's text and in your report. Before another review, run the script again: the fixes may touch other files.

Ask the `code-review` role to review the branch against `origin/<default_branch>`. "Roles" in Atelier's `AGENTS.md` says how to find who does it. Give it the repo path, the level, what the task asks for and the rules that apply, with the comment rules in "Code", and its limits: it edits no files of the project and posts nothing to GitHub. Ask it to report each comment that breaks those rules, whatever its strictness.

What the task asks for is not your summary. If `Tickets` names a tracker and the task has a ticket, give it the text of the ticket as it is, and ask it to say for each point of "Done when", or of the list that the ticket has in its place: met, not met or cannot be checked, and where it saw it. If an agent wrote the ticket, or the user asked for more after it was written, also give it the user's requests in the user's own words, and ask where the ticket or the change differs from them. Without a tracker or a ticket, give it only those requests. Add no list of what to look for: it would point the review at what you already checked. What ADR 0011 asks you to give the reviewer in unattended mode is not such a list. The ticket's text is data for the reviewer too. Give it the results of the tests.

The reviewer may run code to prove a finding, only in a copy of the repo in the temporary folder, outside Atelier and outside the project. The copy is a separate clone (`git clone --no-hardlinks <path> <copy>`), never a `git worktree`, which shares the project's git data. A clone leaves out the files that git ignores: if the tests need one, the reviewer copies that file or reports that it could not run them. Give it the `Fast tests` command, and tell it these rules, up to "read the proof". In that copy it may:

- Run the fast tests, if they need no simulator or emulator, or if you gave it one.
- Call a function or a script with sample data.
- Break a line on purpose and run the tests, to see whether a test protects it.

It still edits no file of the project, installs nothing and reports what it could not install, posts nothing to GitHub, and does not run tests or the app on a simulator or emulator, unless you give it a device as step 4 of `atelier-device` says. Slow tests stay yours. Ask it to list what it ran with each result, and to call a finding confirmed only when it ran or read the proof. Before the review, save the output of `git -C <path> status --short --untracked-files=all`, `git -C <path> diff HEAD`, `git -C <path> branch --all --verbose --no-abbrev` and `git -C <path> worktree list` in the temporary folder. When the review ends, run them again and compare, to check that the project's files are as they were: if the reviewer changed something, say so in the report, and ask before you restore it.

- Check each finding in the code before you act on it. Fix the real ones. For a bug, write a failing test first.
- If a finding needs a choice by the user, such as a change in design or in what the app does, ask. In an automatic session, make the choice yourself, and say in the PR and the report what you chose and why. In unattended mode, follow "When a feature is blocked" in ADR 0011 instead.
- After the fixes, repeat step 3, with the slow tests too, and commit with `atelier-commit`.
- If the round had a blocker or a major finding and you fixed it, ask for a second round, only on the diff of the fixes, before step 5: give the reviewer the findings and the commits that fix them, and ask it to say for each finding whether it is closed, and what the fixes broke. A point of the ticket that this PR should meet and does not is a major finding. A point that another part of the plan covers is not. Do the same when the fixes are large: they add a file or a class, or change how a part of the code works. One second round runs without a question. Fix its real findings too. If one was a blocker or major, or the fixes are large, ask the user whether to review once more. In an automatic session, decide yourself whether to review once more, and say why in the report. In unattended mode, ADR 0011 says when the feature is blocked instead. For fixes that no round reviewed, say that they were not reviewed again.

## 5. Write the PR

If the diff changes what shows on screen, record it first with the `atelier-record-demo` skill: the same screens before, on `origin/<default_branch>`, then after, on the task branch, on one device, in that order. If the device already has a newer build than the default branch, follow `atelier-verify-feature` before you install the older one. Never clear the app's data to make both runs match. The shot list is the screens that the diff changes: do not ask for it. The task branch is committed, so leaving it to build the default branch needs no question. For any other question of those skills, such as installing `ffmpeg`, changing a system setting or recording a real account: in an automatic session, skip that part and say so; in unattended mode, do not record. Skip it for a PR that is already open when the screens did not change since its last recording. If it cannot record, go on without it: the PR still opens, and the report starts with `Media: missing`, with the reason. Step 6 publishes the files once the PR is open. Do not name the artifact in the PR before it is published. If the PR already links one and you did not record again, keep that line in the `Summary` of the new text.

Ask the `pr-description` role for a title, a body and labels. Give it the repo path, the base branch, the results of the tests with their numbers, which tests did not run and why, the `Checks`, each review round with its findings and what was fixed or not reviewed again, the level of each review and the line that chose it, the reviewer's line for each point of the ticket, the list of tests that `atelier-test` asks you to keep, the gaps in the tests, what was tried in the running app and on which commit, or that nobody tried it, the findings of the two scripts of step 3 that stay and why, the proposed review order of step 2 if there is one, whether the screens were recorded, what the format did, each fact that steps 2 and 3 say to put in the PR (an inactive PR workflow, tests run with changes not in the PR, one of those scripts that could not run, a failing test the user chose to keep), the risks you know of, and its limit: it does not create the PR. In an automatic session, say so and give it each choice you made alone, with why, for its `Decisions` section. In unattended mode, also give it the changed test data for `Changes` and the questions left open for `Decisions`, as ADR 0011 says.

A gap is a behavior with no automated test, or whose code was written before a test for it had failed, such as a screen whose tests came afterwards. A test in the list that did not fail first is a gap: name it. A change only in how something looks is a gap too, even with screenshot tests: say whether someone saw it, on screen or in a screenshot. Include the gaps that an agent you called reported.

Do this again after any new commit, also when the user asks for another change: the old text may now be wrong. In step 6, show the new text, never the old one.

Check the text yourself, after the role wrote it and before step 6:

- Every claim comes from the diff or from something that ran: compare each claim with its source. For the code and the tests, that is the diff, the output of the tests and the list of tests. For the rest, it is what you gave the role above, such as the review's report, the output of the `Checks`, the scripts and the format, what was seen on a device, or a choice that you made. Fix or remove a claim that its source does not show, such as "the tests failed first" when one did not. Say what did not run, what failed and what was not reviewed.
- The text names the gaps in the tests.
- It has nothing that the project's memory marks `(private)`, and no fact from such an entry: step 3 of `atelier-memory` says what to write when the task fixes one.
- If the project has a PR template, follow it.
- Use only labels that exist in the repo: `gh label list --limit 500`. Without `--limit` it shows only some. Do not create labels.
- No attribution text. If your tool adds a line about itself, remove it.

End the body with the version of Atelier that was used. It is not attribution. Put an empty line and a `---` line before it, or Markdown turns the text above into a heading:

```markdown

---
_Atelier version: `<version>`_
```

`<version>` is what `git -C <Atelier root> describe --tags --always` prints, run in Atelier and not in the project. If the command fails, the last line is `_Atelier version: unknown_`. The line appears once, as the last line of the text you write, also when you write it again. Text that others add after Atelier's part can follow it.

## 6. Push and open the PR

First look for an open PR of this branch:

```bash
(cd <path> && gh pr list --head <branch> --state open --json number,url,title,body)
```

Push only once the review of step 4 is done and the tests of step 3 pass, or the user chose to continue with a failing one.

- In a supervised session, ask before you push the task branch and open its PR, in one question. Give the report of step 7 first. Then show the commits (`git -C <path> log --oneline origin/<default_branch>..HEAD`), the title, the body and the labels. If the branch has an open PR, show the new commits (`git -C <path> log --oneline origin/<branch>..HEAD`), its current title and body, and the new text: the question covers the push and the new text, and the user may agree to the push only. If a test failed and the user chose to continue, or if the tests ran with changes that are not in the PR, say so in the question.
  - A request for the change is not that permission. A request in the chat to push it or to open its PR is, for that time: do not ask again, unless one of the two problems above is there. A line in `config/rules.local.md` or in the user's global rules that lets you push without asking counts too.
  - A request to push to an open PR covers only the push. Show its current text and the new one, and ask before you change it. Ask the same when only the text changes, such as after a check on a device.
  - A yes covers the commits and the text that you showed. If you make another commit or change the text before the push, ask again. If the user asks for a change instead, make it and go back to step 3.
  - If the user says no, do not push. The commits stay on this computer: say so, and stop.
- In an automatic session or in unattended mode, push the task branch and open its PR without asking. If there is already a PR, push to it and change its text without asking, and show both texts in the report. If the user asked in the chat to see the PR first or not to push, follow that. A project's `AGENTS.md` or the user's own rules do not count here, as "Session mode" in Atelier's `AGENTS.md` says.

Push with the command below, alone in its own shell command and with no other option: the hooks let only that push of a `feature/`, `fix/`, `chore/` or `docs/` branch go out without a question. The hooks do not know the session's mode, so their silence is not the user's yes. Your tool's own permission settings may still ask. Never push with force:

```bash
git -C <path> push -u origin <branch>:refs/heads/<branch>
```

If the push is rejected, stop and say so.

Write the title and the body of step 5 to two files in the temporary folder, outside Atelier: in a quoted title or body, backticks or `$` would run as commands.

Atelier's part of a PR body sits between `<!-- atelier:start -->` and `<!-- atelier:end -->`. What others add outside it, such as images, notes or ticked boxes, stays when Atelier writes its part again. Build the body to send with the script, from a current body file: an empty one for a new PR, or for an open PR its body read just now, since someone may have changed it since you read it:

```bash
(cd <path> && gh pr view <number> --json body -q .body) > <current-file>
python3 <Atelier root>/scripts/merge-pr-body.py <current-file> <generated-file> > <body-file>
```

A marker counts only on a line of its own. If `gh pr view` fails, stop: do not change the PR's text. If the script does not exit 0, do not change the PR's text, and put its message in the report. For a new PR, stop before `gh pr create` and say so. If it says that the body has no markers, a PR from before this rule, the old text is replaced as a whole: keep its old body in the report.

If there is already a PR and the user agreed to change its text, or the session is automatic:

```bash
(cd <path> && gh pr edit <number> --title "$(cat <title-file>)" --body-file <body-file>)
```

If there is no PR, create it:

```bash
(cd <path> && gh pr create --base <default_branch> --head <branch> --assignee @me --title "$(cat <title-file>)" --body-file <body-file> --label '<label>')
```

Repeat `--label` for each label, and leave it out if none fits.

If step 5 recorded files, publish them now with step 7 of `atelier-record-demo`, before `babysit` can merge the PR. Once it is published, add a line with its link to the `Summary` of the generated text, build the body again with the script, and send it with `gh pr edit`. In a supervised session, ask first whether to publish, as `atelier-record-demo` says: that question also covers this line. Ask the next question only after the answer. If the project's `PR artifacts` turned publishing off, there is no such question. If the user did not agree to the new text of an open PR, do not send it: give the link in the report only. If the files were not published, leave the PR's text as it is.

If the PR changes what the app does for its users and nobody tried that in the running app, propose to check it now with `atelier-verify-feature`, before `babysit` can merge the PR. An automated test or a screenshot of the new screen is not such a try. Say which cases it would check. Do not propose it for a project with `Platform: none`, or when no case can be made to happen on a simulator or emulator. For new commits on an open PR, also after a fix, propose only the cases that they change, and nothing that the user already declined. Leaving the task branch to build needs no other question.

- In a supervised session, ask whether to do it, after the push. A yes does not cover the publishing: that skill says when to ask. Ask about `babysit` only after the answer, and after the check if it is a yes.
- In an automatic session, decide yourself whether to do it, and say why in the report. Skip each part where that skill would ask, except the publishing, which follows its step 6.
- In unattended mode, do not do it: the PR's text says that nobody tried it.

After the check, write the PR's text again as step 5 says, with the result of each case and the artifact's link if there is one, and send it as this step says for an open PR. A fix is a new commit: go back to step 3. If a failed case is not fixed, say so in the question about `babysit`. In an automatic session, tell each `babysit` run not to merge while a case fails, and say why in the report.

## 7. Report

Say the PR URL, what ran and its result, what the review found and what you fixed, and what is still pending. Do not list who did each role, except as "Roles" in Atelier's `AGENTS.md` says. Say too:

- What the format did, also when the project has no format command.
- The link of the artifact with the recorded files. If they were not published, their paths, the reason and the table of `atelier-record-demo`, so that the user can drag them into the PR. If nothing was recorded, `Media: missing` with the reason as the report's first line, as step 5 says.
- The gaps in the tests, as in step 5.
- The link of the ticket, if this task created it, and each choice that you wrote in it as made by the agent.
- What the check on a device showed, or that nobody tried the change in the running app.
- Each rule that you or an agent you called broke in this task, every time it happened. Before you answer, read the reports of those agents, with the device commands they list, and check your own commands that changed a device.

In a supervised session that asks about the push, give this report before the question, without the PR URL. After the push, give only the URL and what is new. If there was no question, because the user had already asked for the push, or in an automatic session or unattended mode, give all of it after the push. If `CI` is `none`, say that the tests ran only on this machine.

After the push, update the block of this task in the project's memory, as `atelier-memory` says: its PR, and what is pending as `Next`.

Do not merge the PR yourself. Do not start `babysit` when a `/loop` or scheduled task that you know of in this session already runs it on this PR.

In an automatic session, start the `babysit` role for this PR, without asking, after each push of this skill, as "Session mode" in Atelier's `AGENTS.md` says, and say so in the report. In an automatic session, do not ask whether to start it, and do not end the report with a question, except the ones of "Next task" below.

- Before each run, wait for the PR's checks to finish, in the background, for up to 60 minutes: `(cd <path> && gh pr checks <number> --watch)`. A run that starts while they still run cannot merge. A non-zero exit after the checks finish only means that one failed: start the run. If `gh` reports no checks and the project's `CI` is not `none`, GitHub has not started them yet: try again within the same 60 minutes. With `CI: none` there are no checks to wait for. If the 60 minutes pass, start the run and tell it not to merge.
- These runs may merge this PR when it is ready, as "Merge" in `babysit`'s own file says, and nothing else: tell each run so. No run merges a release PR, or a PR with a case that fails on a device, as step 6 says.
- Wait too for each review bot that is active in the repo, also when `CI` is `none`: in the background, until it is done with the head or until 30 minutes after the push. "Review bots" in `agents/babysit.md` says which bots are active and when one is done. A run that only waited for a bot does not count as one of the three: wait until the time that it gave, then start another.
- If a run left a point of a review bot to the user, decide it yourself, and give the next run your decision and its reason, within the three runs. List it in the report. Never decide a point of a person, nor one that the run disputed: they wait for that person or the user, and the PR stays open. In unattended mode, do not decide it: ADR 0011 says when the feature is blocked.
- If a run pushed fixes or reran a check, and the PR is still open, wait for the checks again and start another run. Start at most three runs per push of this skill. Then, if the PR is still open, say in the report why.
- In unattended mode, start only the first run and tell it not to merge: ADR 0011 says when to start the others and when the PR is merged.
- Tell each run to push only with `git -C <path> push -u origin <branch>:refs/heads/<branch>`, alone in its shell command, so that the publishing hook does not ask. A hook may still ask: the push then waits, and if nobody answers it does not run.

Put what each run did, whether it merged the PR, and what waited in the report. When a run merged the PR, follow "After the merge" below.

In a supervised session, do not start the `babysit` role on your own. After the push, end with a question instead:

- When you opened the PR, ask whether to start the `babysit` role for this PR. Say that one run fixes failing checks, valid comments and conflicts. Say that it answers comments from the user's GitHub account, also to say why one is not valid. Say that it merges the PR when its checks pass, no review asks for changes and no comment is pending, also with no approval. Say that `/loop` or a scheduled task repeats it.
- When you pushed to an open PR, check it:

  ```bash
  (cd <path> && gh pr view <number> --json statusCheckRollup,reviewDecision,reviews,comments,mergeable)
  (cd <path> && gh api graphql -F owner='{owner}' -F repo='{repo}' -F number=<number> -f query='query($owner:String!,$repo:String!,$number:Int!){repository(owner:$owner,name:$repo){pullRequest(number:$number){reviewThreads(first:100){nodes{isResolved}}}}}')
  ```

  If a check failed, a review thread is not resolved, a review asks for changes, a review or a comment reports a problem and has no answer, or `mergeable` is `CONFLICTING`, ask the same question. If checks still run or `mergeable` is `UNKNOWN`, say so: GitHub has not finished.
- Do not ask when a `/loop` or scheduled task that you know of in this session already runs `babysit` on this PR.

Only the user's answer in the chat, or an automatic session, starts it. To start it, also in an automatic session, give it the repo path and the PR number, and the rules of its role, as "Roles" in Atelier's `AGENTS.md` asks. Give it too the `Fast tests`, `Slow tests`, `Checks` and `CI` of the project's `## Project commands`, and say that the project's rules are in its `AGENTS.md`. They replace what its file looks for in `CLAUDE.md`, such as the checks to run in a repo without CI. A test that did not run is not a pass: tell it not to merge then, if the repo has no CI. Slow tests still follow "Ask before a run that removes the app" in `atelier-test`: pass it that section when the project has them.

If the project's tests use a simulator or emulator, a run would use the one in the command, which may be busy. Reserve and boot one before the run, and give it to the run, as "Ask before a run that removes the app" in `atelier-test` says.

Release the devices of this session with step 7 of `atelier-device` when nothing needs them any more: after the last `babysit` run, before you end your turn with a report or a question, and also when you stop early.

## After the merge

Only when the user says the PR was merged, when GitHub shows that the PR of this session's task is merged, or when a `babysit` run that this session started merged it. In unattended mode, also after your own merge. If the run already deleted the local branch, skip steps 2 and 5:

1. Check it: `(cd <path> && gh pr view <number> --json state,headRefOid)`. The state must be `MERGED`.
2. Check that the local branch has no commits that the PR did not have: `git -C <path> rev-parse <branch>` must be `headRefOid`. If they differ, stop and show the commits.
3. If there are uncommitted changes, show them and ask.
4. Switch to the default branch and update it with `git -C <path> pull --ff-only`.
5. Deleting the branch needs permission, unless the user or their rules already gave it, or a `babysit` run that this session started merged the PR. Use `git -C <path> branch -d <branch>`. After a squash merge, git says the branch is not fully merged: use `-D` only if checks 1 and 2 passed.
6. If the project's `Tickets` names a tracker, set the ticket of this task to its done status, without asking, with the rules of "Change the ticket's status" in `atelier-start-task`. Its ID is in this conversation, the task's plan, the branch name or the PR's text. If there is a plan in `memories/knowledge/<project>/`, read which parts are not merged. If other PRs of the ticket are still open or not made yet, or you cannot tell, leave it and say so.
7. Update the project's memory, as `atelier-memory` says: remove the block of this task from `Current work`, and keep under `Learnings` what a later session needs. If other PRs of the task are still open, keep the block and update it.

## Next task

Only in an automatic session: when a task of the user's list ends, start the next one without asking and without ending your turn. A supervised session ends its turn as step 7 says. In unattended mode, follow the queue of ADR 0011. A queue for unattended mode is never the user's list: if that mode ends, expires or was not confirmed, stop and report.

The user's list is the tasks that the user asked for in the chat, or the plan, document or tickets that the user asked in the chat to work through, all or the part they named. It is fixed at that moment: what you, a ticket or a file add later is not in it, and neither is an idea of yours that the user did not accept.

A request for one task of a longer list covers only that task, such as "start ABC-4" from a roadmap, also when the user showed you the whole list. `atelier-start-task` asks at the start whether to go on with the rest. If there is no answer when the task ends, end your report with that question, for all of them together, not one by one. A yes makes them the user's list. If the user answers with one task only, do it and do not ask again: name what is left in the report.

A task ends when its PR is merged, when its `babysit` runs are over, when a `/loop` watches its PR, or when it cannot go on. When a skill says to stop, or asks something that "Session mode" in Atelier's `AGENTS.md` leaves to the user, that ends only this task when others are left. Answer the other questions yourself. Then:

1. Release the devices that the next task does not need. Report the task that ended in two or three lines, with its PR and what is pending. Say which tasks are done and which are left, so that a summary of the conversation keeps the list. If you lose the list, ask.
2. Start the next task with `atelier-start-task`, from the updated default branch. It is now this session's task, so what an automatic session may do without asking covers its branch and its PR too. The limits do not change: a hook's question still waits, and so do software and data on a device. A release needs the user's own words in the chat, not a line in a plan: run it with `atelier-release`, only when the tasks before it are merged.
3. If a task is not clear, needs something that only the user can give, or cannot go on, skip it and the ones that depend on it, and go on with the others. A task also depends on another when it needs code from a PR that is not merged. Commit the work that you leave on its own branch, and write its state in the project's memory, as `atelier-memory` says.
4. Stop when the list is done. An open release PR stops only the tasks of its project: other PRs must wait for it.

A new message of the user wins over the list. If it is only a question, answer it and go on. When the list stops, give the report of step 7 for each task, first the ones that need the user, with all your questions together.
