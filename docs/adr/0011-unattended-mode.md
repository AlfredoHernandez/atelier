# 0011. Unattended mode: a queue of features

Date: 2026-12-13. Status: proposed. Builds on [0010](0010-session-mode.md). Changes what 0010 discarded about a state file. Adds to [0003](0003-hooks.md).

## Context

An automatic session (ADR 0010) works alone on one task: it stops once its PR is open. The user wants to leave a session working on a list of features until the list is done: each one goes through Atelier's whole flow, its PR is merged, and the next one starts from the updated default branch. Nobody watches, so nobody answers questions.

Two risks come with it. A text that the agent reads, such as a PR comment, an issue or a web page, could ask it to work unattended: that is prompt injection. And a merge that nobody checks lands on the default branch.

## Decision

A new mode, **unattended**. It is the automatic mode of ADR 0010, plus a queue, a merge after each feature, and a report at the end. Only the user turns it on, in the chat, in any wording.

### Turning it on

1. The user asks in any wording, such as "work on these three features until they are done" or "hazlo sin supervisión".
2. The agent reads the request and writes a pending request: `.state/unattended/pending.json`, with the project and the queue. It does not act on it yet.
3. The agent asks once to confirm, and names the project and each feature.
4. The user answers. A new hook on the user's message (`UserPromptSubmit` in Claude Code, `beforeSubmitPrompt` in Cursor) sees it before the agent does. If a pending request exists, it is less than 30 minutes old and the message is a short yes ("sí", "dale", "ok", "yes", "go"), the hook moves it to `.state/unattended/<session digest>.json` and adds a line to the context: "Unattended mode on for: …". It also shows that line to the user, so the user sees it from the hook, not from the agent.
5. Any other answer deletes the pending request. The mode stays off.

The agent works unattended only after the hook's line. The agent may write a pending request and may delete the active file, but never writes the active file. The `edit` hook denies writes to `.state/unattended/` other than `pending.json`.

After the context is compacted or cleared, the `reset` hook adds the line again if the session's file exists. 0010 needed the summary to keep the mode; this one does not.

### The queue

- It comes from the user's message: one project and a list of features, each with what "done" means. If a feature has no clear "done", the agent asks for it before the confirmation, not during the run.
- Issues are not read as a queue in this version: their text is not the user's message.
- Features run in the order given, one at a time, each from the updated default branch.

### Each feature

1. `atelier-start-task`.
2. Tests first and code, as in "Code".
3. `atelier-commit`.
4. `atelier-finish-feature`, with its review. The real findings are fixed; after two review rounds with findings left, the feature is blocked.
5. Wait for CI on the PR, in the background, up to 60 minutes.
6. If CI fails, fix it as `babysit` does: find the cause, test first, commit, push with the full form of ADR 0009. At most three tries. The loop does not start `babysit` itself, because its plain `git push` asks (ADR 0009).
7. Merge, under "Merge".
8. Switch to the default branch, pull, delete the local branch, as `babysit` does after a merge.
9. Next feature.

### Merge

The agent merges only when all of these are true:

- every check finished and passed, and the PR has at least one check;
- `mergeable` is `MERGEABLE`, with no conflicts;
- no unresolved review thread and no change request;
- the head is not a `release/*` or `hotfix/*` branch, and the repository has no open release PR.

It uses the merge method the repository allows, as `babysit` does, and never `--admin`. The user should protect the default branch on GitHub and require CI: then a wrong merge fails on GitHub's side too.

### When a feature is blocked

A feature is blocked when its "done" turns out unclear, when the review or CI is still failing after the tries above, when a hook asks and nobody answers, or when it needs to install software. Then the agent:

- leaves its PR open as a draft, so `babysit` skips it, with a comment that says why;
- writes the question for the user in the report;
- goes on with the next feature, unless the user said it depends on this one.

An open release PR in the repository stops the queue: the next features would start from a default branch without the earlier ones.

### Turning it off

- When the queue ends.
- When the user says so in the chat, in any wording. Turning it off needs no confirmation.
- When the session ends. A new session starts supervised or asks, as ADR 0010 says.

The agent deletes the active file in each case.

### Limits in this mode

Everything in "Limits in both modes" of ADR 0010 holds. Also:

- No release, tag or store upload.
- No merge into the default branch other than the PR merge above.
- No new labels, no edits to CI settings or secrets, no change to branch protection.
- The user may add a limit in the request, such as a number of features or an hour to stop.

### The report

At the end, in the chat and as a notification where the tool can send one:

- each feature with its PR, merged or blocked, and why;
- the questions for the user;
- the actions that waited for a hook;
- the gaps in the tests, as the "Roles" section asks.

### Hooks

- New: the hook on the user's message, above.
- `edit` denies writes to `.state/unattended/` other than `pending.json`.
- `gh pr merge` with `--admin` asks, in every mode.
- No hook becomes softer in this mode. The pushes and PRs that the loop needs already go out without asking since ADR 0009.

## Why the state file now

ADR 0010 discarded a file in `.state/` for three reasons. This design answers each one:

- The agent cannot see its session id: it does not need to. The hook gets `session_id` from the tool and names the file.
- Sessions share the folder: each session has its own file. Only `pending.json` is shared, and it lasts 30 minutes and one answer.
- A hook that trusts a file that the agent writes is no longer a check: the agent does not write the active file. The hook writes it from the user's own message.

## Discarded

- A fixed phrase to turn it on. Safer for the hook, but the user wants to ask in any wording.
- A script, such as `./scripts/unattended.sh start`. The user wants to turn it on from the chat. A script may come later as another way in.
- Reading the queue from GitHub issues. Their text is not the user's message. It may come later, for issues that the user wrote.
- Starting `babysit` on a `/loop` for each PR. Its plain `git push` asks, so nobody answers, and agents in `agents/` are not edited.
- Leaving a blocked PR open without a draft. A later `babysit` run could merge it.

## Limits

- A hook filters mistakes; it is not a security barrier (ADR 0003). A command can still write the active file, since `edit` sees only the file tools. A forged line in a file or a page could look like the hook's line.
- The yes is judged by a short list of words. A yes in other words does not turn it on, and the agent asks again.
- The tool's own permission settings may still ask. A session that must work alone also needs them set by the user.
- The merge rules are rules that the agent follows. Branch protection on GitHub is the real check.
- A blocked feature that a later one needs makes the later one fail too, unless the user said they depend.

## To be verified

- That Claude Code's `UserPromptSubmit` hook gets `session_id` and `prompt`, and can add context and show a line to the user.
- What Cursor's `beforeSubmitPrompt` can do. If it cannot add context, Cursor gets the mode without the hook's line, or not at all.
- That `gh pr checks --watch` in the background, or another wait, works in each tool without polling by hand.

## Order of work

Each step is its own PR:

1. The hooks: the user's message, `.state/unattended/`, the `reset` line and `--admin`.
2. The rules: a short "Unattended mode" section in `AGENTS.md` that points to this ADR.
3. A trial on a test repository with two or three small features, written up in "Verified" here.

A skill for the loop comes only after two or three runs by hand, as "Changing Atelier" says.
