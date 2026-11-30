---
name: atelier-device
description: Picks a simulator or emulator that is already installed to build, run or test a project in the Atelier registry, and boots it if needed. Use it when a command needs a device, when the one in a command is not installed, or when the user asks to run the app.
---

# Device

Pick one device that is already installed, and say which one.

Do not create or download simulators, emulators or system images without permission. If none fits, say which one is missing and why you need it, and ask. When the task is done, ask whether to delete the ones you created.

## 1. Know what you need

For a project, follow "Working on a project" in Atelier's `AGENTS.md`. `Platform` is in `## Project commands`. For `kmp`, the target of the task decides between iOS and Android.

Look at the commands: they may already name a device.

Use a physical device only if the user asks for it. Simulators and emulators cannot replace it: if it is not connected, say so.

## 2. List what is installed

iOS:

```bash
xcrun simctl list devices available
xcrun simctl list devices booted
```

Android:

```bash
adb devices -l
emulator -list-avds
```

If `emulator` is not found, it is in the `emulator` folder of the Android SDK: look in `$ANDROID_HOME`, or in the SDK path of the project's `local.properties`. On macOS the default is `~/Library/Android/sdk`.

An AVD (Android Virtual Device) is the definition of an emulator. To know which AVD a running emulator uses:

```bash
adb -s <serial> emu avd name
```

## 3. Pick one

The first of these that fits:

1. The one the user names.
2. The one in the project's command.
3. One that is already running.
4. The most common kind for the app, such as a recent phone, with the newest installed system that the project supports.

It fits if it has the kind and the system version that the task needs. For iOS, this lists the destinations that a scheme accepts. Use `-workspace` instead of `-project` if the project has one.

```bash
xcodebuild -showdestinations -project <project> -scheme <scheme>
```

If the user's choice or the project's device is not installed, say so. For the project's one, pick another installed device. For the user's one, ask.

If two choices would give different results, such as an old and a new system for a bug, ask.

## 4. Boot it

Skip this step for commands that need no running device, such as a build for a generic destination.

For iOS, use the UDID (the unique ID of the simulator): several simulators can have the same name. This boots it if needed and waits until it is ready:

```bash
xcrun simctl bootstatus <udid> -b
```

For Android, if no running emulator uses the AVD you picked, start it in the background:

```bash
nohup emulator -avd <name> > <log> 2>&1 &
```

Put `<log>` in the temporary folder, outside Atelier. Without `&`, the command does not return while the emulator runs.

Find its serial with `adb devices` and `emu avd name`. It is ready when this prints `1`:

```bash
adb -s <serial> shell getprop sys.boot_completed
```

While it boots, `adb` may fail or print nothing. Check again after a moment. Set a limit, and if the device does not boot, say so.

## 5. Use it

- Always name the device: the UDID in `-destination 'platform=iOS Simulator,id=<udid>'` or in `simctl`, and the serial in `adb -s <serial>`. For Gradle, set `ANDROID_SERIAL=<serial>`. Do not use `booted` when more than one simulator is running.
- To use another device than the one in a project's command, change it only in the command you run. Ask before you change the project's `AGENTS.md`.
- A device can hold the user's data, even one that you booted: simulators and emulators keep it when they are off. Ask before you erase it, wipe its data or uninstall an app, unless you created the device in this task. A device that was already running may be in use: ask before you shut it down. Do not stop the `adb` server. Gradle's connected tests can uninstall the app too: the `atelier-test` skill says what to check first.

## 6. Report

Say the device name, its UDID or serial, its system version, whether you booted it, and why you picked it if it is not the one in the command.
