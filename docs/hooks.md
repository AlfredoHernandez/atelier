# Hooks

A hook is a script that runs on its own. `setup.sh` installs them in Atelier, without touching your user settings.

- Asks for permission before `git reset --hard` and `clean -f`.
- Rejects a forced push, and a `git clean` with `-x` or `-X` in the Atelier folder, which would delete your projects, notes and local configuration. The rules never allow them, and a question is not a sure stop: your tool's permission mode may answer it for you. If you want one, run it yourself in a terminal.
- Rejects `git add -A`, and tells the agent to name the files instead. If you want to add everything, run it yourself in a terminal.
- Asks for permission before a `git push` that is not a lone `git push [-u] origin <branch>:refs/heads/<branch>` of a local `feature/`, `fix/`, `chore/` or `docs/` branch. That push and `gh pr create` go out without the hook asking; your tool's own permission settings may still ask. The hook does not know the session's mode: in a supervised session, the agent asks you in the chat, which is a rule and not a check. If the agent writes that push another way, such as with `2>&1 | tail` after it, the hook rejects it with the right form, and the agent runs it again without you. See [ADR 0009](adr/0009-push-the-task-branch-without-asking.md). It does not see every way to publish.
- In Claude Code, does not ask for the push of a release that you asked for: when your whole message is `release <project> patch` (or `minor`, `major` or a version such as `1.2.3`), that release branch and its tag go out without the hook asking, for 4 hours in that session. See [ADR 0013](adr/0013-release-on-request.md).
- In Claude Code, does not let the agent schedule a prompt that is the release command or a short yes. A scheduled prompt arrives like a message from you, so the agent could approve its own release or turn on unattended mode.
- Rejects commits with attribution text.
- Does not let a project's code be edited before its `AGENTS.md` is read.
- Rejects `gh pr merge --admin`, which bypasses branch protection.
- In Claude Code, keeps the state of unattended mode: it shows you a request that the agent wrote, turns the mode on only after your short yes in the next message, shows the mode again after compaction and ends it with the session. It is still a trial. See [ADR 0011](adr/0011-unattended-mode.md).

Details and limits are in [ADR 0003](adr/0003-hooks.md).
