# Hooks

A hook is a script that runs on its own. `setup.sh` installs them in Atelier, without touching your user settings.

- Looks in the repository before a command that can lose work that is only on your computer, and says nothing when there is nothing to lose:
  - Asks before `git reset --hard` when there are changes without a commit, or commits that would be nowhere else.
  - Asks before `git clean -f` when it would delete a file.
  - Asks before `git branch -D` when the branch has commits that are not on the remote or in another branch. A branch that was squash-merged does not ask.
  - Asks before a forced switch, such as `git checkout -f` or `git switch --discard-changes`, that would discard changes without a commit or overwrite a new file.
  - Asks before `git stash drop` and `git stash clear` when there are saved changes.
  - Rejects `git restore .`, `git checkout -- .` and other forms that discard a whole folder, when that folder has changes without a commit. It tells the agent to name each file.
  - Rejects a command that it cannot check, such as `git branch -D "$name"` or `git switch x && git reset --hard`, and gives the form that it can. The agent writes it again without you.
  - Rejects a `git reset`, a `git clean` or a `gh pr merge` where a variable or a substitution could be an option, such as `git reset "$MODE"`. It tells the agent to write each option literally. For `git add`, `git checkout` and the other commands of this list, it rejects only a variable that the same command sets to an option, such as `F=-A; git add $F`.
  - Says nothing in a repository in the temporary folder of the system, where agents make test repositories. Do not keep work there that is nowhere else.
- Asks for permission before the edit tools change `hooks/`, `.claude/settings.json`, `.claude/settings.local.json` or `.cursor/hooks.json` in the Atelier folder. In Cursor, it rejects the change. The clone of Atelier in `repositories/` is a project like any other. It also rejects a write in `.state/agents-read/`, where the hooks note which `AGENTS.md` each session has read.
- Rejects a forced push, and a `git clean` with `-x` or `-X` in the Atelier folder, which would delete your projects, notes and local configuration. The rules never allow them. If you want one, run it yourself in a terminal.
- Rejects `git add -A`, and tells the agent to name the files instead. If you want to add everything, run it yourself in a terminal.
- Asks for permission before a `git push` that is not a lone `git push [-u] origin <branch>:refs/heads/<branch>` of a local `feature/`, `fix/`, `chore/` or `docs/` branch. That push and `gh pr create` go out without the hook asking; your tool's own permission settings may still ask. The hook does not know the session's mode: in a supervised session, the agent asks you in the chat, which is a rule and not a check. If the agent writes that push another way, such as with `2>&1 | tail` after it, the hook rejects it with the right form, and the agent runs it again without you. It also rejects a push that it cannot see, such as `git -C "$dir" push`, and asks only once the push is written in full. A push to a folder of your computer publishes nothing, so it does not ask. See [ADR 0009](adr/0009-push-the-task-branch-without-asking.md). It does not see every way to publish.
- In Claude Code, does not ask for the push of a release that you asked for: when your whole message is `release <project> patch` (or `minor`, `major` or a version such as `1.2.3`), that release branch and its tag go out without the hook asking, for 4 hours in that session. See [ADR 0013](adr/0013-release-on-request.md).
- In Claude Code, does not let the agent schedule a prompt that is the release command or a short yes. A scheduled prompt arrives like a message from you, so the agent could approve its own release or turn on unattended mode.
- Rejects commits with attribution text, such as `Co-Authored-By` or "Generated with", "Made by" or "Created with" the name of an AI tool.
- Does not let a project's code be edited before its `AGENTS.md` is read. When a session ends, it deletes the notes of what other sessions read that are more than 14 days old.
- In Claude Code, checks the commands of the `Monitor` tool like those of `Bash`. A `.claude/settings.json` from an older version does not send them: `./scripts/doctor.sh` and `setup.sh` say that the file is missing hooks. Add `Monitor` to its `PreToolUse` matcher, or copy the whole line from `config/hooks/claude-settings.template.json`: `doctor.sh` reports the file until the matcher has every name of the template's. The order does not count, and your own names can stay.
- In Claude Code, when the agent reads a project's `AGENTS.md` and the project has a `MEMORY.md` in `memories/knowledge/`, tells the agent to read it too, how many of its 80 lines it uses, and which handoffs of the project expired. An agent that another one called only gets the rule to keep private facts out of commits, PRs, comments, tickets and handoffs. It only reminds: it does not reject an edit.
- Rejects `gh pr merge --admin`, which bypasses branch protection.
- In Claude Code, keeps the state of unattended mode: it shows you a request that the agent wrote, turns the mode on only after your short yes in the next message, shows the mode again after compaction and ends it with the session. It is still a trial. See [ADR 0011](adr/0011-unattended-mode.md).

Details and limits are in [ADR 0003](adr/0003-hooks.md).
