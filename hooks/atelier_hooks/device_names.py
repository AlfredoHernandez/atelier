import os
import re

from .decision import ask, deny, strictest
from .flags import options_before_separator
from .shell import SHELLS, program_calls

BOOTED = "booted"
XCRUN_OPTIONS_WITH_VALUE = ("--sdk", "-sdk", "--toolchain", "-toolchain")
SIMCTL_OPTIONS_WITH_VALUE = ("--set", "--profiles", "-a")
NAMES_NO_DEVICE = {"list", "help"}
TAKES_SEVERAL_DEVICES = {"erase", "delete", "shutdown", "pbsync", "pair"}
UNPARSEABLE_BOOTED = re.compile(r"(?<![\"'])\bsimctl\s+(?!list\b|help\b)[a-z_]+\s+(?:-\S+\s+)*[\"']?booted\b")

GRADLE = {"gradlew", "gradle"}
CONNECTED_TESTS = re.compile(r"(?:.*:)?connected(?:\w*AndroidTest|Check)")
# The task after one of these does not run.
GRADLE_OPTIONS_WITH_A_TASK = ("-x", "--exclude-task", "--task")
DRY_RUN = {"-m", "--dry-run"}
SERIAL_IN_THE_COMMAND = re.compile(r"\bANDROID_SERIAL=(?:\"[^\"]|'[^']|[^\s;&|\"'])")

NAME_THE_SIMULATOR = deny(
    "Atelier: nothing ran. 'booted' is whichever simulator is on, and it can be the one of another session. "
    "Name the device by its UDID, as the `atelier-device` skill says: `xcrun simctl <subcommand> <udid> ...`."
)
NAME_THE_EMULATOR = ask(
    "Atelier: with no ANDROID_SERIAL in the command, Gradle's connected tests run on every connected device, "
    "also on those of other sessions, and can uninstall the app there. The agent should set "
    "`ANDROID_SERIAL=<serial>` before the command, as the `atelier-device` skill says."
)


def _after_options(arguments, with_value):
    index = 0
    while index < len(arguments) and arguments[index][:1] in ("-", "+"):
        index += 2 if arguments[index] in with_value else 1
    return arguments[index:]


def _arguments_of(tool_names, call, launchers, launcher_options_with_value=()):
    """None when the call runs another program."""
    if call.program in tool_names:
        return call.arguments
    words = _after_options(call.arguments, launcher_options_with_value) if call.program in launchers else []
    return words[1:] if words and os.path.basename(words[0]) in tool_names else None


def _devices(arguments):
    words = [word for word in options_before_separator(arguments, SIMCTL_OPTIONS_WITH_VALUE) if not word.startswith("-")]
    if not words or words[0] in NAMES_NO_DEVICE:
        return []
    return words[1:] if words[0] in TAKES_SEVERAL_DEVICES else words[1:2]


def _uses_the_booted_simulator(call):
    arguments = _arguments_of({"simctl"}, call, {"xcrun"}, XCRUN_OPTIONS_WITH_VALUE)
    return arguments is not None and BOOTED in _devices(arguments)


def _requested_words(arguments):
    return [word for before, word in zip(["", *arguments], arguments) if before not in GRADLE_OPTIONS_WITH_A_TASK]


def _runs_connected_tests(call):
    arguments = _arguments_of(GRADLE, call, SHELLS)
    if arguments is None or not DRY_RUN.isdisjoint(arguments):
        return False
    return any(map(CONNECTED_TESTS.fullmatch, _requested_words(arguments)))


def _check_call(call, command):
    if _uses_the_booted_simulator(call):
        return NAME_THE_SIMULATOR
    if _runs_connected_tests(call) and not SERIAL_IN_THE_COMMAND.search(command):
        return NAME_THE_EMULATOR
    return None


def check_device_names(command):
    try:
        return strictest([_check_call(call, command) for call in program_calls(command)])
    except ValueError:
        return NAME_THE_SIMULATOR if UNPARSEABLE_BOOTED.search(command) else None
