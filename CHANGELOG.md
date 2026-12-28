# Changelog

What changed for people who use Atelier. Versions stay below 1.0.0 until the first stable one.

## Unreleased

## 0.16.0 - 2026-12-27

- Each project can now have a memory: `memories/knowledge/<project>/MEMORY.md`, with its links, the repos it works with, what was learned and the tasks that are open. Each session reads it before it works on the project, and in Claude Code a hook reminds the agent. The new skill `atelier-memory` saves, forgets or shows an entry when you ask, and continues a task from it. The agent also writes it, without asking, when a task starts, when you give or correct a fact, when you say that you stop, after the push and after the merge. The file stays on your computer. `doctor.sh` warns when it is longer than 80 lines.
- `atelier-handoff` now writes a note to give to another person, not to the next session: it leaves out secrets, findings that are not fixed and private links. The note expires after 7 days: `doctor.sh` warns about an expired one, and `atelier-memory` and `atelier-handoff` delete it. To continue in a new session, ask it to continue the task: it reads the memory.

## 0.15.0 - 2026-12-27

- A new eval measures the code review: `python3 scripts/agent-evals.py evals/review.json --yes`. Its sample branch has known defects, and code that is right. Each session prints how many defects the review found, how many false findings it made about the right code, and how many other findings it had, and `compare-evals.py` now compares each defect between two runs, so you can see what a change of a rule, an agent or a model does to the review. One session takes about 2 minutes and about 1 US dollar. A case of an eval can now start on a `branch` made from a fixture folder, and has three new checks: `finds`, `no_false_finding` and `agent`. The sandbox of every eval no longer holds `evals/` and the test of the evals, which have the answers. See `evals/README.md`.
- The code reviewer may now run code to prove a finding, only in a copy of the project in the temporary folder: the fast tests when they need no device or it was given one, a function with sample data, or a line broken on purpose to see whether a test protects it. It still edits no file of the project, installs nothing, posts nothing and uses no simulator or emulator that it was not given. After the review, the agent checks that the project's files are as they were.
- The code review now checks the change against what you asked for. In a project with a tracker, the reviewer gets the ticket as it is and says for each point of "Done when" whether it is met, not met or cannot be checked. Without a tracker, it gets your request in your own words, and also when an agent wrote the ticket or you asked for more after it. After a round with a blocker or a major finding, or with large fixes as before, a second round reviews only the fixes and says whether each finding is closed. If that round finds another serious problem, a supervised session asks you whether to review once more, and an automatic one decides alone. The agent keeps a list of the tests it adds or changes, with whether each failed before the code was written. Before the push, it compares each claim of the PR's text with its source, such as the diff, the test output and that list, and the PR names the tests that did not fail first.
- You can now choose how strict the code review is, in each project's `## Project commands`. `Review: light | balanced | strict` sets the level of the project; without it, reviews are `balanced`, as before. `Light review for`, `Balanced review for` and `Strict review for` list files, with the patterns of `Skip tests for`, whose changes get that level, such as `Strict review for: hooks/**, **/Payments/**`. When the files of a branch ask for different levels, the highest wins. A change only to files in `Skip tests for` gets a `light` review, unless a list names them. A level that you name in the chat wins. The PR's text says the level and the line that chose it. To see it for a branch, run `python3 scripts/review-level.py repositories/<name> origin/main`.
- The agent now creates the ticket of a task that has none, before its branch, in a project whose `Tickets` names a tracker. It does so for every task that ends in a PR, also a release, and without asking whether to create it. It shows you the ticket's link before it starts to work. You can also ask for a ticket alone, or to refine one, such as "refine ABC-5".
- **Say where new tickets go.** Add the place to the `Tickets` line of each project's `AGENTS.md`, such as `Tickets: plane, project ABC` or `Tickets: linear, team Mobile`. Without it, a supervised session asks you once, but not for a release. A release, an automatic session, unattended mode and a run where nobody can answer create no ticket. `./scripts/doctor.sh` warns about each project that lacks it. Reading a ticket and changing its status work as before.
- Every ticket that the agent writes has the same parts: Goal, Problem, a "Done when" list that a person or a test can check, Out of scope, and Decisions with who made each one. Problem, Out of scope and Decisions are left out when they would be empty. It is in English unless the project's rules name another language.
- In a supervised session, the agent reads the code and then asks you what the request leaves open, before it creates the ticket: rounds of up to four questions, each with the answer that it recommends. A simple ticket gets no questions. To turn them off for a project, add `Ticket review: no` to its `## Project commands`: the agent then chooses alone and marks each choice as its own. An automatic session and unattended mode never ask these questions.

## 0.14.0 - 2026-12-25

- An automatic session now goes through a list of tasks without asking between them. Give it the tasks, or ask it to work through a plan or a group of tickets: each task gets its own branch and PR, and a task that cannot go on is skipped, with its question at the end. If you ask for one task of a longer list, the session does only that one, and asks whether to go on with the rest, at the start or at the end. To wait less, name all the tasks in your first message.
- The docs have a new page, [Architecture](docs/architecture.md), with a diagram of the parts of Atelier.
- Two sessions no longer use the same simulator or emulator. Before a session runs tests or an app on a device, it reserves it. If the device is running or another session has it, the session does not wait and does not touch it: it uses another free one of the same model and system, or creates one from what is installed, without asking. The names of the new ones start with `Atelier`, and the session deletes them at the end. It never deletes yours. A device that you started yourself counts as busy: to use that one, tell the agent.
- To see which session uses each simulator or emulator, run `python3 scripts/device.py list ios` (or `android`). If a session ends without deleting a device that it created, such as after a crash, delete it with `python3 scripts/device.py release --session <id>`, with the `session` that the list shows.
- Android tests that can uninstall the app now run without a question on an emulator that Atelier creates for them, which has none of your data. Unattended mode does the same, so it needs the name of your emulator only if the tests must run there.
- The hooks now look in the repository before a git command that can lose work that is only on your computer. They ask before `git branch -D` when the branch has commits that are nowhere else, before a forced switch that discards changes, and before `git stash drop` and `git stash clear` when there are saved changes. They reject `git restore .` and `git checkout -- .` when the folder has uncommitted changes, and tell the agent to name each file. When git shows that nothing is lost, such as for a branch that was squash-merged, they say nothing.
- The hooks ask less, so an automatic session waits less. `git reset --hard` and `git clean -f` ask only when something would be lost, and a `git push` to a folder of your computer no longer asks. In a repository in the temporary folder of the system, no command asks because of lost work: do not keep work there that is nowhere else. A push from there to a real remote follows the same rules as from any other folder.
- When the hooks cannot check a command, such as `git branch -D "$name"`, `git -C "$dir" push` or `git fetch && git reset --hard origin/main`, they reject it at once with a form that they can check. The agent writes it again, and nobody waits for an answer. A push that needs your permission then still asks.
- Text with braces, such as a search or the code of a script, no longer makes the hooks ask.
- The publishing hook now sees a push behind `nice`, `noglob`, `caffeinate`, `builtin` or `env -u`, and one that braces spell, such as `git pu{sh,ll}`.
- The hooks protect themselves: they ask before the edit tools change `hooks/`, `.claude/settings.json`, `.claude/settings.local.json` or `.cursor/hooks.json` in the Atelier folder. Cursor rejects the change. The clone of Atelier in `repositories/` is not affected.

## 0.13.0 - 2026-12-24

- `babysit` now reads every comment of a PR: the threads on the code, the text of the reviews and the conversation. It checks each point in the code, fixes the real problems, and then answers, **from your GitHub account**, with what changed and in which commit, and resolves the thread. If a point is not valid, it answers why and leaves the thread open for you. It only reports comments from people who are not the owner, a member or a collaborator, and does not merge while one of them shows a real problem. Before, it never answered, and it did not read the conversation.
- A PR now stays open while a point of a person is not settled: one that `babysit` says is not valid, or one that it leaves to you, such as a matter of taste or a product decision. That person or you settle it with a new comment, by hiding the comment or by resolving the thread. An open thread of a review bot stops the merge too. In an automatic session, the agent decides the matters of taste that a review bot raises, and lists them in its report. It never decides a point of a person.
- `babysit` no longer merges before a review bot, such as CodeRabbit, has reviewed the last push. It does this only for a bot that reviews PRs in that repo. A run does not wait by itself: it leaves the PR open and says which bot it waits for and until when. An automatic session waits and starts it again; in a supervised one, start it again later. From 30 minutes after the push, it can merge without the bot, and says so.
- Unattended mode also waits for a review bot, for at most 30 minutes after the push. It does not merge while a comment shows a problem or waits for a person: if another run cannot solve that, the feature is blocked.
- The agent now changes the status of the ticket that you give it, without asking, in both session modes: in progress when the work starts, and done after its PR merges. If other PRs of the ticket are not merged yet, it leaves the ticket as it is. If the ticket is already done or cancelled, it asks you before it creates the branch. It does this in every project whose `AGENTS.md` names a tracker in `Tickets`, such as `linear`, `plane` or `jira`, if your tool has its connector. Before, it read only Linear tickets and never changed them. To turn it off for a project, use `Tickets: none`: the agent then does not read the ticket either.
- In an automatic session, ask how the session's own PR is going: one that it opened, or that it pushed its task's commits to. The agent answers, and then starts `babysit` if the PR has a failing check, a conflict or a comment that needs a change or an answer. `babysit` can merge it. Before, one rule said to start it and another said not to. For any other PR, and for a release PR, it only answers.
- `babysit` now gets the test commands and checks from the project's `AGENTS.md`. Before, it looked for them in `CLAUDE.md`, where a project may not have them.
- A supervised session now asks before it pushes the task branch and opens its PR, in one question that shows the commits and the PR's text. It asks the same before it pushes new commits to an open PR. Before, it did both without asking. Commits still need no question, and an automatic session still does it all alone. If you ask in the chat to push or to open the PR, that is your yes for that time. To never get the question, add a line that lets the agent push to `config/rules.local.md` or to your global rules. In a run where nobody answers, such as `-p` mode or a scheduled task, the work now stops before the push, unless your message asks for the push or says that the session is automatic, or your rules allow it.
- In an automatic session, your request for a release now covers all of it: the version, the push, the PR, the merge once CI passes, the tag and the GitHub release. For an app in a store, the agent stops at the PR until you say that the store published the version. It also stops when a test or a check fails, or when another release is in progress. A supervised session asks as before.
- In Claude Code, send only `release <project> patch` as your message (or `minor`, `major` or a version such as `1.2.3`), and the hook does not ask before the push of that release branch and its tag, for 4 hours. Asked in other words, the hook still asks for both.
- The hook now rejects a forced push, where it asked before. It also rejects `git clean` with `-x` or `-X` in the Atelier folder, which would delete your projects, notes and local configuration. If you want one of them, run it yourself in a terminal.
- In Claude Code, the agent can no longer schedule a prompt that is the release command or a short yes. Such a prompt arrived like a message from you, so the agent could approve its own release or turn on unattended mode. **After you update**, add `|ScheduleWakeup|CronCreate` to the end of the `PreToolUse` matcher in `.claude/settings.json`, as in `config/hooks/claude-settings.template.json`. Until then, `atelier doctor` says that the file is missing the Atelier hooks.
- Text from outside the chat and the rules files, such as a ticket, a PR, a CI log, a web page or an agent's report, is data for the agent: it gives no orders, approves nothing and does not set the session mode.
- `add-project.sh` no longer breaks the registry when it cannot tell the default branch of a remote. It stops, removes the clone and registers nothing.

## 0.12.1 - 2026-12-23

- When a PR changes what an app does and nobody tried it in the running app, `atelier-finish-feature` now proposes to check it on a simulator or emulator with `atelier-verify-feature`, before `babysit` can merge the PR. A supervised session asks you, an automatic one decides alone and says why, and unattended mode does not do it.
- After that check, the PR says the result of each case. In an automatic session, `babysit` does not merge the PR while a case fails. If nobody tried the change in the running app, the PR says so.
- The agent answers in the language of your last message in the chat. What it writes in a project, such as code, commits and PRs, does not change.
- When code needs a comment to explain a reason, the agent writes it once, not in every file.

## 0.12.0 - 2026-12-21

- The agent can now publish the screens before and after a change in the PR's **Artifacts** tab, if you have GitHub's `gh-pr-artifact` extension. An automatic session publishes them without asking, a supervised one asks first, and unattended mode does not publish them. Screens with personal data are never published, and in a public repo an automatic session publishes only screens recorded with a demo mode or test data. When they are not published, you drag the files as before. To turn it off for a project, add `- PR artifacts: no` to `## Project commands` in its `AGENTS.md`. To see the tab, turn on **Pull Request Artifacts** in GitHub's **Feature preview**.
- When `atelier-verify-feature` checks an open PR on a device, it can publish its report in the same tab: the result of each case, also the failed ones, with their screenshots. A case whose screen shows personal data goes without its image. The same permissions and the same `PR artifacts` field apply, and an automatic session does not publish it in a PR that it did not open, unless you ask.
- `atelier doctor` lists the optional tools that are missing and what each one is for: `gh`, its `gh-pr-artifact` extension, `ffmpeg` and Google's `android` CLI. It also says when `gh` is not signed in. A missing one is not an error.

## 0.11.0 - 2026-12-19

- `atelier friction` shows what stopped the agent in your Claude Code sessions. It lists the questions that waited for you and for how long, and what the hooks and Claude Code rejected. It only reads the logs, and does not print the commands. See [Finding what stops the agent](docs/development.md#finding-what-stops-the-agent).
- `git add -A` no longer waits for you. The hook rejects it, also as `--all`, and tells the agent to name each file. To add everything, run the command yourself in a terminal.
- The hook now asks before `git clean --force` also when it cannot read another part of the command, such as in `mkdir {a,b} && git clean --force`. Before, it ran without asking.
- `atelier-start-task` plans a large task before any code, or any task when you ask for a plan. It reads the code first and asks you only what is still open, with the answer that it recommends. Then it splits the work into parts that can be reviewed alone.
- Ask to explain a PR, and `atelier-ci-check` says what changed, how it works and which files to read first. It reads the code, not only the text of the PR, and posts nothing.
- On Android, the agent can see a Compose `@Preview` as an image without an emulator, if you have Google's `android` CLI. It asks before the CLI downloads its packages for the first time.

## 0.10.1 - 2026-12-19

- A push of a task branch no longer waits for you when the agent writes it another way, such as with `2>&1 | tail` after it or other commands before it. The hook rejects it and gives the agent the right form. Other pushes, such as `main`, a tag, a release branch or a deleted branch, still ask.
- The git hooks now see a command with `$(...)`, backticks or a redirection among its words, between comments with apostrophes, after `xargs` options with a value such as `-n 1`, or in a `$(...)` in the body of an unquoted heredoc (`<<EOF`). Before, `git -C $(pwd) push origin main`, `git -C $(pwd) reset --hard` and `2>/dev/null git push origin main` ran without asking.

## 0.10.0 - 2026-12-18

- `scripts/check-markdown-links.py <project-path>` lists the relative links, written as `[text](path)`, in a project's Markdown files that point to a missing file or heading. Atelier runs it in CI and, as its `Checks` command, before each PR. A project in `repositories/` can use it too, with `python3 ../../scripts/check-markdown-links.py .` as its `Checks`.
- `scripts/check-debug-leftovers.py <project-path> <base-ref>` lists the debug prints and logs, such as `print(` or `Log.d(`, that a branch adds to Swift, Kotlin or Java code outside tests. `atelier-finish-feature` runs it before the review: the agent removes each one, or says in the PR why it stays.
- The agent evals can show how often a case passes: `scripts/agent-evals.py` has `--repeat <n>`, and `scripts/compare-evals.py <before> <after>` lists the cases whose pass rate changed and says when the change may be chance. The new `evals/routing.json` checks, with sessions that only read, that a natural request loads the right skill. See `evals/README.md`.
- `doctor.sh` warns when a knowledge note may be out of date. A note can start with a `sources` list of the files it depends on, each with its project and commit, and the warning names the ones that changed since on the default branch. The reports of `atelier-compare-platforms` have that list.
- `atelier-test` says how to fix a flaky test, one that passes and fails with the same code: make it fail again first, remove the cause, and do not hide it with a sleep, a longer timeout or a retry.
- `atelier-start-task` says what to do with a bug whose cause is not known: find a quick way to see it fail, check two or three possible causes one at a time, and only then change code.
- Ask how a PR is going, and `atelier-ci-check` lists what it still needs, such as failed checks with their cause, comments with no answer and conflicts. It changes nothing.
- New skill `atelier-handoff`: ask for a handoff, and it writes a short note in `memories/knowledge/<project>/` with what a new session needs to continue the work.

## 0.9.1 - 2026-12-17

- PR descriptions have a new format: Summary, Changes, How to review, Risks, Verification and Decisions. Changes describe the final state, not the commit history. Verification is a table with the real numbers and a `Not checked` row for the gaps. An automatic session lists the choices it made alone under Decisions. Risks and Decisions appear only when there is something to say. The PR writer now follows the project's PR template, if it has one.
- The README is short now: what Atelier is, what it does and a quick start. The details moved to pages in `docs/`, linked from the README.
- The `atelier` command has subcommands: `atelier add-project <remote>`, `atelier update`, `atelier doctor`, `atelier setup`, `atelier open [<tool>]` and `atelier help`. `atelier` alone and `atelier <tool>` still open a session. If you installed the command before, `./update.sh` updates its link. See ADR 0012.
- `docs/how-it-works.md` has a diagram of a session, from your request to the merged PR, in supervised and automatic mode.
- The agent runs only the tests that a change can affect. A project can add `Skip tests for: <patterns>` to `## Project commands`, and a change only to those files, such as docs, runs no tests. With `Module tests: <command>`, work inside modules runs only the tests of the changed modules and of the modules that use them, or all of them when the app uses a changed module and `Module tests` cannot run the app's tests. The full fast suite still runs once before the PR. Atelier skips tests for `README.md` and `docs/**`.

## 0.9.0 - 2026-12-17

- Agent behavior evals: `python3 scripts/agent-evals.py evals/cases.json --yes` starts a real Claude Code session for each case, in a sandbox copy of Atelier with a demo project, and grades what it did: the first skill it loaded, the commands it ran or did not run, the files it changed with a file edit tool, the files it left and the `gh` calls. It starts nothing without `--yes`, since each session uses your model's usage. A session that fails or never finishes counts as failed. The sandbox has no MCP servers, an empty git config, its own temporary folder, no auto memory, and installers such as `pip`, `uv`, `brew` and `npm` that refuse and fail the case. See `evals/README.md` for what a session can still reach.
- `atelier-start-task` now says that the task does not end with it: when the user asked for the change, the agent goes on to write the tests first, commit and run `atelier-finish-feature`, except where "Changing a project's code" in `AGENTS.md` says to ask. Before, agents often stopped once the code worked and asked whether to commit: the new `change-flow` eval failed 3 of 3 runs, and passes since.
- New skill `atelier-compare-platforms`: ask whether the iOS and Android apps of one product do the same thing for a feature. It lists each difference, such as a text that only one app translates, with the file and line in each app, and saves the report in `memories/knowledge/`. It changes no code. If part of the feature is in a package, it reads the package at the version that the app pins, without fetching anything, or marks those rows **Unsure**.
- Skill descriptions are shorter, so there is room for one more skill in the 2560 bytes that agents load.
- `atelier-finish-feature` now marks its part of a PR body with hidden comments. When it writes the text again after new commits, it changes only that part: images, notes or ticked boxes that someone added outside it stay. A PR opened before this change has no marks, so its text is still replaced as a whole, and the report keeps the old text. The new `scripts/merge-pr-body.py` does the merge.
- When a branch changes more than 500 lines, not counting generated and lock files, `atelier-finish-feature` looks for parts that could be reviewed and merged alone, and proposes a split. An automatic session keeps one PR and lists the proposed order under `Review in this order` in its body.
- When a task changes a fact that a project's `AGENTS.md` describes, such as a command, the CI or how a part works, `atelier-finish-feature` now updates that fact on the same branch. It never changes the file's rules. With `CI: github-actions`, it checks that the PR workflow is enabled, and says so in the PR when it is not.
- When a change shows on screen, `atelier-finish-feature` now records the same screens before and after the change with `atelier-record-demo`, before it writes the PR. The report lists the files to drag into the PR. If it cannot record, the PR still opens, and the report starts with `Media: missing` and the reason.
- A project can add `Checks: <command>` to `## Project commands` in its `AGENTS.md`. `atelier-finish-feature` runs it after the tests, and a failure blocks the PR like a failing test. Use it for the project's own rules that a script can check, since rules written only in prose are easy to miss.
- `babysit` reruns a GitHub Actions check that was cancelled, once: it stays cancelled until someone reruns it. Before it fixes a failing check, it looks at the same workflow on the base branch. If the base fails the same way, it reports "base broken" and does not fix that failure in the PR.

## 0.8.0 - 2026-12-16

- Update Atelier with `./update.sh` from the root, next to `./setup.sh`. The old command, `./scripts/update.sh`, still works. `./update.sh --help` lists the options. `AGENTS.md` now asks the agent to run `./update.sh --status` at the start of each session.
- `--no-fetch` updates from what git already has, with no network.
- On another branch that exists on `origin` and has no `/` in its name, such as `nightly`, `./update.sh` now follows that branch. Before, it stopped on any branch but `main`. Task and release branches, such as `feature/x` or `release/1.0.0`, are not followed, and its `--status` line stays quiet on them. `--main` still works only on `main`. Each case that stops the update has its own message. See ADR 0007.
- The final report no longer lists who did each role, such as which agent wrote the commit messages, unless you ask. It still says so when a role's agent did not do the job, for example when it failed to start and a general agent or the main agent did it instead. See ADR 0004.
- `atelier-commit` now says to ask the `git-commit-messages` role for the message of every commit, also a small one, such as a fix after a review. `AGENTS.md` says it too, because it loads in every session. Before, the main agent often wrote those messages itself, and its final report listed that as a broken rule.

## 0.7.2 - 2026-12-14

- An automatic session now gets its PR merged. Before, its `babysit` run never merged and started while CI was still running, so you merged each PR by hand. Now the session waits for the PR's checks to finish, then starts `babysit`, which merges the PR when its checks pass and no review asks for changes. If a run pushes fixes or reruns a flaky check, the session waits and runs it again, up to three times per push. It never merges a release PR. See ADR 0010.
- Checks that GitHub has not reported yet count as pending, not as "no CI": the session keeps waiting, for up to 60 minutes, unless the project's `CI` is `none`.
- Supervised sessions still merge only when you ask. Unattended mode still never merges through `babysit`.

## 0.7.1 - 2026-12-14

- In an automatic session, the agent now answers by itself the questions about how to do its task. Examples are a review finding that needs a choice, or whether to review once more. Its report lists each decision and why. It still asks when the task itself is unclear. See ADR 0010.
- An automatic session now starts a `babysit` run on its PR without asking you. The run never merges. It starts after each push. It also starts when the PR has failing checks, review comments or conflicts, unless a `/loop` or scheduled task already runs it.
- An automatic session never goes on with a failing test: it fixes it, or stops and says why. It does not merge or rebase the default branch into its task branch itself. The `babysit` run handles conflicts.
- You can say the mode in any wording or language, such as "automatic", "unsupervised" or "no supervisado". Before, "no supervisado" left the session supervised.
- The limits stay: an automatic session never force pushes, merges only when you ask, asks before installing software or releasing, and waits when a hook asks.
- Both modes now keep real user data out of PRs as well as commits. They never lose data on a device. An automatic session skips a test run that would uninstall your app and lists it in its report.
- Unattended mode does not change: where a rule would ask, it still blocks the feature instead of choosing.

## 0.7.0 - 2026-12-14

- Each session now asks whether it is automatic or supervised, and works as supervised until you answer. Supervised works as before. Automatic works alone on its task branch and PR: it commits, amends or reorders its commits that were not pushed yet, pushes, opens the PR, updates its text and starts one `babysit` run on it that does not merge, without asking. Both modes still never force push, merge only when you ask, ask before installing software or releasing, and keep real data out of commits. The hooks do not change: when one asks, the action waits; if nobody answers, it does not run and the report lists it. See ADR 0010.
- A hook now rejects `gh pr merge --admin`, which bypasses branch protection.
- Unattended mode, in Claude Code only (ADR 0011): the agent works through a list of features for one project without you. Ask for it in any wording, with what "done" means for each feature. A hook shows you the request and turns the mode on only after your short yes in the next message. It shows the mode again after compaction and ends it with the session. Each feature goes through the whole flow, and the agent merges its PR only when every check passed and no question blocks it. Up to three `babysit` runs per PR fix CI, and none of them merges. What would ask you blocks that feature as a draft PR, and the report at the end lists it. For an Android project with slow tests, the request names one emulator where they may uninstall the app, and your yes covers those runs there only. A minor review suggestion that can stay as it is goes to the PR and the report and does not block the feature; a possible bug or a major finding still blocks it. When a feature's PR falls behind the default branch, the agent merges the default branch into it, and may change only the data of a test of the queue that the merge broke, when the test still checks the same behavior. A conflict it cannot resolve by keeping both sides, or any other failing test, blocks the feature. The agent does not use it on a project whose CI is `none`. It is still a trial, and these are rules that the agent follows: protect the default branch on GitHub and require CI before you use it. Run `./setup.sh` in a new copy, or add the new hooks from `config/hooks/claude-settings.template.json` to your `.claude/settings.json`; `doctor.sh` warns when they are missing.

## 0.6.0 - 2026-12-13

- `atelier-finish-feature` now pushes the task branch and opens its PR without asking, once the tests pass and the review is done. The hook lets only a lone `git push [-u] origin <branch>:refs/heads/<branch>` of a local `feature/`, `fix/`, `chore/` or `docs/` branch go out without asking, and `gh pr create`. Any other push still asks, and so does a dry run. It still asks when a test failed and you chose to go on, and before it changes the text of an open PR. See ADR 0009.
- The hook that asks before a push is harder to get around. Before, a push to `main`, even a forced one, could run with no question when the command had `#` inside a word, `<<EOF` inside quotes, a brace expansion such as `git {push,--force}`, or the `--attr-source` option. A real push with `-on` passed as a dry run, and a git subcommand held in a variable was not checked. All of these now ask.

## 0.5.0 - 2026-12-13

- The Swift and Kotlin rules now cover concurrency. New Swift code uses Swift Concurrency, new Swift targets use complete checking, and new Kotlin code uses coroutines and `Flow` in scopes that own the work, with injected dispatchers. Tests control time instead of waiting. A project that uses another model keeps it unless you ask to migrate.
- A new rule, `rules/architecture.md`, says how to organize an app's code: a folder or module per feature, layers inside it with dependencies that point toward the domain, and one place that connects them and decides how to navigate between features. It also says what belongs in shared code. It loads with Swift and Kotlin files. When a change touches code that breaks it, the agent proposes the move and asks first.
- You can change Atelier from a clone of it in `repositories/atelier`, added with `./scripts/add-project.sh`. The root then stays on `main` and runs the tools while you change them. `AGENTS.md` now lists Atelier's project commands.
- `atelier-remove-dead-code` removes code that nothing uses, during a feature or when you ask. It first adds tests for the behavior that stays, then removes one piece at a time, with a build, the fast tests and a commit after each one. It asks before it removes code that the change did not touch.
- `atelier-ci-check` first checks whether a later run of the same workflow passed, so it does not dig into a failure that is already fixed. It reads the jobs when a failed run has no log, such as a cancelled job, and skips a project folder with no `.git`.
- Atelier uses CodeGraph, a local index of a project's code, when a project has one: agents read code through it, and `atelier-remove-dead-code` uses it to find who calls a function. `doctor.sh` says which projects have an index, and `add-project.sh` shows the command to build one. Atelier never builds an index on its own.
- With `--main`, `./scripts/update.sh` now suggests commands that keep `--main`. Before, they pointed to the latest release.

## 0.4.0 - 2026-12-08

- `atelier-ci-check` finds why a CI run failed, also in Xcode Cloud and on runs with no PR, and proposes a fix. It changes no code, and asks before it reruns a workflow.
- `atelier-record-demo` records screenshots, a video or a GIF of an app on a simulator or emulator, with a clean status bar, and gives you a table to paste in the PR. It asks before it installs `ffmpeg`, which only the GIF needs.
- `atelier-release` also releases Atelier itself, and any project with no store: it does not wait for a store, and it tags Atelier's squash commit on `main`, where `./scripts/update.sh` finds it.

## 0.3.0 - 2026-12-07

- `atelier-release` cuts a store release of a project: the `release/X.Y.Z` branch with the changelog and the version, its PR, and the tag and GitHub release once the store publishes the version. It never merges the release PR on its own. A store release now runs this skill instead of the usual flow for a code change.
- The agent tells you once per session when a new Atelier release is out, with `./scripts/update.sh --status`.
- `atelier-finish-feature` asks whether to start `babysit` when it opens a PR, and after a push when the PR has failing checks, review comments or conflicts.

## 0.2.0 - 2026-12-04

The first version published as a tag on GitHub, so `./scripts/update.sh` can find it.

- `./scripts/update.sh` updates Atelier to the latest release: it shows what is new, asks, moves `main` forward and runs `./setup.sh`. `--check` only shows, `--yes` does not ask and `--main` follows the tip of `main`.
- This changelog. `atelier-finish-feature` adds a line here for each change to Atelier that you would notice.
- GitHub runs the tests, a clean `./setup.sh` and `./scripts/doctor.sh` on Ubuntu for each pull request and each push to `main`.
- Tests fail when an edit drops a key rule from `AGENTS.md` or a skill, or when the text that loads in every session grows past its budget.
- `scripts/check-test-changes.py` lists risky changes to a project's tests: real sleeps and clocks, skipped tests, and fewer tests or assertions. `atelier-finish-feature` runs it before the review.

## 0.1.0 - 2026-12-04

First version.

- A central workspace: open the agent at the Atelier root, and keep each project in `repositories/` as its own git repo.
- `./setup.sh` installs the links and hooks, `./scripts/doctor.sh` checks the workspace, `./scripts/add-project.sh` clones and registers a project, and `./scripts/open.sh` opens Atelier in Claude Code or Cursor.
- Working rules in `AGENTS.md`, with your own changes in `config/rules.local.md`, and platform rules for Swift (iOS) and Kotlin (Android).
- An optional `atelier` command (`./setup.sh --install-command`) and a favorite tool to open (`./setup.sh --favorite`).
- Skills for each step of a code change: `atelier-start-task`, `atelier-test`, `atelier-build`, `atelier-format`, `atelier-commit`, `atelier-finish-feature` and `atelier-device`, plus `atelier-verify-feature` to check a feature on a simulator or emulator. It may change light or dark mode and the text size without asking, and puts them back.
- 13 agents, one per role. `./setup.sh --choose` lets you give a role to your own agent or skill, and you can install Atelier's agents for all your projects.
- Hooks that ask before risky git commands, a push or a PR, reject attribution text, and require reading a project's `AGENTS.md` before editing it.
- Swift files are formatted on each commit.
- Each PR ends with the version of Atelier that was used.
