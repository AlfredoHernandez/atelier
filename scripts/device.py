#!/usr/bin/env python3
"""Gives each session its own simulator or emulator, so that two sessions never use the same one.
Prints JSON. Exit 0: done. Exit 1: it could not."""
import argparse
import fcntl
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

# Not in the Atelier folder: the devices are the same for every copy of Atelier on this computer.
STATE = Path.home() / ".local/state/atelier"
# A session may build for a while between taking a device and booting it.
SECONDS_TO_KEEP_IT_OFF = 3600
SECONDS_TO_ANSWER = 60
SECONDS_TO_BOOT = 300
SECONDS_TO_STOP = 60
CREATED_NAME = re.compile(r"^Atelier[ _](.+)[ _][0-9a-f]{8}$")
SDK_FOLDERS = ("$ANDROID_HOME", "$ANDROID_SDK_ROOT", "~/Library/Android/sdk", "~/Android/Sdk")


class DeviceError(Exception):
    pass


class NoAnswer(DeviceError):
    pass


class Device(NamedTuple):
    id: str
    name: str
    model: str
    image: str
    system: str
    is_running: bool

    @property
    def is_created(self):
        return CREATED_NAME.match(self.name) is not None

    @property
    def base_name(self):
        created = CREATED_NAME.match(self.name)
        return created.group(1) if created else self.name

    @property
    def version(self):
        return [int(number) for number in re.findall(r"\d+", self.system)]

    def is_like(self, other):
        return (self.model, self.image) == (other.model, other.image)

    def has_system(self, wanted):
        return wanted in (None, self.system, re.sub(r"^[A-Za-z]+[ -]", "", self.system))


def run(*command, timeout=SECONDS_TO_ANSWER):
    shown = " ".join([os.path.basename(command[0])] + list(command[1:3]))
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise NoAnswer("{} did not answer".format(shown))
    except OSError as error:
        raise DeviceError("cannot run {}: {}".format(shown, error.strerror))
    if result.returncode:
        raise DeviceError("{} failed: {}".format(shown, result.stderr.strip()))
    return result.stdout


def output_or_nothing(*command):
    try:
        return run(*command).strip()
    except DeviceError:
        return ""


def running_commands():
    return run("ps", "-axww", "-o", "command=").splitlines()


class Simulators:
    def devices(self):
        listed = json.loads(run("xcrun", "simctl", "list", "--json"))
        versions = {runtime["identifier"]: runtime for runtime in listed["runtimes"]}
        found = [
            (versions[runtime], device)
            for runtime, group in listed["devices"].items()
            for device in group
            if runtime in versions and device.get("isAvailable", True)
        ]
        names = {device["name"] for _, device in found}
        destinations = self._destinations_in_use()
        return [self._device(runtime, device, names, destinations) for runtime, device in found]

    def create(self, like):
        name = "Atelier {} {}".format(like.base_name, secrets.token_hex(4))
        try:
            udid = run("xcrun", "simctl", "create", name, like.model, like.image).split()[-1]
        except NoAnswer as error:
            raise DeviceError(
                '{}. The simulator may exist: if "xcrun simctl list devices" shows it, '
                'delete it with: xcrun simctl delete "{}"'.format(error, name)
            )
        return like._replace(id=udid, name=name, is_running=False)

    def boot(self, device):
        self._wait_until_booted(device)
        if device.is_created:
            self._turn_accessibility_on(device)

    def stop(self, device):
        try:
            run("xcrun", "simctl", "shutdown", device.id)
        except DeviceError as error:
            if "current state: Shutdown" not in str(error):
                raise

    def delete(self, device):
        run("xcrun", "simctl", "delete", device.id)

    def delete_unlisted(self, identifier):
        """`devices` leaves out a simulator whose system is not installed any more, but it still exists."""
        groups = json.loads(run("xcrun", "simctl", "list", "--json"))["devices"].values()
        names = [device["name"] for group in groups for device in group if device["udid"] == identifier]
        if not any(CREATED_NAME.match(name) for name in names):
            return
        try:
            run("xcrun", "simctl", "delete", identifier)
        except DeviceError as error:
            if "Invalid device" not in str(error):
                raise

    def _wait_until_booted(self, device):
        run("xcrun", "simctl", "bootstatus", device.id, "-b", timeout=SECONDS_TO_BOOT)

    def _turn_accessibility_on(self, device):
        """It is off in a new simulator, and tests that read the accessibility tree then never find the screen."""
        settings = ("xcrun", "simctl", "spawn", device.id, "defaults")
        keys = ("AccessibilityEnabled", "ApplicationAccessibilityEnabled")
        missing = [key for key in keys if output_or_nothing(*settings, "read", "com.apple.Accessibility", key) != "1"]
        for key in missing:
            run(*settings, "write", "com.apple.Accessibility", key, "-bool", "true")
        if missing:
            self.stop(device)
            self._wait_until_booted(device)

    def _device(self, runtime, device, names, destinations):
        is_wanted = any(self._is_destination(device, runtime, names, destination) for destination in destinations)
        return Device(
            id=device["udid"],
            name=device["name"],
            model=device["deviceTypeIdentifier"],
            image=runtime["identifier"],
            system="{} {}".format(runtime["platform"], runtime["version"]),
            is_running=device["state"] != "Shutdown" or is_wanted,
        )

    def _destinations_in_use(self):
        """xcodebuild boots its simulator only after the build: until then, the simulator looks free."""
        commands = [line for line in running_commands() if "xcodebuild" in line]
        return [destination for line in commands for destination in line.split("-destination ")[1:]]

    def _is_destination(self, device, runtime, names, destination):
        """`destination` has no end: `ps` shows no quotes, so the rest of the command follows the last value."""
        if "id=" + device["udid"] in destination:
            return True
        wanted_name = destination.partition("name=")[2]
        name = max((name for name in names if wanted_name.startswith(name)), key=len, default=None)
        system = re.search(r"\bOS=([\w.]+)", destination)
        return name == device["name"] and (not system or system.group(1) in ("latest", runtime["version"]))


class Emulators:
    def devices(self):
        running = self._running_names()
        return [self._device(ini, running) for ini in sorted(self._folder().glob("*.ini"))]

    def create(self, like):
        name = "Atelier_{}_{}".format(like.base_name, secrets.token_hex(4))
        source, target = self._data_folder(like.name), self._folder() / (name + ".avd")
        # Only the definition: the other files are the data of the original.
        lines = (source / "config.ini").read_text().splitlines()
        own_keys = ("AvdId", "avd.ini.displayname")
        kept = [line for line in lines if line.split("=")[0].strip() not in own_keys and str(source) not in line]
        target.mkdir()
        (target / "config.ini").write_text("\n".join([key + "=" + name for key in own_keys] + kept) + "\n")
        (self._folder() / (name + ".ini")).write_text(
            "avd.ini.encoding=UTF-8\npath={}\npath.rel=avd/{}\ntarget={}\n".format(target, target.name, like.system)
        )
        return like._replace(id=name, name=name, is_running=False)

    def boot(self, device):
        process = None if device.is_running else self._start(device)
        deadline = time.monotonic() + SECONDS_TO_BOOT
        while time.monotonic() < deadline:
            serial = self._serial(device.name)
            if serial and output_or_nothing(*self._adb(serial), "shell", "getprop", "sys.boot_completed") == "1":
                return serial
            if process and process.poll():
                raise DeviceError("the emulator stopped. Its log: {}".format(self._log(device)))
            time.sleep(1)
        raise DeviceError("{} did not boot. Its log: {}".format(device.name, self._log(device)))

    def stop(self, device):
        serial = self._serial(device.name)
        if serial:
            run(*self._adb(serial), "emu", "kill")
        deadline = time.monotonic() + (SECONDS_TO_STOP if serial else 0)
        while device.name in self._running_names():
            if time.monotonic() >= deadline:
                raise DeviceError("{} is still running".format(device.name))
            time.sleep(0.5)

    def delete(self, device):
        self._delete_data(device.name)
        # Last, so that a delete that was cut can run again: without this file, the emulator is not listed.
        (self._folder() / (device.name + ".ini")).unlink()

    def delete_unlisted(self, identifier):
        if CREATED_NAME.match(identifier):
            self._delete_data(identifier)

    def _delete_data(self, name):
        data = self._folder() / (name + ".avd")
        if data.exists():
            shutil.rmtree(data)
        if self._log_of(name).exists():
            self._log_of(name).unlink()

    def _start(self, device):
        with self._log(device).open("w") as log:
            return subprocess.Popen(
                [self._tool("emulator", "emulator"), "-avd", device.name],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )

    def _log(self, device):
        return self._log_of(device.name)

    def _log_of(self, name):
        return STATE / (name + ".log")

    def _device(self, ini, running):
        config = self._read(self._data_folder(ini.stem) / "config.ini")
        return Device(
            id=ini.stem,
            name=ini.stem,
            model=config.get("hw.device.name", ""),
            image=config.get("image.sysdir.1", ""),
            system=self._read(ini).get("target", ""),
            is_running=ini.stem in running,
        )

    def _folder(self):
        home = Path(os.environ.get("ANDROID_USER_HOME") or Path.home() / ".android")
        return Path(os.environ.get("ANDROID_AVD_HOME") or home / "avd")

    def _data_folder(self, name):
        return Path(self._read(self._folder() / (name + ".ini")).get("path", self._folder() / (name + ".avd")))

    def _read(self, path):
        if not path.exists():
            return {}
        pairs = (line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)
        return {key.strip(): value.strip() for key, value in pairs}

    def _running_names(self):
        commands = [line for line in running_commands() if "emulator" in line]
        return {name for line in commands for name in re.findall(r" (?:-avd |@)(\S+)", line)}

    def _tool(self, folder, name):
        found = shutil.which(name)
        folders = [Path(os.path.expandvars(sdk)).expanduser() for sdk in SDK_FOLDERS]
        for path in [found] + [sdk / folder / name for sdk in folders]:
            if path and os.path.exists(str(path)):
                return str(path)
        raise DeviceError("cannot find {}: set ANDROID_HOME".format(name))

    def _adb(self, serial):
        return self._tool("platform-tools", "adb"), "-s", serial

    def _serial(self, name):
        listed = run(self._tool("platform-tools", "adb"), "devices")
        for serial in re.findall(r"^emulator-\d+", listed, re.MULTILINE):
            answer = output_or_nothing(*self._adb(serial), "emu", "avd", "name").splitlines()
            if answer and answer[0].strip() == name:
                return serial
        return None


PLATFORMS = {"ios": Simulators, "android": Emulators}


class Notes:
    """Read and change them only inside `locked_notes`."""

    def __init__(self, folder):
        self._folder = folder

    def get(self, identifier):
        try:
            return json.loads(self._path(identifier).read_text())
        except (OSError, ValueError):
            return {}

    def of(self, session):
        notes = [self.get(path.stem) for path in sorted(self._folder.glob("*.json"))]
        return {note["id"]: note for note in notes if note.get("session") == session}

    def seconds_since(self, identifier):
        return time.time() - self._path(identifier).stat().st_mtime

    def write(self, note):
        """Through another file, so that a write that is cut never leaves half a note."""
        unfinished = self._path(note["id"]).with_suffix(".unfinished")
        unfinished.write_text(json.dumps(note))
        os.replace(str(unfinished), str(self._path(note["id"])))

    def remove(self, identifier):
        self._path(identifier).unlink()

    def _path(self, identifier):
        return self._folder / (identifier + ".json")


@contextmanager
def locked_notes():
    folder = STATE / "devices"
    folder.mkdir(parents=True, exist_ok=True)
    with open(str(STATE / "devices.lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield Notes(folder)


def use_of(device, notes, session):
    note = notes.get(device.id)
    if note.get("session") == session and (device.is_created or note["booted"] or not device.is_running):
        return "yours"
    if device.is_created:
        return "taken"
    if device.is_running:
        return "running"
    return "taken" if note and notes.seconds_since(device.id) < SECONDS_TO_KEEP_IT_OFF else "free"


def find_wanted(devices, wanted, system):
    matches = [device for device in devices if wanted in (device.id, device.name) and device.has_system(system)]
    if not matches:
        installed = ", ".join("{} ({})".format(device.name, device.system) for device in devices)
        raise DeviceError("{} is not installed. Installed: {}".format(wanted, installed or "none"))
    return max(matches, key=lambda device: device.version)


def own_notes(notes, session, identifiers):
    own = notes.of(session)
    for identifier in identifiers:
        if identifier not in own:
            raise DeviceError("{} is not taken by this session".format(identifier))
    return [own[identifier] for identifier in identifiers or own]


def take(options):
    platform = PLATFORMS[options.platform]()
    with locked_notes() as notes:
        devices = platform.devices()
        wanted = find_wanted(devices, options.device, options.system)
        alike = [wanted] + [device for device in devices if device.is_like(wanted)]
        by_use = {
            use_of(device, notes, options.session): device
            for device in reversed(alike)
            if device.is_created or not options.new
        }
        chosen = by_use.get("yours") or by_use.get("free") or platform.create(wanted)
        is_booted = chosen.is_running and notes.get(chosen.id)["booted"]
        notes.write(
            {"id": chosen.id, "platform": options.platform, "session": options.session, "booted": is_booted}
        )
    return {"id": chosen.id, "name": chosen.name, "system": chosen.system, "created": chosen.is_created}


def boot(options):
    with locked_notes() as notes:
        [note] = own_notes(notes, options.session, [options.device])
        platform = PLATFORMS[note["platform"]]()
        device = find_wanted(platform.devices(), options.device, None)
        if use_of(device, notes, options.session) != "yours":
            raise DeviceError("someone else started {}: run take again to get another one".format(device.name))
        notes.write(dict(note, booted=True))
    try:
        return {"id": device.id, "serial": platform.boot(device)}
    except DeviceError:
        if not is_running_now(platform, device):
            forget_boot(note)
        raise


def is_running_now(platform, device):
    """True also when it cannot tell: a device that did not answer in time may still be starting."""
    try:
        return any(found.id == device.id and found.is_running for found in platform.devices())
    except DeviceError:
        return True


def forget_boot(note):
    """So that `release` does not stop the device if the user starts it later."""
    with locked_notes() as notes:
        if notes.get(note["id"]).get("session") == note["session"]:
            notes.write(dict(note, booted=False))


def put_away(note):
    """Returns False if it left the device running, because someone else started it."""
    platform = PLATFORMS[note["platform"]]()
    listed = [device for device in platform.devices() if device.id == note["id"]]
    if not listed:
        platform.delete_unlisted(note["id"])
    for device in listed:
        if device.is_running and not (device.is_created or note["booted"]):
            return False
        if device.is_running:
            platform.stop(device)
        if device.is_created:
            platform.delete(device)
    return True


def platform_of_created(identifier):
    for name, platform in PLATFORMS.items():
        try:
            devices = platform().devices()
        except (DeviceError, OSError):
            continue
        if any(device.id == identifier and device.is_created for device in devices):
            return name
    return None


def adopt_lost_devices(notes, session, identifiers):
    """A created device with no session in its note is of nobody, and only `release <id>` can remove it."""
    for identifier in identifiers:
        platform = None if notes.get(identifier).get("session") else platform_of_created(identifier)
        if platform:
            notes.write({"id": identifier, "platform": platform, "session": session, "booted": True})


def release(options):
    with locked_notes() as notes:
        adopt_lost_devices(notes, options.session, options.devices)
        own = own_notes(notes, options.session, options.devices)
        for note in own:
            # As new, so that no other session takes the device while this one stops it without the lock.
            notes.write(note)
    result, failures = {"released": [], "left_running": []}, []
    for note in own:
        try:
            result["released" if put_away(note) else "left_running"].append(note["id"])
        except (DeviceError, OSError) as error:
            failures.append(str(error))
            continue
        with locked_notes() as notes:
            notes.remove(note["id"])
    if failures:
        raise DeviceError("could not release all, run release again: {}".format("; ".join(failures)))
    return result


def list_devices(options):
    def described(device, notes):
        session = notes.get(device.id).get("session")
        return {
            "id": device.id,
            "name": device.name,
            "system": device.system,
            "use": use_of(device, notes, options.session),
            "created": device.is_created,
            "session": session,
            "hours": int(notes.seconds_since(device.id) // 3600) if session else None,
        }

    with locked_notes() as notes:
        return {"devices": [described(device, notes) for device in PLATFORMS[options.platform]().devices()]}


def parse(arguments):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--session", default=os.environ.get("CLAUDE_CODE_SESSION_ID"))
    parser = argparse.ArgumentParser(prog="device.py", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    taking = commands.add_parser("take", parents=[common], help="reserve a free device like the wanted one")
    taking.add_argument("platform", choices=PLATFORMS)
    taking.add_argument("device", help="UDID, simulator name or AVD name")
    taking.add_argument("--system", help="such as 27.0")
    taking.add_argument("--new", action="store_true", help="only one that this script created, with no user data")
    taking.set_defaults(action=take)
    booting = commands.add_parser("boot", parents=[common], help="start a device that this session took, and wait")
    booting.add_argument("device", metavar="id")
    booting.set_defaults(action=boot)
    releasing = commands.add_parser("release", parents=[common], help="turn off what this session took")
    releasing.add_argument("devices", nargs="*", metavar="id", help="default: all that this session took")
    releasing.set_defaults(action=release)
    listing = commands.add_parser("list", parents=[common], help="show the installed devices and who uses them")
    listing.add_argument("platform", choices=PLATFORMS)
    listing.set_defaults(action=list_devices)
    return parser.parse_args(arguments)


def main(arguments):
    options = parse(arguments)
    if not options.session:
        raise DeviceError("this tool gives no session ID: pass --session <name>, the same one each time")
    print(json.dumps(options.action(options), indent=2))


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (DeviceError, OSError) as error:
        print("device: {}".format(error), file=sys.stderr)
        sys.exit(1)
