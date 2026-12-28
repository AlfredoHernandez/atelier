import importlib.util
import json
import os
import re
import shlex
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from support import REPO_ROOT, WorkspaceTestCase

FAKE_XCRUN = """#!/usr/bin/env python3
import json, os, re, subprocess, sys
path = os.environ["FAKE_DEVICES"]
arguments = sys.argv[2:]
state = json.load(open(path))
if arguments == ["list", "--json"]:
    versions = {runtime: ".".join(re.findall(r"\\d+", runtime)[:2]) for runtime in state}
    runtimes = [{"identifier": key, "platform": "iOS", "version": version} for key, version in versions.items()]
    print(json.dumps({"devices": state, "runtimes": runtimes}))
    sys.exit()
devices = [(runtime, device) for runtime, listed in state.items() for device in listed]
if arguments[0] == "create":
    name, kind, runtime = arguments[1:]
    udid = "NEW-{}".format(len(devices))
    state[runtime].append({"udid": udid, "name": name, "state": "Shutdown", "deviceTypeIdentifier": kind})
    print(udid)
else:
    found = [found for found in devices if found[1]["udid"] == arguments[1]]
    if not found:
        print("Invalid device: " + arguments[1], file=sys.stderr)
        sys.exit(148)
    [(runtime, device)] = found
    settings = device.setdefault("settings", {})
    if arguments[0] == "shutdown":
        if device.get("isStuck"):
            sys.exit("it does not shut down")
        if device["state"] == "Shutdown":
            sys.exit("Unable to shutdown device in current state: Shutdown")
        device["state"] = "Shutdown"
    elif arguments[0] == "delete":
        if device.get("isKept"):
            sys.exit("it cannot be deleted")
        state[runtime].remove(device)
    elif arguments[0] == "bootstatus" and device.get("bootFails"):
        device["state"] = device["bootFails"]
        json.dump(state, open(path, "w"))
        sys.exit("Unable to boot device")
    elif arguments[0] == "bootstatus" and device["state"] == "Shutdown":
        device.update(state="Booted", settingsInUse=dict(settings))
    elif arguments[3:4] == ["write"]:
        settings[arguments[5]] = "1"
    elif arguments[3:4] == ["read"]:
        print(settings[arguments[5]])
with open(path, "w") as file:
    json.dump(state, file)
if arguments[0] == "shutdown" and "FAKE_DURING_SHUTDOWN" in os.environ:
    subprocess.run(os.environ.pop("FAKE_DURING_SHUTDOWN"), shell=True, check=True, timeout=20)
"""
FAKE_PS = """#!/bin/sh
cat "$FAKE_PROCESSES"
"""
FAKE_ADB = """#!/usr/bin/env python3
import os, sys
path = os.environ["FAKE_PROCESSES"]
running = [line.split("-avd ")[1].split()[0] for line in open(path) if "-avd " in line]
if sys.argv[1:] == ["devices"]:
    print("List of devices attached")
    for number, name in enumerate(running):
        print("emulator-{}\\tdevice".format(5554 + 2 * number))
    sys.exit()
name = running[(int(sys.argv[2].split("-")[1]) - 5554) // 2]
if name == "Silent":
    sys.exit("error: device offline")
if sys.argv[3:] == ["emu", "avd", "name"]:
    print(name + "\\r\\nOK\\r")
elif sys.argv[3:] == ["emu", "kill"]:
    kept = [line for line in open(path) if "-avd {} ".format(name) not in line]
    open(path, "w").writelines(kept)
elif sys.argv[3:] == ["shell", "getprop", "sys.boot_completed"]:
    print("1\\r")
"""
FAKE_EMULATOR = """#!/bin/sh
echo "/sdk/emulator/qemu/darwin-aarch64/qemu-system-aarch64 $1 $2 " >> "$FAKE_PROCESSES"
"""
IOS_27_0 = "com.apple.CoreSimulator.SimRuntime.iOS-27-0"
IOS_27_3 = "com.apple.CoreSimulator.SimRuntime.iOS-27-3"
PHONE = "com.apple.CoreSimulator.SimDeviceType.iPhone-18-Pro"
TABLET = "com.apple.CoreSimulator.SimDeviceType.iPad-A16"


class DeviceFixture(WorkspaceTestCase):
    def setUp(self):
        super().setUp()
        self.install("scripts/device.py")
        self.tools = self.tmp / "fake-tools"
        self.tools.mkdir()
        for name, text in (("xcrun", FAKE_XCRUN), ("ps", FAKE_PS), ("adb", FAKE_ADB), ("emulator", FAKE_EMULATOR)):
            self.write_tool(name, text)
        self.processes = self.tmp / "processes"
        self.processes.write_text("")
        self.env["PATH"] = str(self.tools) + os.pathsep + self.env["PATH"]
        self.env["FAKE_DEVICES"] = str(self.tmp / "devices.json")
        self.env["FAKE_PROCESSES"] = str(self.processes)
        for name in ("ANDROID_AVD_HOME", "ANDROID_USER_HOME"):
            self.env.pop(name, None)

    def write_tool(self, name, text):
        (self.tools / name).write_text(text)
        (self.tools / name).chmod(0o755)

    def run_as(self, session, *arguments):
        self.env["CLAUDE_CODE_SESSION_ID"] = session
        return self.run_script("device.py", *arguments)

    def output(self, session, *arguments):
        result = self.run_as(session, *arguments)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def assert_fails(self, message, session, *arguments):
        result = self.run_as(session, *arguments)
        self.assertEqual(result.returncode, 1)
        self.assertIn(message, result.stderr)

    def make_every_note_old(self):
        for note in (self.home / ".local/state/atelier/devices").iterdir():
            os.utime(note, (time.time() - 7200, time.time() - 7200))


class SimulatorTests(DeviceFixture):
    def setUp(self):
        super().setUp()
        self.write_devices(
            {
                IOS_27_0: [self.device("A", "iPhone 18 Pro", PHONE), self.device("T", "iPad (A16)", TABLET)],
                IOS_27_3: [self.device("B", "iPhone 18 Pro", PHONE)],
            }
        )

    def device(self, udid, name, kind, state="Shutdown", **others):
        return dict(udid=udid, name=name, state=state, deviceTypeIdentifier=kind, **others)

    def write_devices(self, devices):
        (self.tmp / "devices.json").write_text(json.dumps(devices))

    def read_devices(self):
        return json.loads((self.tmp / "devices.json").read_text())

    def add_device(self, runtime, device):
        devices = self.read_devices()
        devices.setdefault(runtime, []).append(device)
        self.write_devices(devices)

    def devices(self):
        return {device["udid"]: dict(device, runtime=key) for key, group in self.read_devices().items() for device in group}

    def change(self, udid, **values):
        devices = self.read_devices()
        for device in sum(devices.values(), []):
            if device["udid"] == udid:
                device.update(values)
        self.write_devices(devices)

    def take(self, session, *arguments):
        return self.output(session, "take", "ios", *arguments)

    def take_and_boot(self, session, *arguments):
        taken = self.take(session, *arguments)["id"]
        self.output(session, "boot", taken)
        return taken

    def test_takes_the_wanted_simulator_when_it_is_off(self):
        taken = self.take("one", "A")

        self.assertEqual((taken["id"], taken["system"], taken["created"]), ("A", "iOS 27.0", False))

    def test_finds_a_simulator_by_name_with_the_newest_system_or_the_given_one(self):
        self.add_device("com.apple.CoreSimulator.SimRuntime.iOS-9-3", self.device("O", "iPhone 18 Pro", PHONE))

        self.assertEqual(self.take("one", "iPhone 18 Pro")["id"], "B")
        self.assertEqual(self.take("two", "iPhone 18 Pro", "--system", "27.0")["id"], "A")

    def test_finds_a_simulator_whose_runtime_is_only_for_one_model(self):
        self.add_device(
            "com.apple.CoreSimulator.SimRuntime.iOS-27-2-iPhone19-4", self.device("D", "iPhone Duo", "iPhone-Duo")
        )

        self.assertEqual(self.take("one", "iPhone Duo", "--system", "27.2")["system"], "iOS 27.2")

    def test_does_not_give_a_simulator_whose_system_is_not_installed_any_more(self):
        self.change("A", state="Booted")
        self.add_device(IOS_27_0, self.device("C", "My phone", PHONE, isAvailable=False))

        self.assertTrue(self.take("one", "A")["created"])

    def test_sessions_that_ask_at_the_same_moment_get_different_ones(self):
        command = [str(self.root / "scripts/device.py"), "take", "ios", "A", "--session"]
        running = [
            subprocess.Popen(command + [str(number)], env=self.env, stdout=subprocess.PIPE, text=True) for number in range(6)
        ]

        ids = {json.loads(process.communicate()[0])["id"] for process in running}

        self.assertEqual(len(ids), 6)

    def test_sessions_of_two_atelier_folders_get_different_ones(self):
        self.take("one", "A")
        self.root = self.tmp / "other"
        self.install("scripts/device.py")

        self.assertNotEqual(self.take("two", "A")["id"], "A")

    def test_creates_one_like_it_when_it_is_running(self):
        self.change("A", state="Booted")

        taken = self.take("one", "A")

        self.assertTrue(taken["created"])
        created = self.devices()[taken["id"]]
        self.assertEqual((created["deviceTypeIdentifier"], created["runtime"]), (PHONE, IOS_27_0))
        self.assertTrue(created["name"].startswith("Atelier "))
        self.assertEqual(self.devices()["A"]["state"], "Booted")

    def test_prefers_another_installed_one_of_the_same_model_and_system(self):
        self.add_device(IOS_27_0, self.device("C", "My phone", PHONE))
        self.assertEqual(self.take("one", "A")["id"], "A")

        taken = self.take("two", "A")

        self.assertEqual((taken["id"], taken["created"]), ("C", False))

    def test_a_session_gets_its_own_one_again(self):
        self.assertEqual(self.take_and_boot("one", "A"), "A")
        self.assertEqual(self.take("one", "A")["id"], "A")

        created = self.take_and_boot("two", "A")

        self.assertEqual(self.take("two", "A")["id"], created)

    def test_a_session_gets_another_one_for_another_model(self):
        self.take("one", "A")

        self.assertEqual(self.take("one", "T")["id"], "T")

    def test_an_old_note_of_a_session_that_ended_does_not_block_a_simulator_that_is_off(self):
        self.take("one", "A")
        self.make_every_note_old()

        self.assertEqual(self.take("two", "A")["id"], "A")
        self.assertNotEqual(self.take("one", "A")["id"], "A")

    def test_a_running_simulator_is_busy_also_with_an_old_note_of_another_session(self):
        self.take_and_boot("one", "A")
        self.make_every_note_old()

        self.assertNotEqual(self.take("two", "A")["id"], "A")

    def test_a_simulator_that_someone_else_started_after_the_take_is_busy(self):
        self.take("one", "A")
        self.change("A", state="Booted")

        self.assert_fails("someone else started", "one", "boot", "A")
        self.assertNotEqual(self.take("one", "A")["id"], "A")
        self.assertEqual(self.output("one", "release")["left_running"], ["A"])
        self.assertEqual(self.devices()["A"]["state"], "Booted")

    def test_a_simulator_that_was_off_again_and_someone_else_started_is_busy(self):
        self.take_and_boot("one", "A")
        self.change("A", state="Shutdown")
        self.take("one", "A")
        self.change("A", state="Booted")

        self.assertNotEqual(self.take("one", "A")["id"], "A")

    def test_a_simulator_that_xcodebuild_is_about_to_use_is_busy(self):
        self.add_device(IOS_27_0, self.device("M", "iPhone 18 Pro Max", "iPhone-18-Pro-Max"))
        for command, is_busy in (
            ("/usr/bin/xcodebuild test -destination platform=iOS Simulator,id=A -quiet", True),
            ("xcodebuild -scheme App -destination platform=iOS Simulator,id=A test", True),
            ("xcodebuild -destination platform=iOS Simulator,name=iPhone 18 Pro test", True),
            ("xcodebuild -destination platform=iOS Simulator,name=iPhone 18 Pro,OS=latest", True),
            ("xcodebuild -destination name=iPhone 18 Pro,OS=27.0 CODE_SIGNING_ALLOWED=NO test", True),
            ("xcodebuild -destination OS=27.0,name=iPhone 18 Pro", True),
            ("/Applications/Xcode 27.app/usr/bin/xcodebuild -destination id=T -destination id=A", True),
            ("xcodebuild -destination platform=iOS Simulator,name=iPhone 18 Pro,OS=27.3 test", False),
            ("xcodebuild -destination platform=iOS Simulator,name=iPhone 18 Pro Max test", False),
            ("xcodebuild -destination platform=iOS Simulator,id=T test", False),
            ("xcodebuild -destination generic/platform=iOS Simulator build", False),
            ("grep -e -destination id=A", False),
        ):
            with self.subTest(command=command):
                self.processes.write_text(command + "\n")

                self.assertEqual(self.take(command, "A")["id"] != "A", is_busy)

                self.output(command, "release")

    def test_boot_starts_it_and_turns_accessibility_on_only_in_a_new_one(self):
        self.take_and_boot("one", "A")
        created = self.take_and_boot("one", "A", "--new")

        self.assertEqual(self.devices()["A"]["state"], "Booted")
        self.assertEqual(self.devices()["A"]["settingsInUse"], {})
        self.assertEqual(self.devices()[created]["state"], "Booted")
        self.assertEqual(
            self.devices()[created]["settingsInUse"],
            {"AccessibilityEnabled": "1", "ApplicationAccessibilityEnabled": "1"},
        )

    def test_does_not_boot_the_one_of_another_session(self):
        self.take("one", "A")

        self.assert_fails("not taken by this session", "two", "boot", "A")

        self.assertEqual(self.devices()["A"]["state"], "Shutdown")

    def test_with_new_it_gives_only_one_that_it_created_for_this_session(self):
        created = self.take("one", "A", "--new")

        self.assertTrue(created["created"])
        self.assertNotEqual(created["id"], "A")
        self.assertEqual(self.take("one", "A", "--new")["id"], created["id"])

    def test_never_gives_one_that_it_created_to_another_session(self):
        created = self.take("one", "A", "--new")["id"]
        self.make_every_note_old()

        self.assertNotEqual(self.take("two", "A", "--new")["id"], created)
        self.assertNotEqual(self.take("two", created)["id"], created)

    def test_release_turns_off_what_it_booted_and_deletes_only_what_it_created(self):
        self.take_and_boot("one", "A")
        created = self.take_and_boot("one", "A", "--new")
        self.take_and_boot("two", "B")

        self.assertEqual(sorted(self.output("one", "release")["released"]), sorted(["A", created]))

        self.assertNotIn(created, self.devices())
        self.assertEqual(self.devices()["A"]["state"], "Shutdown")
        self.assertEqual(self.devices()["B"]["state"], "Booted")
        self.assertEqual(self.take("three", "A")["id"], "A")

    def test_release_of_one_keeps_the_others(self):
        self.take("one", "A")
        self.take("one", "T")

        self.assertEqual(self.output("one", "release", "A")["released"], ["A"])

        self.assertEqual(self.take("two", "A")["id"], "A")
        self.assertNotEqual(self.take("two", "T")["id"], "T")

    def test_release_goes_on_when_one_simulator_does_not_shut_down(self):
        self.take_and_boot("one", "A")
        self.take_and_boot("one", "T")
        self.change("A", isStuck=True)

        self.assert_fails("it does not shut down", "one", "release")

        self.assertEqual(self.devices()["T"]["state"], "Shutdown")
        self.assertEqual(self.take("two", "T")["id"], "T")
        self.change("A", isStuck=False)
        self.assertEqual(self.output("one", "release")["released"], ["A"])

    def test_another_session_does_not_wait_while_one_simulator_shuts_down(self):
        self.take_and_boot("one", "A")
        script = shlex.quote(str(self.root / "scripts/device.py"))
        self.env["FAKE_DURING_SHUTDOWN"] = script + " take ios T --session two"

        self.output("one", "release")

        self.assertNotEqual(self.take("three", "T")["id"], "T")

    def test_another_session_does_not_get_a_simulator_before_its_release_ends(self):
        self.take_and_boot("one", "A")
        self.make_every_note_old()
        script, taken = shlex.quote(str(self.root / "scripts/device.py")), self.tmp / "taken.json"
        self.env["FAKE_DURING_SHUTDOWN"] = "{} take ios A --session two > {}".format(script, shlex.quote(str(taken)))

        self.output("one", "release")

        self.assertNotEqual(json.loads(taken.read_text())["id"], "A")

    def test_does_not_release_the_one_of_another_session(self):
        self.take("one", "A")

        self.assert_fails("not taken by this session", "two", "release", "A")

        self.assertNotEqual(self.take("two", "A")["id"], "A")

    def test_release_works_when_someone_already_deleted_the_simulator(self):
        created = self.take("one", "A", "--new")["id"]
        self.write_devices({runtime: [] for runtime in (IOS_27_0, IOS_27_3)})

        self.assertEqual(self.output("one", "release")["released"], [created])

    def test_release_works_when_the_simulator_is_already_off(self):
        self.take_and_boot("one", "A")
        self.change("A", state="Shutdown")
        self.processes.write_text("xcodebuild test -destination platform=iOS Simulator,id=A\n")

        self.assertEqual(self.output("one", "release")["released"], ["A"])

    def test_release_deletes_the_one_it_created_when_its_system_is_not_installed_any_more(self):
        created = self.take("one", "A", "--new")["id"]
        self.change(created, isAvailable=False)

        self.assertEqual(self.output("one", "release")["released"], [created])

        self.assertNotIn(created, self.devices())

    def test_release_fails_when_it_cannot_delete_the_one_whose_system_is_not_installed_any_more(self):
        created = self.take("one", "A", "--new")["id"]
        self.change(created, isAvailable=False, isKept=True)

        self.assert_fails("it cannot be deleted", "one", "release")

        self.change(created, isKept=False)
        self.assertEqual(self.output("one", "release")["released"], [created])
        self.assertNotIn(created, self.devices())

    def test_release_keeps_the_simulator_of_the_user_whose_system_is_not_installed_any_more(self):
        self.take("one", "A")
        self.change("A", isAvailable=False)

        self.assertEqual(self.output("one", "release")["released"], ["A"])

        self.assertIn("A", self.devices())

    def test_release_leaves_a_simulator_that_the_user_started_after_its_boot_failed(self):
        self.take("one", "A")
        self.change("A", bootFails="Shutdown")
        self.assert_fails("Unable to boot device", "one", "boot", "A")
        self.change("A", bootFails=None, state="Booted")

        self.assertEqual(self.output("one", "release")["left_running"], ["A"])

        self.assertEqual(self.devices()["A"]["state"], "Booted")

    def test_release_stops_a_simulator_that_was_running_when_its_boot_failed(self):
        self.take("one", "A")
        self.change("A", bootFails="Booted")
        self.assert_fails("Unable to boot device", "one", "boot", "A")

        self.assertEqual(self.output("one", "release")["released"], ["A"])

        self.assertEqual(self.devices()["A"]["state"], "Shutdown")

    def note_of(self, identifier):
        return self.home / ".local/state/atelier/devices" / (identifier + ".json")

    def test_release_by_id_takes_a_created_simulator_whose_note_was_lost(self):
        for lost in ("", "{", '{"id": "x", "platform": "ios"}', None):
            with self.subTest(note=lost):
                created = self.take("one", "A", "--new")["id"]
                if lost is None:
                    self.note_of(created).unlink()
                else:
                    self.note_of(created).write_text(lost)

                self.assertEqual(self.output("one", "release")["released"], [])
                self.assertEqual(self.output("two", "release", created)["released"], [created])

                self.assertNotIn(created, self.devices())
                self.assertFalse(self.note_of(created).exists())

    def test_release_by_id_does_not_take_a_simulator_of_the_user_whose_note_was_lost(self):
        self.take("one", "A")
        self.note_of("A").write_text("")

        self.assert_fails("not taken by this session", "two", "release", "A")

    def test_release_by_id_does_not_take_a_created_simulator_of_another_session(self):
        created = self.take("one", "A", "--new")["id"]

        self.assert_fails("not taken by this session", "two", "release", created)

        self.assertIn(created, self.devices())

    def test_says_which_ones_are_installed_when_the_wanted_one_is_not(self):
        self.assert_fails("iPhone 18 Pro (iOS 27.3)", "one", "take", "ios", "iPhone 4")

    def test_needs_to_know_the_session(self):
        self.env.pop("CLAUDE_CODE_SESSION_ID", None)

        result = self.run_script("device.py", "take", "ios", "A")

        self.assertEqual(result.returncode, 1)
        self.assertIn("--session", result.stderr)
        self.assertEqual(json.loads(self.run_script("device.py", "take", "ios", "A", "--session", "x").stdout)["id"], "A")

    def test_lists_who_uses_each_one(self):
        self.take("one", "A")
        created = self.take("one", "A", "--new")["id"]
        self.change("B", state="Booted")
        self.make_every_note_old()

        listed = {device["id"]: device for device in self.output("one", "list", "ios")["devices"]}

        self.assertEqual({key: device["use"] for key, device in listed.items()}, dict(A="yours", B="running", T="free", **{created: "yours"}))
        self.assertEqual((listed[created]["session"], listed[created]["created"], listed[created]["hours"]), ("one", True, 2))
        self.assertIsNone(listed["T"]["session"])
        seen_by_another = {device["id"]: device["use"] for device in self.output("two", "list", "ios")["devices"]}
        self.assertEqual((seen_by_another["A"], seen_by_another[created]), ("free", "taken"))


class EmulatorTests(DeviceFixture):
    def setUp(self):
        super().setUp()
        self.avds = self.home / ".android/avd"
        self.add_emulator("Medium_Phone")

    def add_emulator(self, name, device="medium_phone"):
        folder = self.avds / (name + ".avd")
        folder.mkdir(parents=True)
        (folder / "config.ini").write_text(
            "AvdId={0}\navd.ini.displayname={0}\nhw.device.name={1}\nhw.lcd.width=1080\n"
            "image.sysdir.1=system-images/android-37.2/google_apis/arm64-v8a/\ntarget=android-37.2\n"
            "disk.dataPartition.path={2}/userdata-qemu.img\n".format(name, device, folder)
        )
        (folder / "userdata-qemu.img").write_text("the user's data")
        (self.avds / (name + ".ini")).write_text("path={}\npath.rel=avd/{}.avd\ntarget=android-37.2\n".format(folder, name))

    def start(self, name, program="/sdk/emulator/qemu/darwin-aarch64/qemu-system-aarch64 -avd "):
        with self.processes.open("a") as processes:
            processes.write("{}{} -no-snapshot-load\n".format(program, name))

    def take(self, session, *arguments):
        return self.output(session, "take", "android", *arguments)

    def test_takes_the_wanted_emulator_when_it_is_off(self):
        taken = self.take("one", "Medium_Phone")

        self.assertEqual((taken["id"], taken["system"], taken["created"]), ("Medium_Phone", "android-37.2", False))

    def test_creates_one_like_it_without_its_data_when_it_is_running(self):
        self.start("Medium_Phone")

        taken = self.take("one", "Medium_Phone")

        self.assertTrue(taken["created"])
        folder = self.avds / (taken["id"] + ".avd")
        self.assertEqual([file.name for file in folder.iterdir()], ["config.ini"])
        config = (folder / "config.ini").read_text()
        self.assertIn("AvdId={}\n".format(taken["id"]), config)
        self.assertIn("image.sysdir.1=system-images/android-37.2/google_apis/arm64-v8a/\n", config)
        self.assertNotIn("Medium_Phone\n", re.sub(r"(AvdId|displayname)=Atelier\S*", "", config))
        self.assertNotIn("userdata-qemu.img", config)
        self.assertIn("path={}\n".format(folder), (self.avds / (taken["id"] + ".ini")).read_text())

    def test_sees_a_running_emulator_in_any_form(self):
        for program in ("/Users/x/My SDK/emulator/qemu/qemu-system-aarch64 -avd ", "emulator @", "/sdk/emulator/emulator -avd "):
            with self.subTest(program=program):
                self.processes.write_text("")
                self.start("Medium_Phone", program)

                self.assertNotEqual(self.take(program, "Medium_Phone")["id"], "Medium_Phone")

    def test_finds_the_emulators_in_the_folder_that_the_user_chose(self):
        moved = self.tmp / "avds"
        self.avds.rename(moved)
        self.env["ANDROID_AVD_HOME"] = str(moved)

        self.assertEqual(self.take("one", "Medium_Phone")["id"], "Medium_Phone")

    def test_an_emulator_whose_name_starts_the_same_is_another_one(self):
        self.start("Medium_Phone_2")

        self.assertEqual(self.take("one", "Medium_Phone")["id"], "Medium_Phone")

    def test_does_not_use_an_emulator_of_another_model(self):
        self.add_emulator("Tablet", device="medium_tablet")
        self.start("Medium_Phone")

        self.assertTrue(self.take("one", "Medium_Phone")["created"])

    def test_two_sessions_never_get_the_same_one(self):
        ids = {self.take(session, "Medium_Phone")["id"] for session in ("one", "two", "three")}

        self.assertEqual(len(ids), 3)

    def test_boot_starts_it_once_and_gives_its_serial(self):
        self.start("Silent")
        self.start("Other")
        self.take("one", "Medium_Phone")

        self.assertEqual(self.output("one", "boot", "Medium_Phone")["serial"], "emulator-5558")
        self.assertEqual(self.output("one", "boot", "Medium_Phone")["serial"], "emulator-5558")
        self.assertEqual(self.processes.read_text().count("-avd Medium_Phone "), 1)

    def test_boot_finds_the_android_tools_in_the_sdk(self):
        sdk = self.tmp / "sdk"
        for folder, name in (("emulator", "emulator"), ("platform-tools", "adb")):
            (sdk / folder).mkdir(parents=True)
            (self.tools / name).rename(sdk / folder / name)
        self.env["PATH"] = os.pathsep.join([str(self.tools), "/usr/bin", "/bin"])
        self.env["ANDROID_HOME"] = str(sdk)
        self.take("one", "Medium_Phone")

        self.assertEqual(self.output("one", "boot", "Medium_Phone")["serial"], "emulator-5554")

    def test_boot_says_where_the_log_is_when_the_emulator_stops(self):
        self.write_tool("emulator", "#!/bin/sh\necho no space left\nexit 1\n")
        self.take("one", "Medium_Phone")

        result = self.run_as("one", "boot", "Medium_Phone")

        self.assertEqual(result.returncode, 1)
        self.assertIn("the emulator stopped", result.stderr)
        log = Path(re.search(r"\S+\.log", result.stderr).group())
        self.assertEqual(log.read_text(), "no space left\n")
        self.assertIn(self.home, log.parents)

    def test_release_leaves_an_emulator_that_the_user_started_after_its_boot_failed(self):
        working_emulator = (self.tools / "emulator").read_text()
        self.write_tool("emulator", "#!/bin/sh\necho no space left\nexit 1\n")
        self.take("one", "Medium_Phone")
        self.assert_fails("the emulator stopped", "one", "boot", "Medium_Phone")
        self.write_tool("emulator", working_emulator)
        self.start("Medium_Phone")

        self.assertEqual(self.output("one", "release")["left_running"], ["Medium_Phone"])

        self.assertIn("-avd Medium_Phone ", self.processes.read_text())

    def test_release_removes_the_data_of_the_one_it_created_when_its_ini_file_is_gone(self):
        created = self.take("one", "Medium_Phone", "--new")["id"]
        (self.avds / (created + ".ini")).unlink()

        self.assertEqual(self.output("one", "release")["released"], [created])

        self.assertFalse((self.avds / (created + ".avd")).exists())

    def test_release_stops_and_deletes_the_one_it_created(self):
        self.start("Silent")
        self.start("Medium_Phone")
        created = self.take("one", "Medium_Phone")["id"]
        self.output("one", "boot", created)

        self.output("one", "release")

        self.assertEqual(sorted(file.name for file in self.avds.iterdir()), ["Medium_Phone.avd", "Medium_Phone.ini"])
        self.assertIn("-avd Medium_Phone ", self.processes.read_text())
        self.assertNotIn(created, self.processes.read_text())
        self.assertEqual(list(self.home.glob(".local/state/atelier/**/*.log")), [])

    def test_release_finishes_a_delete_that_was_cut(self):
        created = self.take("one", "Medium_Phone", "--new")["id"]
        (self.avds / (created + ".avd/config.ini")).unlink()
        (self.avds / (created + ".avd")).rmdir()

        self.assertEqual(self.output("one", "release")["released"], [created])

        self.assertFalse((self.avds / (created + ".ini")).exists())

    def test_release_keeps_the_emulator_of_the_user_and_its_data(self):
        self.take("one", "Medium_Phone")
        self.output("one", "boot", "Medium_Phone")

        self.output("one", "release")

        self.assertTrue((self.avds / "Medium_Phone.avd/userdata-qemu.img").exists())
        self.assertNotIn("Medium_Phone", self.processes.read_text())

    def test_never_deletes_an_emulator_of_the_user_with_a_similar_name(self):
        self.add_emulator("Atelier_Phone")
        self.take("one", "Atelier_Phone")

        self.output("one", "release")

        self.assertTrue((self.avds / "Atelier_Phone.avd/userdata-qemu.img").exists())

    def test_does_not_delete_an_emulator_that_does_not_stop(self):
        self.start("Medium_Phone")
        created = self.take("one", "Medium_Phone")["id"]
        self.output("one", "boot", created)
        self.write_tool("adb", "#!/bin/sh\necho 'List of devices attached'\n")

        self.assert_fails("still running", "one", "release")

        self.assertTrue((self.avds / (created + ".avd")).exists())
        self.assertEqual(self.take("one", "Medium_Phone")["id"], created)


def load_device_module():
    spec = importlib.util.spec_from_file_location("device", str(REPO_ROOT / "scripts/device.py"))
    device = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(device)
    return device


class NotesTests(unittest.TestCase):
    def test_a_write_that_is_cut_keeps_the_note_that_was_there(self):
        device = load_device_module()
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        notes = device.Notes(Path(folder.name))
        notes.write({"id": "A", "session": "one"})

        def cut_write(path, text):
            path.open("w").close()
            raise OSError("killed")

        with mock.patch.object(device.Path, "write_text", cut_write):
            with self.assertRaises(OSError):
                notes.write({"id": "A", "session": "two"})

        self.assertEqual(notes.get("A"), {"id": "A", "session": "one"})
        self.assertEqual(notes.of("one"), {"A": {"id": "A", "session": "one"}})


class CreateTests(unittest.TestCase):
    def test_says_how_to_delete_a_simulator_when_its_creation_does_not_answer(self):
        device = load_device_module()
        like = device.Device("A", "iPhone 18 Pro", PHONE, IOS_27_0, "iOS 27.0", False)
        with mock.patch.object(device.subprocess, "run", side_effect=subprocess.TimeoutExpired("xcrun", 1)):
            with self.assertRaises(device.DeviceError) as raised:
                device.Simulators().create(like)

        message = str(raised.exception)
        self.assertIn("may exist", message)
        self.assertRegex(message, r'xcrun simctl delete "Atelier iPhone 18 Pro [0-9a-f]{8}"')


class RunTests(unittest.TestCase):
    def test_a_tool_that_does_not_answer_is_an_error_and_not_a_wait(self):
        device = load_device_module()
        with mock.patch.object(device.subprocess, "run", side_effect=subprocess.TimeoutExpired("adb", 1)) as run:
            with self.assertRaisesRegex(device.DeviceError, "adb devices did not answer"):
                device.run("adb", "devices")

        self.assertGreater(run.call_args[1]["timeout"], 0)


if __name__ == "__main__":
    unittest.main()
