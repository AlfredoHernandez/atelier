# Trials

What the trials on real tasks showed, phase by phase, and what was not tried. The phases and when each one is done are in [the plan](plan.md#12-phases).

## Phase 3: v1 skills on iOS

Phase 3 was marked done on 2026-11-26. What its trials on an iOS project showed:

- The plain request ran from the new branch to the question about the PR in the Claude Code CLI, and in the Cursor CLI with Grok 4.7 (the model the user reported). No trial in the Cursor app passed.
- Not every role rule was followed. In Claude Code, some commit messages did not come from the `git-commit-messages` role, and the run said so. In the later Cursor trial, general agents did role jobs, and some role agents were not tried first.
- With Composer 2.5, earlier Cursor runs skipped parts of the flow, such as the failing test first, the review or the commits. Composer 2.5 was not tried again with the latest rules.
- A second change in the same session was only tried in Cursor. After it, the PR text was not written again.
- Some rules came after the last trial and have not been tried, such as writing the PR text again after new commits, and skipping an agent's start after a model error.
- The publishing hook was not fully checked in a tool. See "Verified" and "To be verified" in [ADR 0003](adr/0003-hooks.md).

See "Verified" in [ADR 0004](adr/0004-agent-roles.md) for the trials.

## Phase 4: Android

Phase 4 was marked done on 2026-12-02. It covers Android only: KMP is left out of the first stable version (see "Decisions" in [the plan](plan.md#14-decisions)). The flow ran on Android in Claude Code and in the Cursor app (Grok 4.7). The rule changes made after the last Cursor run, such as the clearer failing test first, were not tried again. Trials on Android (2026-12-02):

- A first Android project went through the flow in Claude Code, and then in the Cursor app. The Cursor run broke rules: it installed a library with `pip` without asking and did not report it, it wrote a test that only compared a constant with its own value, and a general agent approved that test in review. Rules for these cases were added and reviewed, but they were not tried in Cursor again.
- Two real apps, one iOS and one Android, went through the flow in Claude Code with two tasks each: removing a shared contract, and a periodic refresh of the home screen. From the plain request to the question about the push, the flow ran with the right roles. The agents reported what failed first, listed the gaps, and installed nothing. Some of those first failures were only compile errors, and some changes made after a review had no failing test, because they changed no behavior. The reviews found real bugs, and each was fixed with a failing test first. A review of a task was also reported as not repeated after its last fix.
- When tests failed, the run checked whether they also failed on the default branch before blaming the change. The first task said so in its PR text. The second task said it in its final report, and its PR text was not written yet.
- The Android project's `AGENTS.md`, written before the first task, said that CI runs on pull requests, but that workflow was disabled on GitHub. The run found it and ran the checks by hand. When writing `AGENTS.md` for a project, check whether its CI is enabled.
- Small slips: the first PR text came before the CI check and was wrong until fixed. The final report of the first task did not say what the formatter did. To compare tests with the default branch, the run switched branches in the project's checkout without first checking that it was clean.
- The two apps then went through the flow in the Cursor app (Grok 4.7, medium effort), with one task each: show when the dashboard report was updated. It asked for no extra permission, because the request asked for the PRs. It used general agents for the roles whose models were not available, added almost no comments, and looked at the screenshots it recorded. On Android it wrote the test and the code together and never saw the test fail. It also ran a script that would `pip install` a library without asking, though the library was already there. Cursor added a "Made with Cursor" line to the Android PR text by itself, so a hook cannot catch it. The rule about a failing test first was made clearer after this run, and was not tried again.
- Not tried: the Cursor app with the latest rules, a rule for a slow test that must fail first, and a check by eye of a change in how something looks. The home screen refresh was not seen on screen.

## Phase 5: v2 skills

### `atelier-verify-feature`

Phase 5 started on 2026-12-02 with `atelier-verify-feature`, after three checks by hand in Claude Code (Android and iOS):

- An Android app, a merged PR that adds a caption: English, Spanish and offline passed, in a demo mode and with a real account. Comparing it with the iOS app found a name that was not translated. It was fixed with a failing test first.
- The iOS app, the same caption: English and Spanish passed. The offline case was not verified: a simulator uses the Mac's network.
- A second iOS app, a bottom sheet with a search: 9 cases passed, including some that its PR had not checked. Dark mode showed labels that may have low contrast.

The skill was written from those checks. It first ran on a real task the same day, in Claude Code on iOS, from a plain request to check a merged PR on the simulator, with no skill names:

- It loaded `atelier-verify-feature` and `atelier-device`, built the merge commit, used a demo mode, said which app version it replaced, and left the project on its default branch. 4 cases passed and 3 were not verified, each with its reason.
- It said that the demo data would give the same result with the old code, so the run did not prove the fix. The skill now asks for that check.
- It saw a doubt outside the cases and did not ask whether to look into it. The skill now asks for that too.
- Not tried: these two changes, Cursor, and Android.

A change in how something looks then went through the flow in Claude Code on iOS. It wrote no test, said that the project has no screenshot tests, and looked at the screen before and after. It switched the simulator to dark mode without asking and did not note which mode it had. Switching the appearance now needs no permission, but the agent notes it and puts it back.

A second change in the same session, after the PR was open, stayed on the same branch and asked for a new PR text, as the flow asks. To see large text, it changed the simulator's text size without asking. The rule now covers any setting that changes how the device shows things, such as the text size. Not tried: noting and putting back these settings, and Android.

Phase 5 counts `atelier-verify-feature` as used on a real task.

On 2026-12-21 the skill got a step to publish its report in an open PR, written after `atelier-record-demo` published screenshots in three PRs.

The step ran the same day in an open PR of an Android app that another session had opened, in a private repo, in Claude Code, after the user asked in the chat to try the report there. The PR fixed coins lost when the screen closes during an ad:

- The report was published at the first try, in 6 seconds, with its 4 images and on the commit that was built. 3 cases passed and 2 were not verified, each with its reason.
- The build of the default branch gave the same results in the cases that leave the app. So the run did not reproduce the bug, and the report says that it does not prove the fix.
- The debug build keeps its coins in memory and starts at 1000 each time. For a moment that looked like the bug. Reading the code explained it.
- The PR said that nobody had tried the change on a device, but the flow had not proposed it. `atelier-finish-feature` now does.

Not tried: that proposal, a supervised session, a case with personal data, a second run that replaces the report, iOS and Cursor.

### `atelier-release`

`atelier-release` was added on 2026-12-05. It was written from releases made by hand on two apps, one iOS and one Android: four versions each, and a fifth one in progress. Those releases showed:

- Each project keeps its own release rules: where the version lives, and whether a push of the release branch publishes the app. On Android, the version came from the branch name, and a second push would publish the same version code again.
- Both projects' rules tag the merge commit on the default branch. The user's global rule tags the head of the release branch. The project's rules win, so the skill reads them first.
- A release PR from a feature branch was closed and opened again from a `release/` branch.

Not tried: the skill on a real release, Cursor, and the step after the store publishes.

On 2026-12-07 the skill released Atelier 0.3.0, in Claude Code. It read ADR 0007 before it tagged, so the tag went on the squash commit on `main`. It asked for the version, and for permission to push, merge and tag. Atelier has no store, so the skill had no step for it: the PR text said so by hand, and the wait was skipped. The skill now names Atelier's paths, tests and tag commit, and skips the wait when there is no store. Not tried: an app release, Cursor, and these new lines.

### `atelier-record-demo`

`atelier-record-demo` was added on 2026-12-07. Screenshots had been added by hand to about 16 PRs of two apps, one iOS and one Android, often side by side at a width of 300. No video had been made by hand: the user asked for video and GIF anyway. `ffmpeg` is only needed for the GIF, so the skill asks before it installs it. The skill had the user drag the files into the PR.

On 2026-12-21 its steps recorded a change of an iOS app before and after, in light and dark, in Claude Code. The four screenshots went into the PR with GitHub's `gh-pr-artifact` 0.5.1, then a public preview, in 7 seconds. In that private repo, the artifact and an image gave a 404 without a GitHub session. The steps to publish were written after this trial. A test ad covered a screenshot twice, and looking at each one found it. Publishing again with the same name made version 2 of the same artifact, also after the merge.

The same day the new publishing steps ran in two PRs of an Android app, in an automatic session in Claude Code. Each artifact was published at the first try, with all its images, and its link went into the PR's text before `babysit` merged it. In the first PR, changing to dark mode closed part of the screen, and looking at the screenshot found it.

On 2026-12-31 the user asked for a video in the PR of a change that moves, and to delete it from the computer once the PR has it. The `ffmpeg` commands that look at a video and make a smaller copy ran on generated videos, not on a recording of an app. On one with an animation of 0.3 seconds, two frames of each second did not show it, so the skill also looks at 20 frames of each second around it.

Not tried: a supervised session, the `PR artifacts` field that turns publishing off, a public repo, a video in an artifact, deleting it after that, a new version of an artifact that keeps a deleted video by its link, a publish that fails halfway, Cursor, and `gh pr edit --attach`, which in `gh` 2.102.0 puts images in the PR's text with no extension.

### `atelier-ci-check`

`atelier-ci-check` was added on 2026-12-08. An internal build workflow on Android had failed about 7 times on the default branch, and an iOS release build had failed in Xcode Cloud. The `babysit` role already fixes a failing GitHub Actions check on an open PR, so the skill only finds the cause, and covers what `babysit` does not: Xcode Cloud, runs with no PR, and a diagnosis with no change. Xcode Cloud writes its errors and failed tests to the GitHub check, where `gh api` reads them. Its full log is only in App Store Connect. The budget of skill descriptions went from 2048 to 2560 bytes, to make room for it.

The same day it ran on real failures in Claude Code, from a request to try it, with no failure named. It listed the latest failures in each project of the registry:

- Atelier's CI had failed on a feature branch because `AGENTS.md` reached 100 lines. The skill found the cause in the log, but the next run on that branch had passed and its PR was merged. The skill now checks for a later passing run before it reads a failure.
- The Android internal build had last failed in October: a job cancelled after 15 minutes, with no failed step, so the failed log was empty and the cause could not be read. Every run since late November had passed. The skill now reads the jobs when the log is empty.
- An empty folder in `repositories/`, not in the registry and with no `.git`, made `gh` list Atelier's runs as if they were that folder's. The skill now skips a folder with no `.git`, and says so.

Not tried: the new checks on a real run, Xcode Cloud (no iOS project had a failing check), and Cursor.

### `atelier-remove-dead-code`

`atelier-remove-dead-code` was added on 2026-12-08, at the user's request in the chat, before the task was done by hand 2 or 3 times. It runs during a feature, for the code that the change left unused, or on a request, for a scope that the user names. A search for the name is not enough on iOS and Android: storyboards, selectors, XML layouts, dependency injection and keys saved on disk use code by name, so the skill lists those checks. Tests for the behavior that stays come first. They pass before the removal, because removing dead code changes no behavior: this is the one case where a new test does not fail first. Not tried: the skill on a real task, and Cursor.

On 2026-12-09 it ran on Atelier itself in Claude Code, at the user's request. It removed an unused import and an unused test helper, with the full suite after each step, and kept 4 imports that look unused but change the import path when they load. Three lessons went into the skill:

- A first script to count names had a bug and reported every name as unused. The skill now checks a search on a name that is known to be used.
- Imports that run code when they load, and tests that the runner finds by name, were missing from the checks. So were scripts and docs that name a file by its path.
- Atelier has no build. A `Build` of `none` is now skipped instead of asking.

On 2026-12-09 it also ran on an iOS and an Android project in Claude Code, on the whole project, with the build and the fast tests after each step. Both were almost clean. On iOS it removed an unused import and an empty color. On Android it removed the template's colors, its commented-out code and a repeated activity label. In both, the `code-review` role approved the removals and found what the search had missed:

- On Android, an unused import stayed. The search relied on the Kotlin compiler and Android Lint, and neither reports one. The skill now checks the imports of every file.
- On Android, the activity also repeated the application's theme, and the manifest declared a namespace that it did not use. Four libraries had no direct use. The skill now looks for repeated settings and unused dependencies, and keeps the dependencies as Unsure.
- On iOS, the empty color was first kept because it "may be used by name". No build setting named it. The skill now does the check that settles a doubt, and says what it could not check.
- Lint failed on an error that was not dead code, but its report was complete. The skill now reads the report.

The review of these changes compiled two Swift files, only one of them with the import that both needed. The build passed. So the skill does not take a passing build as proof that a Swift import is unused.

Not tried: the new checks on a real run, a project with a lot of dead code, a removal that needs a new test first, a run during a feature, and Cursor.

### Not recorded yet

`atelier-compare-platforms` (added on 2026-12-17), `atelier-handoff` (added on 2026-12-18, and changed on 2026-12-27 to write for a person) and `atelier-memory` (added on 2026-12-27) have no trial written here.
