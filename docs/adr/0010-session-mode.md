# 0010. Session mode: automatic or supervised

Date: 2026-12-13. Status: accepted. Changes part of [0004](0004-agent-roles.md). Adds to [0003](0003-hooks.md) and [0009](0009-push-the-task-branch-without-asking.md) what a hook does in each mode.

## Context

The user wants sessions that can work alone, with nobody watching. Today a session stops to ask before it amends or reorders commits, before it changes the text of an open PR and before it starts `babysit` on the PR it opened. Each question waits for someone. Other sessions still need those questions, because the user wants to see each step.

## Decision

At the start of a session, the main agent asks the user whether it is **automatic** or **supervised**.

### The question

- It is part of the startup step in "Working rules" in `AGENTS.md`, right after `./scripts/update.sh --status`, once per session.
- It is not asked if the user already said the mode, such as in the first message.
- If nobody can answer, such as in `-p` mode or a scheduled run, the session is supervised.
- The user can change the mode at any time in the chat.

### How the answer is kept

- In the conversation only. No file on disk.
- The answer comes from the chat, so it is level 1 in the order of rules: it wins over a project's `AGENTS.md`, `config/rules.local.md` and the user's global rules, except for the limits below.
- The main agent passes the mode to each agent it calls, with the other rules of its role.
- After the context is compacted, the summary must keep it. If it is lost, the agent asks again, or uses supervised if nobody can answer.

### What automatic changes

Without asking, and only on this session's task branch and its PR:

- Commit, also when a rules file says to ask first.
- Amend, reorder, squash or split commits that were not pushed yet.
- Push the task branch and open its PR (already true since ADR 0009).
- Change the title and body of that PR.
- Start one run of `babysit` on that PR, from `atelier-finish-feature`. A `/loop` or scheduled task still needs the user to ask for it.

Supervised keeps the rules as they are.

### Limits in both modes

- Never force push. So commits that were already pushed are never rewritten.
- Ask before installing software.
- Ask before a release, a tag or a push to the default branch: `atelier-release` keeps asking.
- No real user data or secrets in commits.
- Do not delete or overwrite changes that this task did not make.
- The mode never changes the tool's own permission settings or mode.

### Hooks

The mode does not change what the hooks do. No rules file does (ADR 0003). In an automatic session:

- A hook that answers `deny` still blocks.
- A hook that answers `ask` still asks. If the tool shows the question and someone answers, the action follows that answer. If nobody answers, as in `-p` mode, the action does not run.
- Then the agent does not look for another way, does not retry in a loop, goes on with the work that does not need that action, and lists what waited in its final report.
- `babysit` runs a plain `git push`, which the publishing hook asks for (ADR 0009). In an automatic session with nobody there, its push waits. This ADR does not change it.

## Discarded

- A file in `.state/` that the hooks read, so they could relax in automatic mode. The agent cannot see its own session id, sessions share the folder, and a hook that trusts a file that the agent writes is no longer a check.
- `babysit` on a `/loop` until the PR is merged. One run is enough to fix what the PR has after it opens; repeating it is the user's choice.
- Letting automatic mode rewrite pushed commits. That needs a force push.

## Limits

- Nothing enforces the mode. It is a rule that the agent follows, like the other rules.
- The tool's own permission settings may still ask, in both modes. A session that must work alone also needs them set by the user.
- Asking at the start adds one question to every session, also to a short one.

## Verified

Only the text of the rules is tested: `tests/test_key_rules.py` checks the key phrases in `AGENTS.md` and `atelier-finish-feature`. No session was run in either mode.
