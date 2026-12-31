---
name: atelier-record-demo
description: Records screenshots, a video or a GIF of an app for a PR. Use it when the user asks for a demo of a change for its PR.
---

# Record demo

Record what a change looks like on a device, so the user can add it to a PR: screenshots, a video, or a GIF made from the video.

This skill changes no code and makes no commits. Never upload or post the files yourself, except as an artifact of the PR, as step 7 says. If a step fails or you cannot continue, stop, still do the first paragraph of step 6, and explain why.

## 1. Know what to record

Follow "Working on a project" in Atelier's `AGENTS.md`.

Make the list of shots with the user: from a PR, each change that shows on screen, or the screens they name. For each one, say whether it is a screenshot or a video. A video fits what a still image cannot show: an animation or a transition, a gesture, a new screen with how it opens, or a flow of several steps. A change of color, text or layout needs only screenshots. If the user asked for the demo, ask whether they want a GIF of each video. If `atelier-finish-feature` called this skill, make none.

Keep each video short, about 5 to 20 seconds, with one flow. Know the taps before you start to record.

Before you record a video, check `command -v ffmpeg`: without it you cannot look at the video, and step 7 does not publish a video that nobody looked at. If it is missing, ask to install it, as step 5 says. If the user says no, or you cannot ask, and `atelier-finish-feature` called this skill, record no video: it could not be published. Take the screenshots, and say so in the report.

Use a demo mode or test data when the app has one. A real account shows the user's name, photo and money: if a shot can only show one, say so and ask before you record it.

## 2. Get the build

Get the code, pick the device and install the app as step 2 of the `atelier-verify-feature` skill says, with its rules about the branch, the installed version and the user's data. Note the branch to switch back to at the end. For a PR that is not open yet, build the task branch you are on, as it is.

Save every file in `memories/knowledge/<project>/demo-<name>/`, where `<name>` is short, such as `pr12`. Git ignores that folder, but it may be copied to a backup. Name each file by platform and screen, such as `ios-edit-sheet.png`, and add what tells two shots of one screen apart, such as `ios-edit-sheet-before-dark.png`.

## 3. Prepare the screen

These change only how the device shows things, and need no permission. Note each value before, as step 3 of `atelier-verify-feature` says, and set it back at the end:

- Light or dark mode and the text size, if the user wants them.
- iOS status bar: `xcrun simctl status_bar <udid> list` shows the overrides. If there are some, ask first: you cannot set them back. Then `xcrun simctl status_bar <udid> override --time 9:41 --batteryState charged --batteryLevel 100 --wifiBars 3 --cellularBars 4`.

Android's clean status bar is demo mode. It needs `adb -s <serial> shell settings put global sysui_demo_allowed 1`, a system setting: ask first, and note its value with `settings get` before. Then:

```bash
adb -s <serial> shell am broadcast -a com.android.systemui.demo -e command enter
adb -s <serial> shell am broadcast -a com.android.systemui.demo -e command clock -e hhmm 0941
adb -s <serial> shell am broadcast -a com.android.systemui.demo -e command notifications -e visible false
adb -s <serial> shell am broadcast -a com.android.systemui.demo -e command battery -e level 100 -e plugged false
adb -s <serial> shell am broadcast -a com.android.systemui.demo -e command network -e wifi show -e level 4
```

## 4. Record

Act as step 3 of `atelier-verify-feature` says: its tools to tap, and its "Ask first" list.

Screenshots:

- iOS: `xcrun simctl io <udid> screenshot <file>.png`
- Android: `adb -s <serial> exec-out screencap -p > <file>.png`

Look at every screenshot. If it shows a transition, with two screens mixed, take another one.

Video: start it in the background, do the steps, then stop it.

- iOS: `xcrun simctl io <udid> recordVideo --codec=h264 --force <file>.mov`. It is ready when it prints `Recording started`. Stop it with `kill -INT <pid>`, where `pgrep -f "recordVideo.*<file>"` gives the pid, and wait until it exits: it writes the file last.
- Android: `adb -s <serial> shell screenrecord /sdcard/<file>.mp4`. Stop it with `adb -s <serial> shell pkill -INT screenrecord`. When the process ends, `adb -s <serial> pull /sdcard/<file>.mp4 <file>.mp4`, then `adb -s <serial> shell rm /sdcard/<file>.mp4`. It records 3 minutes at most.

A macOS app (`Platform: macos`) has no simulator: build it, open that build and use it as a user would. Take only screenshots, and only of its own windows, never of the whole screen. Without test data, ask before you open the build: step 2 of `atelier-verify-feature` about a newer installed app and the user's data applies here too. This prints the number of each window of one process, where `<pid>` is the one of the build that you opened, such as from `pgrep -f "<path of the built app>"`, never of an installed copy:

```bash
swift -e 'import CoreGraphics; for w in CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as! [[String: Any]] where w["kCGWindowOwnerPID"] as? Int == <pid> && w["kCGWindowLayer"] as? Int == 0 { print(w["kCGWindowNumber"]!) }'
screencapture -x -o -l <number> <file>.png
```

If the capture fails or is empty, your terminal may lack the Screen Recording permission: say so, and do not change it. For a macOS app, skip what these steps say about devices and the status bar. Open it with test data when you can: its windows may show the user's own files. Quit only an app that you opened.

`h264` plays in every browser. The iOS default, `hevc`, does not.

Look at every video too. This puts two frames of each second in one image, up to 20 seconds. For a longer video, lower `fps`:

```bash
ffmpeg -v error -y -i <video> -vf "fps=2,scale=200:-2,tile=8x5" -frames:v 1 <video name>-frames.png
```

That overview can miss a short animation. For one, look also at the 2 seconds around it, with 20 frames of each second:

```bash
ffmpeg -v error -y -ss <start in seconds> -t 2 -i <video> -vf "fps=20,scale=200:-2,tile=8x5" -frames:v 1 <video name>-detail.png
```

Check that they show the whole change, from before it starts until the screen is still. If not, record it again. Delete these images after you look at them for the last time.

Stop every recording that you started, also when a step fails.

## 5. Make the GIF

Only for the videos the user wants as a GIF. Check `command -v ffmpeg`. Ask before you install `ffmpeg`, such as with `brew install ffmpeg`. If the user says no, keep the video.

```bash
ffmpeg -y -i <video> -vf "fps=12,scale=320:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse" -loop 0 <file>.gif
```

GitHub takes images and GIFs up to 10 MB, and videos up to 10 MB, or 100 MB on a paid plan. If a GIF is larger, make it shorter, or lower `fps` or `scale`, and say so. If a video is larger, make a smaller copy, publish the copy, and say so:

```bash
ffmpeg -v error -y -i <video> -vf "scale=1280:1280:force_original_aspect_ratio=decrease:force_divisible_by=2,fps=30" -c:v libx264 -crf 28 -pix_fmt yuv420p -an <video name>-small.mp4
```

## 6. Finish and report

Put the status bar back: `xcrun simctl status_bar <udid> clear`, or on Android `adb -s <serial> shell am broadcast -a com.android.systemui.demo -e command exit`, then the old value of `sysui_demo_allowed`. If it was `null`, use `adb -s <serial> shell settings delete global sysui_demo_allowed`. Set back every other value you changed. Switch the project back to the branch you noted. Then release the device, as step 7 of `atelier-device` says, unless another step of the task still needs it, such as the shots after the change.

Report, after steps 7 and 8 if the PR is already open:

- The project, the commit you built and the device.
- Each file, with its path and size, and what it shows. For the videos, say which ones step 8 deleted. A video that was not published stays: say that it still takes that space.
- Whether a file shows personal data. Leave those files out of the artifact and the PR table, warn the user, and ask whether to delete them.
- Each command that changed the device, and each value you set back.
- The link of the artifact, if step 7 published one. If not, why not, and a table to paste in the PR, with one cell per file, such as `| ios-edit-sheet.png | android-edit-sheet.png |`. The user drags each file into the PR's text, where GitHub replaces it with a link. To make an image smaller, they can change that link into `<img width="300" src="<link>">`.

## 7. Publish the files in the PR

A PR artifact is a document in the PR's **Artifacts** tab, with the images inside. It needs an open PR: if there is none, skip this step. If `atelier-finish-feature` called this skill, stop after step 6: it does this step itself, after its push.

First read `PR artifacts` in the project's `## Project commands`. If it is there with any value but `yes`, do not publish and do not ask: use the table of step 6, and say that `PR artifacts` turned it off, with its value. Only a request in the chat to publish them as an artifact, or to ignore this field, wins over it. A request to record a demo, or to add one to the PR, does not. With `yes`, or without the field, go on: `yes` does not replace the questions below.

Check that `gh extension list` shows `github/gh-pr-artifact`. Do not install the extension without permission: `gh extension install github/gh-pr-artifact` installs software on the computer. In a supervised session, ask once. If the user says no, or in an automatic session, use the table of step 6 and say so.

In a supervised session, ask before you publish: it posts to GitHub. Name the PR and the files. In an automatic session, publish without asking in this session's PR, and ask for any other. In unattended mode, do not publish.

Look at each file again before you publish it, and never one that shows personal data: an upload cannot be undone. For a video or a GIF, look at frames of the whole recording. If you cannot see them, do not publish it, and list its path in the report.

Treat an artifact in a public repo as public. Check it with `gh repo view <owner>/<repo> --json visibility`. If it is public, say so in the question to the user, and in an automatic session publish only files recorded with a demo mode or test data.

Write `report.md` in the folder of the files, with what changed, the device, its OS version and the build. Show the images in tables, with a description of each one for people who cannot see it. Put each video alone in its own paragraph, or it shows as a link. Write what it shows in the paragraph before it: publishing drops the text inside the `![]` of a video:

```markdown
| Before | After |
| --- | --- |
| ![<what the screen shows>](./<before file>) | ![<what the screen shows>](./<after file>) |

**<Before or after>:** <what the video shows>

![](./<video file>)
```

Publish from that folder, with one `--attach` for each file that the report shows:

```bash
(cd <folder> && gh pr-artifact publish <number> -R <owner>/<repo> --name <name> --body-file report.md --attach <file> --attach <file>)
gh pr-artifact list <number> -R <owner>/<repo> --commit all
gh pr-artifact view <number> <artifact> -R <owner>/<repo>
```

`list` shows the number of each artifact, and `view` its link and text. In the text, each image and each video must have a `https://github.com/user-attachments/` link instead of its file name. Use the same `--name` each time, such as `before-after`: a new recording then becomes a new version, not a second artifact.

If a command fails, or an image or a video still has its file name, do not try another way to upload: go back to the table of step 6, and say in the report what failed. `publish` can fail and still save an artifact with some of the files. If `list` shows one, give its link and say which files it lacks. Do not delete it without permission.

## 8. Delete the local videos

Videos take space on the user's computer. Once the artifact is published, delete the local copies of the videos that it shows, without asking, in every session mode. Not if the user asked to keep them.

1. Delete a video only when the artifact has its link, apart from the original of a `-small.mp4` copy and the video of a GIF, as point 3 says: the text of `view` in step 7 shows a `https://github.com/user-attachments/` link after the text that says what that video shows.
2. In `report.md`, replace the whole `![](./<video file>)` with the bare link, alone in its paragraph: inside `![]()` it does not play. The next version of the artifact then keeps the video, with no `--attach` for it. For a GIF that point 3 deletes, change only the file name into its link, and keep `![<text>](<its link>)`: a GIF is an image.
3. Delete each one by its full name, never with a pattern or the whole folder: `rm <folder>/<video file>`. A video can have two more files, and these go too: its GIF, if the artifact has that link as well, and the larger original of a published `-small.mp4` copy. If the user wanted only the GIF, delete the GIF and its video once the artifact has the link of the GIF.

Never delete a screenshot, `report.md`, a file of another recording, or a file that this session did not record. Apart from the two cases in point 1, a video that was not published stays, such as when publishing is off or failed, the user said no, or the mode is unattended: it is the only copy.
