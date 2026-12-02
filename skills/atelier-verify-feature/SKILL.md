---
name: atelier-verify-feature
description: Walks through a feature of a project in the Atelier registry on a simulator or emulator, case by case, and writes a pass or fail report with screenshots. Use it when the user asks to check a feature, a fix or a pull request on a device, or to see a change that shows on screen.
---

# Verify feature

Check by hand, on a device, that a feature does what it should. Write a report that says for each case: pass, fail or not verified, and why.

This skill changes no code and makes no commits. If you find a bug, report it and ask before you fix it.

## 1. Know what to verify

Follow "Working on a project" in Atelier's `AGENTS.md`.

Make the list of cases:

- From a pull request: read its text with `(cd <path> && gh pr view <number> --json body,headRefOid,mergeCommit)`. Take each use case that shows on screen. Add the cases that the text says nobody checked.
- From the user's words: one case per behavior they named.

For each case, read the code that shows it. Find what the case needs: a demo mode or a real account, the network, a language, a time of day, or a state that only a failure creates. Find what makes the state appear. For example, an offline banner may need a failed fetch, not only a lost network.

If a case needs something you cannot get, mark it "not verified" now, with the reason. Do not wait for time to pass: no `sleep`.

## 2. Get the build

Verify the code the user means: the PR's branch, its merge commit or the default branch. Say which commit you built.

- If you switch branches in the project, the working tree must be clean first. If it is not, ask.
- Do not switch branches in a project whose current branch is not the default one without asking: it may be work in progress.

Pick the device with the `atelier-device` skill.

Build with the project's commands, for that device:

- iOS: `xcodebuild build` with the project's workspace or project and scheme, `-destination 'platform=iOS Simulator,id=<udid>'` and `-derivedDataPath` in the temporary folder, outside Atelier. Install and launch the `.app` from there. If your tool has a simulator panel, open it before you build, so the user can watch.
- Android: the install task of the app module, such as `./gradlew :app:installDebug`, with `ANDROID_SERIAL=<serial>`.

Installing replaces the version of the app on the device, but keeps its data. Never uninstall the app or wipe its data without asking.

## 3. Walk through each case

For each case: act, take a screenshot, look at it, and write the result.

- Look at every screenshot before you write a result. If it shows a transition, with two screens mixed, take another one.
- iOS: read the screen from screenshots. Save them with `xcrun simctl io <udid> screenshot <file>`.
- Android: read the texts on screen with `adb -s <serial> shell uiautomator dump /sdcard/ui.xml` and `adb -s <serial> shell cat /sdcard/ui.xml`. Tap the center of an element's `bounds` with `adb -s <serial> shell input tap <x> <y>`. Save screenshots with `adb -s <serial> exec-out screencap -p > <file>`.
- If a gesture does not work, try once more, slower. If it still fails, mark the case as failed, and say whether the cause may be the tool.
- When the feature exists in another app of the registry, such as the same app on the other platform, compare the two. A difference may be a bug.

### Change the device only with permission

Ask before each change to the device, and put it back as it was when you finish:

- Network: Android `adb -s <serial> shell svc wifi disable` and `svc data disable`, then `enable`. An iOS simulator uses the Mac's network: do not cut it. Mark the case "not verified" or ask the user to check it on a real iPhone.
- Appearance (dark mode), and any other system setting.
- Signing out of an account, or signing in.

Change the language for the app only, never for the whole device. This needs no permission:

- Android: `adb -s <serial> shell cmd locale set-app-locales <package> --locales es-ES`. To restore it: `--locales ""`.
- iOS: launch the app with `-AppleLanguages "(es)" -AppleLocale es_ES`, for example with `xcrun simctl launch <udid> <bundle-id> -AppleLanguages "(es)" -AppleLocale es_ES`. It is not saved.

Turning the device, for a rotation case, needs no permission. Turn it back at the end.

## 4. Keep personal data private

A screen with a real account shows the user's name, photo and money. Do not send those screenshots anywhere, and do not attach them to a PR or an issue.

Save every screenshot in `memories/knowledge/<project>/verify-<name>/`, where `<name>` is short, such as `pr53`. Git ignores that folder.

## 5. Report

Write the report in `memories/knowledge/<project>/verify-<name>/report.md`, and show it to the user:

- The project, the commit you built, and the device: name, UDID or serial, system version.
- A table: case, result (pass, fail or not verified), evidence (screenshot file or what you saw).
- For each case not verified: why, and what would be needed.
- Bugs or doubts you saw outside the cases, such as low contrast or text that is not translated.
- Each change you made to the device, and that you put it back.

If a case failed or you found a bug, ask the user whether to fix it. A fix follows "Changing a project's code" in Atelier's `AGENTS.md`.
