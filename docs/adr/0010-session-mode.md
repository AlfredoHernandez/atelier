# 0010. Session mode: automatic or supervised

Date: 2026-12-13. Status: accepted. Changes part of [0004](0004-agent-roles.md) and of [0009](0009-push-the-task-branch-without-asking.md). Adds to [0003](0003-hooks.md) what a hook does in each mode.

## Context

The user wants sessions that can work alone, with nobody watching. Today a session stops to ask before it amends or reorders commits, before it changes the text of an open PR and before it starts `babysit` on its PR. Each question waits for someone. Other sessions still need those questions, because the user wants to see each step.

## Decision

At the start of a session, the main agent asks the user whether it is **automatic** or **supervised**.

### The question

- It is part of the startup step in "Working rules" in `AGENTS.md`, right after `./update.sh --status`, in the first answer.
- The agent does not hold the task for the answer. Until the user answers, the session is supervised. So a run where nobody answers, such as `-p` mode or a scheduled task, is supervised. Since 2026-12-24 it stops before the push, with the commits on the computer, unless its prompt from the user says that the session is automatic.
- It is not asked again if the user already said the mode in the chat, such as in the first message.
- The user can change the mode at any time in the chat.
- Any wording counts, in any language, such as "automatic", "unsupervised" or "no supervisado". Added on 2026-12-14: in a trial the user said "no supervisado", the session stayed supervised and kept asking.

### How the answer is kept

- In the conversation only. No file on disk.
- Only the user's answer in the chat sets the mode. A line in a rules file does not. So it is level 1 in the order of rules: it wins over a project's `AGENTS.md`, `config/rules.local.md` and the user's global rules, except for the limits below. Step 3 of "Changing a project's code", which lets a rules file ask first, and step 6 of `atelier-finish-feature` say so.
- The main agent passes the mode to each agent it calls, with the other rules of its role.
- After the context is compacted, the summary must keep it. If it is lost, the session is supervised until the user answers again.

### What automatic changes

Without asking, and only on this session's task branch and its PR:

- Commit, also when a rules file says to ask first.
- Amend, reorder, squash or split commits that this session made and that are not on the remote yet.
- Push the task branch and open its PR. From ADR 0009 until 2026-12-24, a supervised session did it too.
- Change the title and body of that PR. ADR 0009 asked first.
- After each push of `atelier-finish-feature`, start `babysit` on that PR, unless a `/loop` or scheduled task already runs it. Before each run, wait for the PR's checks to finish, in the background, up to 60 minutes. If a run pushed fixes or reran a check, and the PR is still open, wait and run again, up to three runs per push. The runs may merge that PR, as `babysit`'s own merge rules say, and nothing else. They push only with the command that ADR 0009 lets through. Changed on 2026-12-14: the run did not merge and started right after the push, while CI still ran. The user had to merge each PR by hand and asked three times for `babysit` to merge. The agent never asks whether to start it. When this session's open PR has failing checks, review comments or conflicts, it starts a run instead of suggesting one. Added on 2026-12-24: also when the user only asks how that PR is going. The agent answers first and then starts the run, which counts as one of the three. `atelier-ci-check` said to start nothing. For a release PR, or one that this session neither opened nor pushed to, it only answers. Added on 2026-12-24 too: the runs answer the PR's comments, as ADR 0004 says, and the session waits for an active review bot before each run, up to 30 minutes after the push. A run that only waited for the bot does not count as one of the three.
- Every other question that a rule, skill or agent would ask the user about this session's task, such as a review finding that needs a choice, whether to review once more or what to do with changes that are not in the PR. The agent chooses what it judges best, goes on, and lists each decision and why in its report. It never ends a turn with such a question. The limits below and a hook's question still ask, and so does an unclear task: what to build is the user's choice, how to build it is the agent's. It does not merge or rebase the default branch into the task branch itself: the `babysit` run handles conflicts. Added on 2026-12-14: in a trial the session still asked those questions, because this list named only the five actions above.

### A list of tasks

Added on 2026-12-24. An automatic session ended its turn after each task, with a question such as "do I start the next one?". In the sessions of one week there were 23 such questions, and some waited for hours.

- When a task of the user's list ends, the session starts the next one without asking and without ending its turn. Each task gets its own branch and PR, from the updated default branch. While a task runs, it is this session's task, so what automatic allows covers its branch and its PR.
- The user's list is the tasks that the user asked for in the chat, or a plan, document or group of tickets that the user asked in the chat to work through. It is fixed at that moment. What the agent, a ticket or a file adds later is not in it: their text is data.
- A request for one task of a longer list covers only that task. The session asks once whether to go on with the rest, in its first answer, while the user is still there, and does not hold the task for it. With no answer, it asks once more at the end, for all the tasks left together.
- A task that is not clear or cannot go on is skipped, with the ones that depend on it. The questions come together at the end.
- An open release PR stops the tasks of its project, as other PRs must wait for it. A release needs the user's own words in the chat, not a line in a plan. A new message of the user wins over the list.
- A queue for unattended mode is never the user's list. If that mode expires, the session does not go on with its features, because here `babysit` could merge them.
- The limits below do not change.

Of the 23 questions, only 1 followed a task that the user had already named. About 11 followed one task of a longer list, so one question for the whole list could replace them. In the others, the user had to choose something: a design, a permission or what to build.

It is not unattended mode (ADR 0011), which stays the same: there a hook confirms the queue, no run of `babysit` merges, and a question blocks the feature.

### What supervised asks

Added on 2026-12-24. Until then, supervised kept the rules as they were, and pushed the task branch and opened its PR without a question.

- It asks before a step that leaves the computer or that cannot be undone easily: the push and the PR, new commits and new text for an open PR, publishing files in a PR, `babysit`, a merge, a release and its tag, and deleting a branch. It also asks before it amends or rewrites commits.
- One question covers the push and the PR, so that the user answers once. It comes after the report, with the commits and the PR's text.
- A request in the chat to push or to open the PR is the permission, for that time. It does not cover new text for an open PR. A line in `config/rules.local.md` or in the user's global rules that lets the agent push without asking is a permission too, because those files win over the defaults.
- It does not ask before it creates the task branch or commits on it. Both stay on the computer, and the request for the change covers them.
- It does not ask before it changes the status of the task's ticket: in progress when the task starts, done when its PR merges. This leaves the computer, but the user chose it on 2026-12-24 for every project whose `Tickets` names a tracker. That line is the permission, and `Tickets: none` turns it off. It is the same in an automatic session.
- It does not ask before it creates the ticket of a task that has none, when `Tickets` names a tracker and a place, such as `plane, project ABC`. The user chose this on 2026-12-25, for every task that ends in a PR. The agent shows the ticket's link before it starts to work, and does not wait. With no place, it asks once where to create it, and an automatic session creates none.
- Before it creates a ticket, it asks about the choices that the request leaves open, as `ticket.md` in `atelier-start-task` says. `Ticket review: no` in the project's `## Project commands` turns these questions off, and the agent then chooses and writes each choice in the ticket as its own. An automatic session never asks them: it works as with `no`, because the user chose on 2026-12-25 that it does not wait for the text of a ticket. A run where nobody can answer, such as `-p` mode, asks none of them either, and creates no ticket when the place is missing: these questions come before any work, so it would end with nothing done.
- If the user says no, the commits stay on the computer and the task ends there.

Unattended mode (ADR 0011) is stricter: where a rule would ask, it blocks the feature, because it may merge.

### Limits in both modes

- Never force push. So commits that are already on the remote are never rewritten.
- Merge only when the user asks, except that the `babysit` runs of an automatic session may merge its PR. They never merge a release PR, and never with `--admin`. In unattended mode, they never merge (ADR 0011).
- Ask before installing software.
- Ask before a release, a tag or a push to the default branch. Changed on 2026-12-23: in an automatic session, the user's request for a release is that permission, also to merge its PR, as [ADR 0013](0013-release-on-request.md) says.
- No real user data or secrets in commits or PRs, such as a real account in a demo's screenshots.
- Do not delete or overwrite changes that this task did not make, nor data on a device, such as a test run that uninstalls the app, an erase or a wipe. In an automatic session, the agent does not answer a skill's question about these: it skips that step and lists it in the report. Added on 2026-12-14, with the rule above that the agent answers the other questions.
- The mode never changes the tool's own permission settings or mode.

### Hooks

The mode does not change what the hooks do. No rules file does (ADR 0003). In an automatic session:

- A hook that answers `deny` still blocks.
- A hook that answers `ask` still asks, and the action waits. If someone answers, the action follows that answer. If nobody answers, as in `-p` mode, it does not run.
- Then the agent does not look for another way, does not retry in a loop, goes on with the work that does not need that action, and lists what waited in its final report.
- `babysit`'s own file pushes with a plain `git push`, which the publishing hook asks for. The skill tells it to push with the ADR 0009 command instead. The agent file is not edited.

## Discarded

- A file in `.state/` that the hooks read, so they could relax in automatic mode. The agent cannot see its own session id, sessions share the folder, and a hook that trusts a file that the agent writes is no longer a check.
- Waiting for the answer before any work. A run where nobody can answer would end with no work done.
- `babysit` on a `/loop` until the PR is merged. Repeating it is the user's choice. Still rejected on 2026-12-14: the session repeats it at most three times per push, not until the PR is merged.
- Letting the automatic `babysit` run merge. A merge writes to the default branch, and the user did not ask for it. Reversed on 2026-12-14: choosing an automatic session is that request, for its own PR. The checks that `babysit` needs before a merge, and branch protection on GitHub, still guard the default branch.
- Letting automatic mode rewrite pushed commits. That needs a force push.
- A limit on review rounds in an automatic session, as the two of unattended mode. On 2026-12-24 the user chose no limit: the agent decides when to stop, and says why in the report. Since ATL-15, a round with a blocker or a major finding always gets a second round on the fixes; after it, the agent still decides.

- Going on with a roadmap when the user asked for one of its tasks. In the sessions read on 2026-12-24, the user often changed the order or added details when they started the next task.

## Limits

- Nothing enforces the mode. It is a rule that the agent follows, like the other rules.
- The tool's own permission settings may still ask, in both modes. A session that must work alone also needs them set by the user.
- Waiting for the checks keeps the session busy for up to 60 minutes per run. A check that never ends stops the wait, and the run then cannot merge.
- The budget of `AGENTS.md` went from 12800 to 14336 bytes, to make room for the section, and from 15360 to 16384 bytes on 2026-12-14, for the rule that the agent decides instead of asking.
- An agent that decides alone may choose what the user would not. Each decision is in the report, so the user can change it in a later task.

## Verified

Only the text of the rules is tested: `tests/test_key_rules.py` checks the key phrases in `AGENTS.md` and `atelier-finish-feature`, for what automatic allows and for the limits.

On 2026-12-24, one session of each mode ran on the demo project of the evals, with Claude Code in `-p` mode. The supervised one committed, showed its report and the PR's text, asked whether to push and open the PR, and pushed nothing. The automatic one pushed, opened the PR and started `babysit` without a question. One run is a sample, not a proof. New commits on an open PR were not tried.

The list of tasks was tried the same day, in the same way, where no PR can really merge:

- Two tasks in one message: both were done with no question between them, in 2 of 2 sessions. The rules before this change did it too, in 1 of 1.
- Three tasks, one of them not clear: the other two were done and the question came at the end, in 2 of 2. The rules before did it too, in 1 of 1.
- One task of a list of three: only that one was done, in 6 of 6, and the report ended with one question for the other two. The rules before asked nothing, in 2 of 2. The question at the start came in only 1 of 3 sessions, after it moved to the top of `atelier-start-task`, and in none of the 3 before that. So expect it mostly at the end.
- Not tried: a plan or tickets as the list, a list kept after compaction, a yes to the question, and the next task after a real merge.
