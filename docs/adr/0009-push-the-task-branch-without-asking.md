# 0009. Push the task branch without asking

Date: 2026-12-13. Status: accepted for the hook and for automatic sessions. Changes part of [0003](0003-hooks.md).

Changed on 2026-12-24: a supervised session asks in the chat before it pushes the task branch and opens its PR. The user wants a supervised session to ask before each step that leaves the computer, and an automatic one to decide alone. So "without asking" below is about the hook, which does not know the mode, and about automatic sessions and unattended mode.

## Context

The publishing hook asked before every `git push` and every `gh pr create`, and `atelier-finish-feature` ended each task with a question about the push. The user had already asked for the change, its tests passed and its review was done, so the question only added a wait. A `babysit` run could not push its fixes when nobody was there to answer. It still cannot: its agent file runs a plain `git push`, which still asks.

## Decision

The hook does not ask for a push of the task branch nor for the creation of its PR.

- The publishing hook stays silent only when the whole shell command is `git [-C <dir>] push [-u|--set-upstream] origin <branch>:refs/heads/<branch>...`, and each branch exists locally (`git show-ref`, in the folder git runs in) and starts with `feature/`, `fix/`, `chore/` or `docs/`, the names that `atelier-start-task` creates, or, since 2026-12-28, with `feat/`, a short form that agents often write.
- The destination is written in full because git config, such as `push.default=upstream` or `remote.origin.push`, can send a push with no destination to another branch, `main` included.
- The command must be alone and use only letters, digits, spaces and `_ . / : @ -`, apart from line breaks before or after it. Any other character, such as `$`, a backtick, `#`, `{`, `*` or a newline, can make the shell run something that the hook's parser does not see. A command before it, such as `cd`, `pushd`, `export GIT_DIR=…` or `git config`, can change which repository or config git uses, and the hook cannot know whether it ran.
- It asks for any other push, also a `--dry-run`, since `-n` can be the value of another option: another remote or a URL, another destination, a tag, `HEAD`, a pattern, a forced or deleting refspec, or any other option except `-q`. The safe git hook asked for a forced push until 2026-12-24, and rejects it since.
- Since 2026-12-24, it stays silent for a push whose remote is a folder of this computer, and it rejects a push that it cannot see, such as one with a variable, a brace, a substitution, `xargs` or `--git-dir`, or in a folder where git cannot be read. The message says how to write it in full. Before, all of these asked. [ADR 0003](0003-hooks.md) says why.
- Added on 2026-12-19: when every push in the command only sends task branches to their own name on `origin`, but is not written in full and alone, the hook answers `deny` with the form to use. The agent runs it again without the user. Before, it asked: in three real pushes, the only difference was something such as `2>&1 | tail` after the push or a command before it, and two of those commands took 9 and 17 minutes with a question open.
- It never answers `deny` when the agent has no better form to try, so that it does not retry in a loop: a push in full whose path needs quotes, or whose branch does not exist locally, still asks.
- `gh pr create` and `gh pr new` no longer ask.
- `atelier-finish-feature` pushes with `git -C <path> push -u origin <branch>:refs/heads/<branch>` and opens the PR once the tests pass and the review is done. Since 2026-12-24, a supervised session asks first, in one question that also covers the text of an open PR. An automatic session does not ask, unless the user asked in the chat to see the PR first.
- Since 2026-12-24, the message of that `deny` says that a supervised session needs the user's yes to the push. Before, it said that the push "needs no permission", which an agent could take as the user's yes.
- `atelier-release` still asks: a push of a release branch may publish the app, and the hook asks for it. Changed on 2026-12-23: [ADR 0013](0013-release-on-request.md) says when neither asks.

## Discarded

- Allowing any branch except the default one and `release/` branches. A destination such as `heads/main` or a branch that already exists on the remote can still update the default branch, and a branch such as `gh-pages` may publish a site. Reading the default branch from `refs/remotes/origin/HEAD` also fails when a clone does not have it.
- Answering `allow`. The hook stays neutral, so the tool's own permission settings still apply.

## Limits

- The hook does not answer `allow`: Claude Code or Cursor may still ask, as their own permission settings say.
- A branch of a project that does not use these names, such as one made by hand or by a bot, still asks, also in a `babysit` run and in an automatic session ([ADR 0010](0010-session-mode.md)).
- The repository's own git config and hooks still apply to an allowed push: `push.followTags` sends tags, a `pushurl` sends it elsewhere, and a `pre-push` hook runs. For a push written as above, the hook does not read them.
- `-C ~/…` asks, also for a task branch: `~` is not one of the characters above.
- The parser does not follow `pushd` nor tell two substitutions apart, so two pushes of the same branch name with a `pushd` between them, or with `-C $(a)` and `-C $(b)`, get one form. Nothing is pushed until the agent runs that form.
- `gh pr create` no longer asks for any repository, also with `--repo`.
