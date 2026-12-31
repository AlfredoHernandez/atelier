# How Atelier works

For a diagram of the parts, see [Architecture](architecture.md).

## How a code change works

Ask for a change in a project in your own words, without naming skills. `AGENTS.md` asks the agent to create the branch, write the tests first, commit each change, and format, test and review. Asking for a change also asks for its commits. Then it pushes the task branch and opens the PR: a supervised session asks you first, an automatic one does not. The PR text ends with the version of Atelier that made it, taken from Atelier's git tags, such as `v0.1.0`, or `v0.1.0-3-gabc1234` for 3 commits after that tag. These are instructions: the agent may not follow all of them. Only the [hooks](hooks.md) are checked by a program.

## Which tests run

The agent runs only the tests that a change can affect. Two optional lines in `## Project commands` of a project's `AGENTS.md` tell it how:

```markdown
- Skip tests for: `README.md`, `docs/**`
- Module tests: `./gradlew :<module>:testDebugUnitTest`
```

In a Swift project with local packages, `Module tests` can be `` `swift test --package-path <module>` ``.

- `Skip tests for`: a change whose files all match these patterns runs no tests. The patterns are git glob pathspecs from the project root: `docs/**` covers subfolders, `docs/*` does not. List only files that no test or build reads.
- `Module tests`: while you work, the agent runs the tests of the changed modules and of every module that uses them. It puts each module's path, such as `core:network`, in place of `<module>`. If the app uses a changed module and `Module tests` cannot run the app's tests, such as an Xcode app target, or the agent is not sure, it runs all the fast tests.
- Before the PR, the full fast suite still runs once, unless the whole branch matches `Skip tests for`. CI runs everything.

## Session mode

```mermaid
flowchart TD
    start([You open a session]) --> ask[Agent asks:<br/>automatic or supervised?<br/>Supervised until you answer]
    ask --> request[You ask for a change<br/>in your own words]
    request --> branch[Create the task branch]
    branch --> tests[Write the tests first,<br/>then the code]
    tests --> commit[Commit each change]
    commit --> finish[Format, test and review,<br/>then fix the findings]
    finish --> mode{Mode?}

    mode -- Supervised --> askpush{Agent asks whether<br/>to push and open the PR}
    askpush -- No --> local([The commits stay<br/>on your computer])
    askpush -- Yes --> pr[Push the branch<br/>and open the PR]
    pr --> question[Agent asks whether<br/>to start babysit]
    question --> you[You decide: babysit,<br/>more changes or merge it yourself]

    mode -- Automatic --> autopr[Push the branch<br/>and open the PR]
    autopr --> wait[Wait for the PR checks]
    wait --> babysit[babysit fixes failing checks,<br/>valid comments and conflicts,<br/>and answers the comments]
    babysit --> ready{Checks pass and<br/>no comment pending?}
    ready -- Yes --> merge([babysit merges the PR])
    ready -- "No, it pushed a fix<br/>(at most 3 runs)" --> wait
    ready -- "No, nothing left to fix<br/>or 3 runs done" --> open([PR stays open,<br/>the report says why])
    merge --> more{Another task<br/>in your list?}
    open --> more
    more -- Yes --> branch
    more -- No --> done([Report])
```

At the start of each session, the agent asks whether it is automatic or supervised, and works as supervised until you answer. Supervised commits on the task branch without asking, and asks before what leaves your computer or cannot be undone easily: the push and the PR in one question, publishing screenshots, `babysit`, a merge, a release and deleting a branch. The task's ticket is the exception: neither mode asks before it creates it or changes its status, as `atelier-start-task` below says. In a run where nobody answers, such as `-p` mode or a scheduled task, the work stops with the commits on your computer. Automatic works alone on its task branch and PR: it pushes and opens the PR, amends or reorders its commits that were not pushed yet, updates the PR text and, once the PR's checks finish, starts `babysit` on it without asking, up to three runs. It answers by itself the questions about how to do its task, and lists each decision and why in its report. `babysit` answers the PR's comments from your GitHub account, and merges the PR when its checks pass, no review asks for changes and no comment is pending. Neither mode force pushes, merges anything else without your request, installs software without asking, releases without your request, or changes what the hooks do. When a hook asks, the action waits; if nobody answers, it does not run and the report lists it. See [ADR 0010](adr/0010-session-mode.md).

An automatic session can go through a list of tasks alone. Name the tasks in the chat, or ask it to work through a plan or a group of tickets, for example: "Do ABC-4, ABC-5 and ABC-6". Each task gets its own branch and PR, one after another. A task that is not clear or cannot go on is skipped, with the ones that depend on it, and the report ends with all the questions together. If you ask for one task of a longer list, such as "Start ABC-4", the session does only that one. It should ask at the start whether to go on with the rest, but in trials it mostly asked at the end. So, to wait less, name all the tasks that you want in your first message. Your next message can change the list at any time.

## Skills

- `atelier-start-task`: picks a project from the registry, reads its `AGENTS.md`, updates the default branch and creates the task branch. For a large task, or when you ask for a plan, it first reads the code, asks you what is still open and splits the work into parts that can be reviewed alone. It saves the plan in `memories/knowledge/`. If you give it a ticket and `Tickets` in the project's `AGENTS.md` names a tracker, such as `linear`, `plane` or `jira`, it reads the ticket and sets it to in progress. `atelier-finish-feature` sets it to done after the merge. If you give it no ticket, it creates one before the branch, for every task that ends in a PR, and shows you its link before it starts to work. For that, the `Tickets` line must say where new tickets go, such as `Tickets: plane, project ABC` or `Tickets: linear, team Mobile`: without the place, a supervised session asks you once, an automatic one creates no ticket, and `doctor.sh` warns. A ticket has a Goal, a Problem, a "Done when" list that can be checked, what is out of scope, and the decisions with who made each one. In a supervised session, the agent first reads the code and asks you what the request leaves open, in rounds of up to four questions with a recommended answer. Add `Ticket review: no` to the project's `## Project commands` to skip the questions: the agent then chooses and marks each choice as its own. An automatic session never asks them. You can also ask for a ticket alone, or to refine one that exists, such as "refine ABC-5". All of this needs the tracker's connector in your tool. With `Tickets: none`, no ticket is read, created or changed.
- `atelier-commit`: saves the work as atomic commits, with messages from the `git-commit-messages` role.
- `atelier-build`: builds a project and fixes compile errors.
- `atelier-test`: runs the fast tests first. The slow ones, only before the PR.
- `atelier-format`: formats only the changed files.
- `atelier-finish-feature`: formats, tests and reviews, then pushes the task branch and opens the PR, with your permission in a supervised session. The review is `light`, `balanced` or `strict`: `Review` in the project's `## Project commands` sets the level of the project, and `Light review for`, `Balanced review for` and `Strict review for` list the files that get another one, such as `Strict review for: hooks/**`. A file in no list that matches `Skip tests for` gets `light`. The highest level of the changed files wins, a level that you name in the chat wins over all, and the PR's text says which one ran and why. The reviewer gets the ticket as it is, when the project has a tracker, and says for each point of its "Done when" whether it is met; without a tracker, it gets your request in your own words. The reviewer may run small experiments and the fast tests in a temporary copy, never in the project, and on a device only if it was given one. After a round with a blocker or a major finding, a second round reviews only the fixes. Before the push, the agent compares each claim of the PR's text with its source, such as the diff, the test output and its list of which tests failed first. If nobody tried the change in the running app, it proposes to check it with `atelier-verify-feature`. It never merges the PR itself: in an automatic session, `babysit` merges it once it is ready.
- `atelier-device`: reserves a simulator or emulator for one session with `scripts/device.py`, so that two sessions never use the same one. If the one you want is busy, it uses another free one of the same model and system, or creates one named `Atelier ...`, without asking. At the end it shuts down what it booted and deletes only the ones it created. `python3 scripts/device.py list ios` (or `android`) shows which session uses each one. If a session ends without that last step, such as after a crash, its created device stays: delete it with `python3 scripts/device.py release --session <id>`, with the `session` that the list shows. It still asks before it downloads a system.
- `atelier-verify-feature`: walks through a feature on a simulator or emulator and writes a pass or fail report with screenshots. It changes no code. When it checks an open PR, it can publish the report in the PR's **Artifacts** tab, with the same extension, permissions and `PR artifacts` field as `atelier-record-demo`.
- `atelier-compare-platforms`: compares one feature in the iOS and Android apps of one product, row by row: screens, texts and translations, states, rules, data, flags, analytics and accessibility. It lists each difference with the file and line in each app. It changes no code.
- `atelier-ci-check`: finds why a CI run failed, in GitHub Actions or Xcode Cloud, and proposes a fix. It changes no code and asks before it reruns a workflow. For a failing GitHub Actions check on an open PR, it suggests `babysit`. Ask it how a PR is going, and it lists what the PR still needs without touching it. In an automatic session, if the session opened that PR or pushed to it, and it has a problem, `babysit` starts after the answer. It never does for a release PR. Ask it to explain a PR, and it says what changed, how it works and which files to read first, from the code.
- `atelier-memory`: keeps one file for each project, `memories/knowledge/<project>/MEMORY.md`, with its links, the repos it works with, what was learned and the tasks that are open. Each session reads it before it works on the project, so you do not say the same things again. Ask it to remember, forget or show something, or to continue a task. It also writes, without asking, when a task starts, when you give or correct a fact, when you say that you stop, after a commit that closes a choice or records a failed try, when a task is blocked or skipped, after the push and after the merge. An entry that starts with `(private)` never goes into a commit, a PR, a ticket or a handoff. The file stays on your computer.
- `atelier-handoff`: writes a note about the state of a project that you can give to another person. It leaves out secrets, findings that are not fixed and private links, and it expires after 7 days.
- `atelier-remove-dead-code`: removes code that nothing uses, during a feature or when you ask. It adds tests for the behavior that stays first, then removes one piece at a time, with a build, the fast tests and a commit after each one. It asks before it removes code that the change did not touch.
- `atelier-record-demo`: records screenshots, a video or a GIF of the app on a simulator or emulator, or screenshots of the windows of a macOS app, to add to a PR. The PR of an app says in a `Media:` line what it has, or why it has none. With GitHub's [`gh-pr-artifact`](https://github.com/github/gh-pr-artifact) extension, it publishes them in the PR's **Artifacts** tab: without asking in an automatic session, and with your permission in a supervised one. Before a PR, the agent adds a video when a still image cannot show the change, such as an animation or a new screen. Once the artifact has the link of a video, the agent deletes the local copy, and keeps the screenshots. When it does not publish them, you drag the files into the PR, and the videos stay on your computer. To stop the agent from publishing them for a project, add `- PR artifacts: no` to `## Project commands` in its `AGENTS.md`. Dragging a file into the PR also uploads it to GitHub. The tab is a GitHub preview, and not everyone may have it: each person turns it on in their profile menu, under **Feature preview**, **Pull Request Artifacts**.
- `atelier-release`: makes the `release/X.Y.Z` branch with the changelog and the version, and opens its PR with your permission. Once the store publishes the version, or once its CI passes for a project with no store such as Atelier, it tags the release and creates its GitHub release. In a supervised session it asks before it pushes, merges and tags. In an automatic session, your request covers all of it: with no store it goes on to the GitHub release, and with a store it stops at the PR until you say that the version is published. Send only `release <project> patch` (or `minor`, `major` or a version such as `1.2.3`) as your message, and the publishing hook does not ask for that branch and its tag either, for 4 hours. See [ADR 0013](adr/0013-release-on-request.md).

The `atelier-` prefix keeps a personal skill with a common name, such as `build`, from hiding Atelier's one.

Each project's commands come from its `AGENTS.md`.
