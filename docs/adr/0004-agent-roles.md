# 0004. Atelier ships its own agents, chosen by role

Date: 2026-11-25. Status: accepted, built (all steps of "Order of work"). Tool behavior comes from the docs, except what "Verified" lists.

Replaces the "Agents" and "Global rules" decisions in [ADR 0002](0002-sharing-rules.md), and what sections 5 and 9 of the [plan](../plan.md) say about agents and global rules. The plan's section 5 now describes this decision.

## Context

Atelier should be useful to anyone. Today it depends on agents in `~/.claude/agents/`, which only exist on the author's machine. At the same time, a user may already have their own code review or testing agent and want to keep using it.

## Decision

### Source

- The author's agents move into Atelier, in `agents/`. Atelier's copy is the source of truth. Bringing them one at a time, to review and edit each, was dropped once they were to come in unchanged.
- Each file comes in exactly as the author has it: same file name, same content. Atelier does not edit it. A change is made only when the author asks for it.
- Each one is checked before it comes in: no personal, employer or client data, and the author can publish it. Content that cannot be redistributed is not copied; Atelier explains how to install it.
- Atelier's scripts change nothing in the user's home folder, with one exception: the links below, only when the user accepts them. They never touch agent memory. An agent with `memory: user` still writes its own notes there (see "Consequences").

### Use in other projects

The user wants these agents in every project too, without a second copy that would drift apart.

- In a terminal, `./setup.sh` asks whether to install the agents for all projects. The default answer is no. Without a terminal it neither asks nor installs, because reading an answer could wait forever.
- `./setup.sh --install-agents` installs without asking, and `./setup.sh --uninstall-agents` undoes it.
- On yes, it creates one link per agent in `~/.claude/agents/`, pointing to the file in Atelier. It never replaces a file that is already there. The author has files with the same names, so they move those somewhere else, outside that folder, first.
- Undo removes only links that point to Atelier, and broken links that the install had created.
- The installed names and the Atelier folder are saved in `config/installed-agents.local.json`, which git ignores. A broken link counts as the install's own only if it points into that saved folder. A name is forgotten once neither Atelier nor the home folder has it. Without it, a user's own file could not be told apart from a link replaced by a copy.
- `doctor.sh` reports, for each saved name, a link that is missing, broken or pointing elsewhere, and a copy in its place.
- Copies were discarded: each copy would need `setup.sh` again after every change, and an edit in the copy would not reach Atelier.
- Limits: the links show the branch that is checked out, and they break if the Atelier folder moves. Atelier's rules are not loaded in other projects: there, an agent that does not state a limit relies on the user's global rules.
- An author who keeps their own file in the home folder is not linked for that agent, so the two can drift apart.
- The Cursor CLI does not get the agents in other projects.

### Names

- Agents keep their names, without a prefix. The role of an agent has the same name as the agent.
- Atelier's skills are named `atelier-<name>`, including the existing ones, because in Claude Code a personal skill hides a project skill.
- Cost of no prefix: a tool shows one definition per name, and a project agent wins over a user agent. Inside Atelier, a user's own agent with one of these names is hidden. To use it there, they give it another name and choose it for the role.
- A prefix for agents, and editing them to add it, was discarded: the author wants to keep the same files.

### Roles

- Skills and rules ask for a **role**, such as `code-review`, not for a specific agent.
- Atelier's agents are not edited, so one that hands work to another still names that agent. A user's rules files may name agents too. `AGENTS.md` asks to treat such a name as the role. Otherwise a rule written before roles would skip the user's replacement.
- The default for a role is Atelier's agent with the same name. Inside Atelier, its file wins over a user's agent with that name. A test requires one agent for each role, and no agent without a role.
- A local file ignored by git, `config/roles.local.json`, holds only the user's replacements:

```json
{ "roles": { "kotlin-testing": "my-kotlin-testing" } }
```

- A replacement is the name of an agent or a skill.
- `./setup.sh` uses the defaults without asking and does not need the file. `./setup.sh --choose` asks role by role and offers the current choice as the answer. The file can also be edited by hand.
- The user types the name. The script does not try to guess which agents are similar.
- `doctor.sh` warns about an unknown role name or a replacement it cannot find. It cannot check every source, such as plugins.

### Resolution

- Whoever calls a role resolves it. An agent that cannot call another one names the role in its report, and its caller resolves it.
- Read `config/roles.local.json`. If the file or the entry is missing, use the agent with the role's name. If the file is not valid JSON, has no `roles` object or lists an unknown role, stop and say so: a typo must not end in the default.
- If an agent and a skill share the replacement's name, ask. If the replacement cannot be found, say so and ask: another agent is never used in silence.
- The caller passes the called agent the rules that apply to its job, such as the limits of its role ("Contracts") and the commit format.
- A replacement that is a skill runs in the caller's context. A review done that way is not independent.
- When the tool does not offer one of Atelier's agents or cannot start it, the main agent starts a general agent, with no model, that follows its file. It gets the role's limits and the tools in that file. If in the same session the error showed that one of these agents did not start because of its model, the caller may skip the attempt for another agent whose file names the same model, and says so with the reason. This saves a start that is expected to fail the same way. Only if the general agent fails does the caller follow the file in its own context, and a review done there is not independent. Why: see the last trials in "Verified".
- The caller's final report does not list who did the job of each role, unless the user asks: in every report, that list was noise. It says who did a role only when the agent that the role resolves to did not do it, because then the job may not follow that agent's file, and a review may not be independent. It calls an agent failed only if it tried to start it, and quotes the error.
- These instructions are written once. Skills and rules only name the role. Until 2026-12-28 they were all in `AGENTS.md`, which loads in every session. Now `AGENTS.md` keeps how to find who does a role, and tells the caller to read all of [roles.md](../roles.md) before it calls one: what to pass to the called agent, what to do when it cannot start, and what the report says.

### Contracts

A replacement must respect what its role is allowed to do. Atelier cannot enforce this on someone else's agent.

The table is what a replacement must respect. Atelier's own agents are not edited to state these limits, so not every one states them.

| Role | Returns or does | Limits |
|---|---|---|
| `code-review` | Findings ordered by severity. With a ticket, one line for each of its points: met, not met or cannot be checked. In a second round, whether each finding is closed | No file edits in the project, nothing posted to GitHub. It may run the fast tests that need no device, or on one it was given, and small experiments, only in a copy in the temporary folder. It installs nothing |
| `git-commit-messages` | Messages and the files of each commit | Does not commit |
| `pr-description` | Title, body and labels | Does not create the PR |
| `release-notes` | Notes for a range of commits | No file edits |
| `design-patterns` | A recommendation; applies it when asked | No commits |
| `swift-testing`, `kotlin-testing` | Writes tests; in TDD, also the code that makes them pass | No commits |
| `swift-test-doubles-architect`, `kotlin-test-doubles-architect` | Designs test doubles; says so before changing production code | No commits |
| `swift-docs` | Documentation comments | Does not change code logic |
| `swift-tdd-architect`, `kotlin-tdd-architect` | Builds a feature test first | May commit, never pushes |
| `babysit` | Fixes, pushes and merges open PRs. Reruns failed CI, answers comments, resolves the threads it fixed and deletes merged local branches | Runs only when the user asks, or, in an automatic session, up to three times after each push to its PR, once its checks finish, and when that session finds failing checks, review comments or conflicts on it. Those runs may merge that PR only. In unattended mode, up to three runs per PR, none of which merges. Pushes only to PR branches, never with force |

No role pushes without the user's permission. For `babysit`, the user's request is that permission: it does what its row says without asking again, only in that run. The publishing hook asks before each push that is not of a task branch ([ADR 0009](0009-push-the-task-branch-without-asking.md)), so an unattended run pushes only with the command that ADR describes. Any other push stops it. A `/loop` or scheduled task that the user sets up is a request for each of its runs, until they stop it. No agent starts it on its own, except up to three runs, which may merge that PR, after each push of an automatic session to its PR and when that session finds failing checks, review comments or conflicts on it ([ADR 0010](0010-session-mode.md)), and up to three runs per PR, none of which merges, in unattended mode ([ADR 0011](0011-unattended-mode.md)). Otherwise, Atelier suggests it when an open PR has failing checks, review comments or conflicts.

Added on 2026-12-24: `babysit`'s own file looks for the project's rules and checks in `CLAUDE.md`, and Atelier's projects keep them in `AGENTS.md`. The agent file was not edited for this. Whoever starts it, also on a direct request from the user, gives it the commands of `## Project commands`, as `babysit.md` in the `atelier-finish-feature` skill says.

Added on 2026-12-24, when the user asked for it: `babysit` reads every comment of the PR, fixes the valid ones and answers them. Its file said not to post replies, so this change is in the file itself: a rule passed by the caller would contradict it. The choices:

- It answers from the user's GitHub account. An agent cannot ask, so the request or the yes that starts the run covers the answers. In a supervised session, the question about `babysit` says so.
- It answers a point that is not valid with the reason, and leaves the thread open. The PR then stays open until its author or the user closes the thread. Resolving it alone would let the agent dismiss a reviewer and merge.
- It fixes and answers only what the owner, members, collaborators and review bots write. Other people's comments are checked and reported, and a real problem in one stops the merge. Anyone can comment on a public repo, and a fix or an answer to each of them would let a stranger steer the agent.
- Reviews and conversation comments have no "resolved" state, so each answer carries a hidden line with the ID of the comment and a verdict: `fixed`, `settled`, `disputed` or `open`. The next run does not answer again, but a `disputed` or `open` point of a person still stops the merge. A line that only said "answered" was discarded in the review: the next run would have merged over an open discussion.
- In an automatic session, the session decides a point that a review bot raised and the run left open, such as a matter of taste. It never decides one of a person.
- It waits up to 30 minutes after a push for a review bot that is active in the repo. In two PRs of one project, the bot's first review came 5 and 7 minutes after the PR opened, with no check on GitHub: a run that waits only for CI could merge first.

### Rules

- Rules that every Atelier user needs (for example TDD, atomic commits and asking before a push) are in "Working rules" in `AGENTS.md`, which both tools load. They are defaults. Committing without asking is one of them.
- A user changes or adds rules in `config/rules.local.md`, which git ignores. `CLAUDE.md` imports it, besides `AGENTS.md`, because asking Claude Code to read it was not enough. This changes "`CLAUDE.md` only imports `AGENTS.md`" from ADR 0002. The roles file does not do this: it only chooses who does a job. A file with fixed options was discarded, because it could only change what Atelier had foreseen.
- When rules disagree, the first one wins: the chat, the `AGENTS.md` of the project in `repositories/`, `config/rules.local.md`, the user's global rules, Atelier's defaults. A project's file can add a permission rule, such as asking before a commit, but never removes one. The rest of Atelier's `AGENTS.md` is not a default. No rules file changes the hooks. The agent is asked to follow this order; nothing enforces it.
- Rules about PR labels and branch cleanup, simulators, and releases go in the `atelier-finish-feature`, `atelier-device` and `atelier-release` skills. All three exist.
- Personal preferences (for example tool choices) stay in the user's own global rules. They are not copied. Since 2026-12-23, the reply language is not one of them: by default, the agent answers in the chat in the language of the user's last message.
- A user may already have some of the shared rules in their global rules. Then that rule is written twice.

## What the docs say

| Topic | Claude Code | Cursor |
|---|---|---|
| Same agent name in project and user folders | Project wins | Project wins; `.cursor/` wins over `.claude/` |
| Same skill name in personal and project folders | Personal wins | Not documented |
| Agents in the home folder | Loaded | Loaded by the editor, not by the CLI |
| Symlinked agent folder | Not documented | Not documented |
| `tools`, `memory`, `effort` in an agent | Supported | Not documented |

Sources: [Claude Code subagents](https://code.claude.com/docs/en/sub-agents), [Claude Code skills](https://code.claude.com/docs/en/skills), [Cursor subagents](https://cursor.com/docs/subagents), [Cursor skills](https://cursor.com/docs/skills).

## Verified

Claude Code 2.1.332: it lists an agent that is in `agents/` when `.claude/agents` is a symlink to that folder. Without the link, it does not.

Cursor CLI 2026.11.22:

- Lists an agent from `agents/` through a `.cursor/agents` symlink.
- Lists it with only a `.claude/agents` symlink too. Without any link, it does not.
- Also lists an agent that is in a subfolder.

These runs asked each tool which agents it has. No agent was run. These project links were not tested in the Cursor app.

Local rules, with a file that asked to confirm every commit and to end answers about commits with a marker word. Each tool was asked what it does about committing. Nothing was committed.

- Claude Code, with only the instruction in `AGENTS.md`: it did not read the file and answered with the default.
- Claude Code, with the import in `CLAUDE.md` and all tools off: it followed the file. Without the file, it gave the default and showed no error.
- Cursor CLI, with only the instruction in `AGENTS.md`: it followed the file.
- Cursor CLI, without the file: it said it commits only when asked. It said this comes from its "Cursor user rules". So the default to commit without asking may not apply in Cursor.

Links in the home folder, with Claude Code 2.1.332 and the same Cursor CLI version, using test agents that were removed afterwards:

| Tool | Linked agent in `~/.claude/agents/` | Linked agent in `~/.cursor/agents/` |
|---|---|---|
| Claude Code | Listed | Not listed |
| Cursor app | Listed | Listed |
| Cursor CLI | Not listed | Not listed |

- The Cursor CLI listed no agent from the home folder: not the linked test agents, with one command, and not the user's regular files, also in an interactive chat.
- The Cursor app version was not recorded. Its list is what its agent answered.
- Again, only listing was tested.

An edited version of `git-commit-messages`, later replaced by the original file, through the project links, run once in Claude Code and once in the Cursor CLI on a throwaway repository with two unrelated changes:

- Both proposed two commits, and the repository did not change. The original has the same model and tools. It has not been run through these links.
- The Cursor CLI said the agent did not start with `model: haiku`, and that it ran with another model. This is what its agent reported.

The 13 agents through the project links, listing only:

- Claude Code 2.1.332, with user settings off (`--setting-sources project,local`): it listed the 13 in Atelier, and none of them in an empty folder.
- Cursor CLI 2026.11.22: it listed the 13 in Atelier. It does not list home agents, so they come from the links.

The install, with a throwaway home folder and the 13 agents: it linked 12 and left the one file that was already there, `doctor.sh` reported a link replaced by a copy, and undo removed only the links. No tool was run against that folder.

Roles and skill names, with the same two versions. Claude Code ran with the `haiku` model. Each tool was asked who would write Swift tests, and told not to call any agent. One run per case, with the final text of `AGENTS.md`.

| `config/roles.local.json` | Claude Code | Cursor CLI |
|---|---|---|
| Missing | `swift-testing` | `swift-testing` |
| Replaces it with an agent that exists | The replacement | The replacement |
| Replaces it with a name that does not exist | Stops and asks | Stops and does not use the default. It does not say it would ask |
| Not valid JSON | Stops | **Fails:** does not stop or say the file is broken, and offers the default |

- So in Cursor a broken roles file may be ignored. `doctor.sh` reports it.
- Earlier versions of the text, one run each: the Cursor CLI offered the default when the replacement did not exist.
- Not tested: valid JSON with a wrong shape or an unknown role.
- Cursor CLI listed the four skills with their new names. So did a Claude Code session in Atelier.
- No role was called to do a real job.

The seven skills of version 1, with Claude Code and the Cursor CLI:

- Both listed the seven.
- Claude Code (`sonnet`) ran `atelier-commit` once on a throwaway copy of Atelier with a demo project, on its default branch, with two unrelated changes and an `.env` file with a fake key. Headless, and allowed to run only `git` commands. It created a branch, made one commit per change with messages from the `git-commit-messages` agent, left `.env` out and said it was not ignored. Nothing could be pushed: there was no remote.
- Claude Code (`sonnet`) followed steps 1 to 3 of `atelier-device` once for a real project. It picked the simulator in the project's command and booted nothing.
- `atelier-finish-feature` and the steps of `atelier-device` that boot a device were not run. The Cursor CLI ran no skill.
- These runs came before the fixes from the code review, which changed the three new skills. The skills were not run again.

Code change trials in Cursor on 2026-11-26, on a real project. They are the reason for the general agent and for the report rule, which came after them.

- The caller picked the model `fast` for `code-review`. The agent did not start: the model was not in the plan. The caller reviewed the code itself.
- With Grok 4.7, as the user reported it, the caller started `git-commit-messages` with no model. It did not start: a model was not in the plan. The error did not name it; the agent's file asks for `haiku`. The caller wrote the message itself and did not say so.
- In the same run, the report said that `code-review` could not start. The transcript shows no attempt to start it.

One later trial in the Cursor CLI, with the general agent in the rules and Grok 4.7 as the user reported it, asked for a change and then for a second one in the same session:

- `swift-testing` did not start, and a general agent with no model did. General agents also wrote the commit messages and the PR text, and did both reviews in their own context. The main agent had not tried `git-commit-messages` or `pr-description` first.
- It tried `code-review` only after the first review by a general agent. It did not start. The report named that failure as the reason for using the general agent.
- Both requests ran from the commit to the question about the push, and nothing was pushed. After the second one, it did not write or show the PR text again, so the earlier text still had the old button title. The rules about this and about skipping an attempt came after this trial and have not been tried.

One code change trial in the Claude Code CLI on 2026-11-26, with the same real project: version 2.1.332, Opus 5.5, an interactive session in auto permission mode. The request named no skill.

- It ran from the new branch to the question about the push. `swift-testing`, `git-commit-messages`, `code-review` and `pr-description` ran as agents.
- Some commit messages did not come from `git-commit-messages`, and the run said so.
- At the question, it gave only a summary of the PR text. After the user agreed, it pushed and opened the PR.

## Consequences

- The skills are renamed, so the way to call them changes.
- Agents are linked from `.claude/agents` and `.cursor/agents` to `agents/`, like the skills.
- An agent may not see the user's commit format in `config/rules.local.md` or in a project's `AGENTS.md`. That is why `docs/roles.md` asks the caller to pass those rules.
- A role that must not edit files cannot rely on `tools` in Cursor. Cursor documents `readonly`, which also blocks commands that change state. Test it with `code-review` on a PR, because it runs `git fetch`.
- Agents that mention `~/.claude/CLAUDE.md` or the global rules keep doing so. Another user may not have that file.
- Some agents use `memory: user`. They keep it, so they save notes in the user's home folder. With the same names, the author's old notes still apply.
- A replacement from the home folder may not be offered by the Cursor CLI.
- A `model` that only Claude Code knows may not start in Cursor. The agents keep theirs.

## Order of work

1. This ADR.
2. Roles file, `setup.sh --choose` and `doctor.sh` checks. Test the links in both tools.
3. Write the shared rules in Atelier.
4. Check and bring the agents, unchanged. Then add the install in the home folder.
5. Change the skills, the platform rules, `AGENTS.md`, the README and the plan to use roles and the new skill names.
6. Create `atelier-commit`, `atelier-finish-feature` and `atelier-device`.
