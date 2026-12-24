# 0013. A release on the user's request

Date: 2026-12-23. Status: accepted. Changes part of [0003](0003-hooks.md), [0009](0009-push-the-task-branch-without-asking.md) and [0010](0010-session-mode.md).

## Context

A release stopped for the user three times: a question in the chat, then the publishing hook's question for the push of the release branch and again for the push of the tag. The last one waited 7 minutes in a real release, after the user had already said yes. An automatic session asked the same questions, because ADR 0010 listed a release as a limit in both modes.

## Decision

In an automatic session, the user's request for a release is the permission for all of it. `atelier-release` says what it covers and when the agent still stops.

The hook cannot know the mode, nor what the user approved. So it reads the user's own command:

- When the user's whole message is `release <project> <version>`, or `patch`, `minor` or `major` in place of the version, the hook on the user's message records a permission for that session and shows it. A word is counted from the newest version tag in the project's local clone.
- For 4 hours, the publishing hook stays silent for two pushes, each written in full and alone in its command: `release/<version>:refs/heads/release/<version>`, and `refs/tags/<tag>:refs/tags/<tag>`, where the tag is the version, with or without a `v`. The branch or the tag must exist locally, and the folder must be that project's.
- It covers only the main agent of that session. A new command replaces it. `/clear` and the end of the session delete it. After compaction, the hook shows its line again.
- The mode does not matter to the hook. In a supervised session the command also silences these two questions, and the agent still asks in the chat.
- Unattended mode makes no releases (ADR 0011). When it turns on, the permission ends, and the command is refused while it is on.
- The project's folder must be a git repository of its own. Without `.git`, git would act on Atelier's repository.
- The hook stays neutral: it never answers `allow`.
- For an app in a store, the agent stops once the PR is open. The merge and the tag wait until the user says that the store published the version. If the 4 hours have passed, the hook asks for the tag.

## Why the whole message

Claude Code runs the hook on the user's message also for a subagent's report, a message from another session and a scheduled task, and its documentation, read on 2026-12-23, names no field that tells them apart. In the logs, a report always arrives with text around it, so it is never the command alone. A looser match, such as any message that says "release", would let a report give the permission.

A scheduled task is different: its prompt arrives alone, as written. In a test on 2026-12-24, the agent scheduled `release nosuchproject patch` with `ScheduleWakeup`, and the hook read it as the user's command. So the agent could give itself the permission, and answer the yes of [ADR 0011](0011-unattended-mode.md) too. Since then a hook rejects a `ScheduleWakeup` or `CronCreate` whose prompt is the release command or a short yes. It does not cover text typed into the terminal by another program.

## Discarded

- A request file that the agent writes and the user confirms, as in unattended mode. It adds the question that this ADR removes. The command already names the project and the version.
- Letting every `release/*` branch and tag through. A push of a release branch may publish an app.
- A file with the session's mode for the hooks. ADR 0010 says why not.

## Limits

- A scheduled task or a `/loop` whose whole text is the command gives the permission, when it is not created with `ScheduleWakeup` or `CronCreate`, such as a cloud task or text that another program types into the terminal.
- `.state/release/` now makes a hook softer, which the state of unattended mode does not. The file tools cannot write there, but a shell command can. A hook filters mistakes; it is not a security barrier.
- The hook does not check which commit the tag or the branch points to.
- A push of the release branch may start an upload to a store. The command covers it, and also a second push of the same branch in those 4 hours, which may upload again.
- Only versions such as `1.2.3` count, and only projects in `repositories/`. Atelier itself needs its clone there.
- In Cursor there is no hook on the user's message, so both pushes ask.
- The tool's own permission settings may still ask.

## Verified

Unit tests, and the real entry point of the hooks with a temporary repository. No release has run with it yet.
