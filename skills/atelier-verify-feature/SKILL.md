---
name: atelier-verify-feature
description: Walks through a feature of an Atelier project on a simulator or emulator, case by case, and writes a pass or fail report with screenshots. Use it when the user asks to check a feature, a fix or a PR on a device, or to see a change on screen.
---

# Verify feature

Check by hand, on a device, that a feature does what it should. Write a report that says for each case: pass, fail or not verified, and why.

This skill changes no code and makes no commits. If you find a bug, report it and ask before you fix it.

## 1. Know what to verify

Follow "Working on a project" in Atelier's `AGENTS.md`.

Make the list of cases:

- From a pull request: read its text with `(cd <path> && gh pr view <number> --json state,body,headRefOid,mergeCommit)`. Take each use case that shows on screen. Add the cases that the text says nobody checked.
- From the user's words: one case per behavior they named.

For each case, read the code that shows it. Find what the case needs: a demo mode or a real account, the network, a language, a time of day, or a state that only a failure creates. Find what makes the state appear. For example, an offline banner may need a failed fetch, not only a lost network.

For a bug fix, check whether the data you will use would make the old code fail. If the old code would show the same screen, the case shows that nothing broke, but it does not prove the fix. Look for data that does, such as a real account or a record with another date. If there is none, say so in the report.

If a case needs something you cannot get, mark it "not verified" now, with the reason. Do not wait for time to pass: no `sleep`.

## 2. Get the build

Verify the code the user means: an open PR, a merged one, or the default branch. Every git command uses `git -C <path>`.

1. Note the branch you are on. You switch back to it at the end.
2. Before you switch, the working tree must be clean. If it is not, ask. If the current branch is not the default one, ask before you leave it: it may be work in progress.
3. Get the code:
   - The default branch: `git -C <path> fetch origin`, then switch to it and `git -C <path> pull --ff-only`.
   - An open PR: `git -C <path> fetch origin pull/<number>/head`, then `git -C <path> switch --detach <headRefOid>`.
   - A merged PR: `git -C <path> fetch origin`, then `git -C <path> switch --detach <mergeCommit>`.
4. Say which commit you built.

Reserve and boot the device with the `atelier-device` skill. Release it at the end, in step 5. Its rules about the user's data on the device apply here too. If a case needs data that is only on the user's device, such as a real account, and that device is busy, mark the case "not verified" with that reason.

Build and install for that device:

- iOS: `xcodebuild build` with the project's workspace or project and scheme, `-destination 'platform=iOS Simulator,id=<udid>'` and `-derivedDataPath` in the temporary folder, outside Atelier. The same command with `-showBuildSettings` shows the app's folder (`TARGET_BUILD_DIR`) and its `PRODUCT_BUNDLE_IDENTIFIER`. Install it with `xcrun simctl install <udid> <app>` and launch it with `xcrun simctl launch --terminate-running-process <udid> <bundle-id>`. If your tool has a simulator panel, open it before you build, so the user can watch.
- Android: the install task of the app module, such as `./gradlew :app:installDebug`, with `ANDROID_SERIAL=<serial>`. Launch it with `adb -s <serial> shell monkey -p <package> -c android.intent.category.LAUNCHER 1`.

Installing replaces the version of the app that was on the device. It keeps the app's data, but a newer build may change that data so an older build cannot read it. Before you install, check whether the app is there and its version: `xcrun simctl listapps <udid>`, or `adb -s <serial> shell dumpsys package <package> | grep versionName`. Say which version you replace. If the installed app looks newer than your build, or holds data the user cares about, ask before you install.

## 3. Walk through each case

For each case: act, take a screenshot, look at it, and write the result.

- Look at every screenshot before you write a result. If it shows a transition, with two screens mixed, take another one.
- iOS: read the screen from screenshots. Save them with `xcrun simctl io <udid> screenshot <file>`. `simctl` cannot tap: use your tool's simulator panel or screen control if it has one, or ask the user to do the step. Do not install a tool to tap, such as `idb`, without asking.
- Android: read the texts on screen with `adb -s <serial> shell uiautomator dump /data/local/tmp/ui.xml` and `adb -s <serial> shell cat /data/local/tmp/ui.xml`. Tap the center of an element's `bounds` with `adb -s <serial> shell input tap <x> <y>`. Save screenshots with `adb -s <serial> exec-out screencap -p > <file>`.
- If a gesture does not work, try once more, slower. If it still fails, mark the case as failed, and say whether the cause may be the tool.
- When the feature exists in another app of the registry, such as the same app on the other platform, compare the two. A difference may be a bug.

### Ask first

Ask before each of these, and put the device back as it was when you finish:

- Network: Android `adb -s <serial> shell svc wifi disable` and `svc data disable`, then `enable`. An iOS simulator uses the Mac's network: do not cut it. Mark the case "not verified" or ask the user to check it on a real iPhone.
- Any system setting that does not change how the device shows things.
- Signing out of an account, or signing in.
- With a real account, any action that creates, changes, deletes or sends data, or that moves money: it cannot be undone. Use a demo mode when the case allows it.

These need no permission:

- How the device shows things, such as light or dark mode or the text size. Before you change one, note the value the device shows, and set that value again at the end. If it shows a value that you cannot set back, ask first.
  - iOS: `xcrun simctl ui <udid> appearance` shows the mode (`light` or `dark`), and `xcrun simctl ui <udid> appearance <value>` sets it. `xcrun simctl ui <udid> content_size` shows the text size, such as `large`, and `xcrun simctl ui <udid> content_size <value>` sets it.
  - Android: `adb -s <serial> shell cmd uimode night` shows the mode (`no`, `yes`, `auto` or a custom one), and `adb -s <serial> shell cmd uimode night <value>` sets it. `adb -s <serial> shell settings get system font_scale` shows the text size, such as `1.0`, and `adb -s <serial> shell settings put system font_scale <value>` sets it. If it shows `null`, put it back with `adb -s <serial> shell settings delete system font_scale`.
- The language of the app only, never of the whole device. Android: `adb -s <serial> shell cmd locale set-app-locales <package> --locales es-ES`, and `--locales ""` to restore it. iOS: `xcrun simctl launch --terminate-running-process <udid> <bundle-id> -AppleLanguages "(es)" -AppleLocale es_ES`. It is not saved.
- Turning the device, for a rotation case: on an emulator with `adb -s <serial> emu rotate`, on iOS with your tool's simulator panel, or ask the user. Each `emu rotate` turns it a quarter turn: repeat it until the device is upright again. If the screen does not turn, auto-rotate is off, and turning it on is a system setting: ask first.

## 4. Keep personal data private

A screen with a real account shows the user's name, photo and money. Do not send those screenshots anywhere, and do not attach them to a PR or an issue, also not in step 6.

Save every screenshot in `memories/knowledge/<project>/verify-<name>/`, where `<name>` is short, such as `pr12`. Git ignores that folder, but it may be copied to a backup. At the end, ask whether to delete the screenshots with personal data.

## 5. Finish and report

Switch the project back to the branch you noted in step 2, and release the device, unless another step of the task still needs it.

Write the report in `memories/knowledge/<project>/verify-<name>/report.md`, and show it to the user. For an open PR, then do step 6. The report has:

- The project, the commit you built, and the device: name, UDID or serial, system version.
- A table: case, result (pass, fail or not verified), evidence (screenshot file or what you saw).
- For each case not verified: why, and what would be needed.
- Bugs or doubts you saw outside the cases, such as low contrast or text that is not translated.
- For a bug fix: whether the run proves the fix, or only shows that nothing broke.
- Each command that changed the device: the install, and the version it replaced. Each setting you changed, with or without asking, and that you put it back.
- The branch the project is on now.

If a case failed or you found a bug, ask the user whether to fix it. For a doubt, ask whether to look into it, even if it may be on purpose. A fix follows "Changing a project's code" in Atelier's `AGENTS.md`.

## 6. Publish the report in the PR

Only when the cases check an open PR and you built its code. A reviewer then sees the result of each case in the PR's **Artifacts** tab.

Follow step 7 of the `atelier-record-demo` skill: the `PR artifacts` field, the extension, when to ask, unattended mode, the last look at each file, public repos, the commands and what to do if one fails. A request to check a PR is not permission to publish: when you ask, show the text of `pr-report.md`. In an automatic session, do not publish in a PR that this session did not open, unless the user asked for it in the chat. These things differ:

- Never publish `report.md`: it has details of this computer. Write the text to publish in `pr-report.md`, in the same folder.
- In `pr-report.md`, put the commit you built, the device's model and system version, never a name that the user gave it, and the table of cases, each with its result and its images. For a case not verified, add why. For a bug fix, say whether the run proves it. Add the bugs and doubts that you saw outside the cases.
- Never leave out a case because it failed or was not verified: the report would look better than the result.
- Leave out the UDID or serial, paths of this computer, the commands that changed the device, and everything about the user's account.
- If a case has a screenshot with personal data, publish its result without the image, and say that the image is private. The words must not show the data either.
- Publish with `--body-file pr-report.md`, `--name verification` and `--commit <full hash of the commit you built>`. A case with no image needs no `--attach`.
- Publishing again replaces the last report. If this run checks only some of its cases, keep the others from the last `pr-report.md`, each with its commit and device. If that file is gone, say in the first line that this report covers only some cases.
- Read `state` and `headRefOid` again just before you publish. If the PR is not open any more, do not publish. If `headRefOid` is not the commit you built, say in the first line of `pr-report.md` that the PR's current code was not verified.
- If it is not published, there is no table to drag: give the path of `report.md` and the reason.

Do not change the PR's text, unless `atelier-finish-feature` called this skill: give the user the link.
