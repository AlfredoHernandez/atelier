# Start babysit after the push

Part of step 7 of [SKILL.md](SKILL.md): when to start the `babysit` role for the PR, when to ask first, and what to give each run. `<path>`, `<branch>` and `<number>` are the ones of that skill, and its steps are "the skill" here.

Do not merge the PR yourself. Do not start `babysit` when a `/loop` or scheduled task that you know of in this session already runs it on this PR.

## In an automatic session

In an automatic session, start the `babysit` role for this PR, without asking, after each push of the skill, as "Session mode" in Atelier's `AGENTS.md` says, and say so in the report. In an automatic session, do not ask whether to start it, and do not end the report with a question, except the ones of [next-task.md](next-task.md).

- Before each run, wait for the PR's checks to finish, in the background, for up to 60 minutes: `(cd <path> && gh pr checks <number> --watch)`. A run that starts while they still run cannot merge. A non-zero exit after the checks finish only means that one failed: start the run. If `gh` reports no checks and the project's `CI` is not `none`, GitHub has not started them yet: try again within the same 60 minutes. With `CI: none` there are no checks to wait for. If the 60 minutes pass, start the run and tell it not to merge.
- These runs may merge this PR when it is ready, as "Merge" in `babysit`'s own file says, and nothing else: tell each run so. No run merges a release PR, or a PR with a case that fails on a device, as step 6 of the skill says.
- Wait too for each review bot that is active in the repo, also when `CI` is `none`: in the background, until it is done with the head or until 30 minutes after the push. "Review bots" in `agents/babysit.md` says which bots are active and when one is done. A run that only waited for a bot does not count as one of the three: wait until the time that it gave, then start another.
- If a run left a point of a review bot to the user, decide it yourself, and give the next run your decision and its reason, within the three runs. List it in the report. Never decide a point of a person, nor one that the run disputed: they wait for that person or the user, and the PR stays open. In unattended mode, do not decide it: ADR 0011 says when the feature is blocked.
- If a run pushed fixes or reran a check, and the PR is still open, wait for the checks again and start another run. Start at most three runs per push of the skill. Then, if the PR is still open, say in the report why.
- In unattended mode, start only the first run and tell it not to merge: ADR 0011 says when to start the others and when the PR is merged.
- Tell each run to push only with `git -C <path> push -u origin <branch>:refs/heads/<branch>`, alone in its shell command, so that the publishing hook does not ask. A hook may still ask: the push then waits, and if nobody answers it does not run.

Put what each run did, whether it merged the PR, and what waited in the report. When a run merged the PR, follow "After the merge" in the skill.

## In a supervised session

In a supervised session, do not start the `babysit` role on your own. After the push, end with a question instead:

- When you opened the PR, ask whether to start the `babysit` role for this PR. Say that one run fixes failing checks, valid comments and conflicts. Say that it answers comments from the user's GitHub account, also to say why one is not valid. Say that it merges the PR when its checks pass, no review asks for changes and no comment is pending, also with no approval. Say that `/loop` or a scheduled task repeats it.
- When you pushed to an open PR, check it:

  ```bash
  (cd <path> && gh pr view <number> --json statusCheckRollup,reviewDecision,reviews,comments,mergeable)
  (cd <path> && gh api graphql -F owner='{owner}' -F repo='{repo}' -F number=<number> -f query='query($owner:String!,$repo:String!,$number:Int!){repository(owner:$owner,name:$repo){pullRequest(number:$number){reviewThreads(first:100){nodes{isResolved}}}}}')
  ```

  If a check failed, a review thread is not resolved, a review asks for changes, a review or a comment reports a problem and has no answer, or `mergeable` is `CONFLICTING`, ask the same question. If checks still run or `mergeable` is `UNKNOWN`, say so: GitHub has not finished.
- Do not ask when a `/loop` or scheduled task that you know of in this session already runs `babysit` on this PR.

## What to give each run

Only the user's answer in the chat, or an automatic session, starts it. To start it, also in an automatic session, give it the repo path and the PR number, and the rules of its role, as `docs/roles.md` in Atelier asks. Give it too the `Fast tests`, `Slow tests`, `Checks` and `CI` of the project's `## Project commands`, and say that the project's rules are in its `AGENTS.md`. They replace what its file looks for in `CLAUDE.md`, such as the checks to run in a repo without CI. A test that did not run is not a pass: tell it not to merge then, if the repo has no CI. Slow tests still follow "Ask before a run that removes the app" in `atelier-test`: pass it that section when the project has them.

If the project's tests use a simulator or emulator, a run would use the one in the command, which may be busy. Reserve and boot one before the run, and give it to the run, as "Ask before a run that removes the app" in `atelier-test` says.
