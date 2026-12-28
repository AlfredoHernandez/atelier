---
name: atelier-device
description: Reserves a free simulator or emulator for an Atelier project, or creates one, and boots it. Use it when a command needs a device, when the one it names is not installed, or when the user asks to run the app.
---

# Device

Get one device for this session only, and say which one.

Several sessions work on this computer at the same time. Never use a device that another session or project is using: do not install on it, change its settings, shut it down or erase it. Do not wait for it either.

Do not download simulators, emulators or system images without permission. If none fits, say which one is missing and why you need it, and ask. Creating a device from what is already installed needs no permission, only with the script of step 4.

If the agent that called you gave you the `id` of a device, use that one, and never run `take`, `boot` or `release`: the device is your caller's. Read only steps 6 and 8.

## 1. Know what you need

For a project, follow "Working on a project" in Atelier's `AGENTS.md`. `Platform` is in `## Project commands`.

Look at the commands: they may already name a device.

Use a physical device only if the user asks for it. Simulators and emulators cannot replace it: if it is not connected, say so. Steps 2 to 5 and 7 are not for a physical device.

## 2. List what is installed

```bash
python3 <Atelier root>/scripts/device.py list ios
python3 <Atelier root>/scripts/device.py list android
```

`use` is `free`, `yours` (this session reserved it), `taken` (another session did) or `running` (someone else started it, such as the user).

An AVD (Android Virtual Device) is the definition of an emulator. The script uses its name as the `id`.

## 3. Choose the model and the system

The first of these that fits:

1. The one the user names.
2. The one in the project's command.
3. The most common kind for the app, such as a recent phone, with the newest installed system that the project supports.

It fits if it has the kind and the system version that the task needs. For iOS, this lists the destinations that a scheme accepts. Use `-workspace` instead of `-project` if the project has one.

```bash
xcodebuild -showdestinations -project <project> -scheme <scheme>
```

If the user's choice or the project's device is not installed, say so. For the project's one, pick another installed device. For the user's one, ask.

If two choices would give different results, such as an old and a new system for a bug, ask.

## 4. Reserve it

Reserve it before you build for it, boot it or install anything on it:

```bash
python3 <Atelier root>/scripts/device.py take ios "iPhone 18 Pro" --system 27.0
python3 <Atelier root>/scripts/device.py take android Medium_Phone
```

The device is a UDID (the unique ID of a simulator), a simulator's name or an AVD's name. Without `--system`, a name means the newest system.

The script gives that device if it is free. If it is busy, it gives another free one of the same model and system, or creates one. From here on, use only the `id` that the script prints, not the name in the command. It may be another device than the one you asked for: say so.

- `"created": true` means that the script made the device for this session, so it has no data of the user. To get only such a device, add `--new`. While you hold one, `take` gives it again: to get the user's own device of the same model, release the created one first.
- Another session can take a device that stays off for an hour. Run `take` again before each use of a device that is off: it gives the same one, or another if that one is busy now.
- The session ID comes from `CLAUDE_CODE_SESSION_ID`. If the script says that there is none, add `--session <name>` to each command, with one name that no other session uses.
- An agent that you call has your session ID. Give it the `id` of a device that you reserved and booted, its serial for Android, and whether it is `created`. Tell it never to run `take`, `boot` or `release`, and never to use the device in the project's command. If you give it no device, tell it not to run tests or the app on one. For two agents that use devices at the same time, reserve one device for each, with a different `--session` for the second.
- If the user tells you to use a running device itself, such as the one on their screen, use it without the script.
- If the script fails, say why. Do not use a running device instead.

## 5. Boot it

Skip this step for commands that need no running device, such as a build for a generic destination.

```bash
python3 <Atelier root>/scripts/device.py boot <id>
```

It waits until the device is ready, for up to 10 minutes with a new simulator, and prints the `serial` of an emulator. Give the command that time, or run it in the background. Always boot with it, also before `xcodebuild test`: the script then knows that the running device is yours, and turns on what UI tests need in a new simulator. If it says that someone else started the device, run `take` again.

## 6. Use it

- Always name the device: the UDID in `-destination 'platform=iOS Simulator,id=<udid>'` or in `simctl`, and the serial in `adb -s <serial>`. For Gradle, set `ANDROID_SERIAL=<serial>`. Never use `booted`: it can be the simulator of another session.
- To use another device than the one in a project's command, change it only in the command you run. Ask before you change the project's `AGENTS.md`.
- A device that is not `created` can hold the user's data, even one that you booted: simulators and emulators keep it when they are off. Ask before you erase it, wipe its data or uninstall an app. Do not stop the `adb` server: all the sessions share it. Gradle's connected tests can uninstall the app too: the `atelier-test` skill says what to check first.
- A new device has the default settings: the language, the region and the app's permissions may differ from the user's device. If a test fails only there, check them first.

## 7. Release it

When the task needs no device any more, also when it failed or you stop early:

```bash
python3 <Atelier root>/scripts/device.py release
```

It shuts down every device that this session booted, and deletes only those that it created for this session. Run it again with each other `--session` that you used. To release one device, add its `id`. `left_running` lists the devices that someone else started: leave them. The script cannot tell when the user closed a device that this session booted and opened it again: `release` shuts that one down too. If the user did something by hand on a created device, such as signing in, ask before you release it. Never delete or erase a device in another way without permission.

If the session's ID changed, such as after `/clear`, `list` shows the devices of the old one as `taken`, with their `session`. Release them with `--session <old id>` only if you know that they are from this conversation. For a created device of another session with many `hours`, tell the user: its session may have ended without a release. A created device with no `session` lost its note and is of nobody: `release <id>` deletes it, but ask the user first.

## 8. Report

Say the device name, its UDID or serial, its system version, whether you booted or created it, whether you released it, and why you picked it if it is not the one in the command.
