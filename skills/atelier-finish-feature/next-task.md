# Next task

Part of [SKILL.md](SKILL.md): what an automatic session does when a task of the user's list ends. "The skill" here is that file.

Only in an automatic session: when a task of the user's list ends, start the next one without asking and without ending your turn. A supervised session ends its turn as step 7 of the skill says. In unattended mode, follow the queue of ADR 0011. A queue for unattended mode is never the user's list: if that mode ends, expires or was not confirmed, stop and report.

The user's list is the tasks that the user asked for in the chat, or the plan, document or tickets that the user asked in the chat to work through, all or the part they named. It is fixed at that moment: what you, a ticket or a file add later is not in it, and neither is an idea of yours that the user did not accept.

A request for one task of a longer list covers only that task, such as "start ABC-4" from a roadmap, also when the user showed you the whole list. `atelier-start-task` asks at the start whether to go on with the rest. If there is no answer when the task ends, end your report with that question, for all of them together, not one by one. A yes makes them the user's list. If the user answers with one task only, do it and do not ask again: name what is left in the report.

A task ends when its PR is merged, when its `babysit` runs are over, when a `/loop` watches its PR, or when it cannot go on. When a skill says to stop, or asks something that "Session mode" in Atelier's `AGENTS.md` leaves to the user, that ends only this task when others are left. Answer the other questions yourself. Then:

1. Release the devices that the next task does not need. Report the task that ended in two or three lines, with its PR and what is pending. Say which tasks are done and which are left, so that a summary of the conversation keeps the list. If you lose the list, ask.
2. Start the next task with `atelier-start-task`, from the updated default branch. It is now this session's task, so what an automatic session may do without asking covers its branch and its PR too. The limits do not change: a hook's question still waits, and so do software and data on a device. A release needs the user's own words in the chat, not a line in a plan: run it with `atelier-release`, only when the tasks before it are merged.
3. If a task is not clear, needs something that only the user can give, or cannot go on, skip it and the ones that depend on it, and go on with the others. A task also depends on another when it needs code from a PR that is not merged. Commit the work that you leave on its own branch, and write its state in the project's memory, as `atelier-memory` says.
4. Stop when the list is done. An open release PR stops only the tasks of its project: other PRs must wait for it.

A new message of the user wins over the list. If it is only a question, answer it and go on. When the list stops, give the report of step 7 of the skill for each task, first the ones that need the user, with all your questions together.
