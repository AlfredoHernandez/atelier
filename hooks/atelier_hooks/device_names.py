import re

from .decision import ask, deny, strictest
from .flags import options_before_separator
from .shell import program_calls

BOOTED = "booted"
XCRUN_OPTIONS_WITH_VALUE = ("--sdk", "-sdk", "--toolchain", "-toolchain")
SIMCTL_OPTIONS_WITH_VALUE = ("--set", "--profiles")
NAMES_NO_DEVICE = {"list", "help"}
TAKES_SEVERAL_DEVICES = {"erase", "delete", "shutdown", "pbsync", "pair"}
UNPARSEABLE_BOOTED = re.compile(r"(?<![\"'])\bsimctl\s+(?!list\b|help\b)[a-z_]+\s+(?:-\S+\s+)*[\"']?booted\b")

GRADLE = {"gradlew", "gradle"}
CONNECTED_TESTS = re.compile(r"(?:.*:)?connected\w*AndroidTest")
SERIAL_IN_THE_COMMAND = re.compile(r"\bANDROID_SERIAL=[^\s;&|]")

NAME_THE_SIMULATOR = deny(
    "Atelier: nothing ran. 'booted' is whichever simulator is on, and it can be the one of another session. "
    "Name the device by its UDID, as the `atelier-device` skill says: `xcrun simctl <subcommand> <udid> ...`."
)
NAME_THE_EMULATOR = ask(
    "Atelier: with no ANDROID_SERIAL in the command, Gradle's connected tests run on every connected device, "
    "also on those of other sessions, and can uninstall the app there. The agent should set "
    "`ANDROID_SERIAL=<serial>` before the command, as the `atelier-device` skill says."
)


def _simctl_arguments(call):
    if call.program == "simctl":
        return call.arguments
    words = options_before_separator(call.arguments, XCRUN_OPTIONS_WITH_VALUE) if call.program == "xcrun" else []
    tool = next((index for index, word in enumerate(words) if not word.startswith("-")), None)
    return words[tool + 1 :] if tool is not None and words[tool] == "simctl" else None


def _devices(arguments):
    """The words where `simctl` reads a device: the first one after the subcommand, or each one for a few subcommands."""
    words = [word for word in options_before_separator(arguments, SIMCTL_OPTIONS_WITH_VALUE) if not word.startswith("-")]
    if not words or words[0] in NAMES_NO_DEVICE:
        return []
    return words[1:] if words[0] in TAKES_SEVERAL_DEVICES else words[1:2]


def _uses_the_booted_simulator(call):
    arguments = _simctl_arguments(call)
    return arguments is not None and BOOTED in _devices(arguments)


def _runs_connected_tests(call):
    return call.program in GRADLE and any(map(CONNECTED_TESTS.fullmatch, call.arguments))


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
