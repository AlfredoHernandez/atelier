"""Reads the ## Project commands section of a project's AGENTS.md, and what the files of a repo show about it.
The format is in docs/project-commands.md."""
import difflib
import fnmatch
import os
import re
import shlex
import shutil

SECTION = re.compile(r"^## Project commands\n(.*?)(?=^## |\Z)", re.DOTALL | re.MULTILINE)
FIELD = re.compile(r"^- ([A-Z][A-Za-z ]*):(?: (.*))?$")
REQUIRED_FIELDS = ["Platform", "Build", "Fast tests", "Slow tests", "Format", "Tickets", "CI"]
COMMAND_FIELDS = ["Build", "Fast tests", "Slow tests", "Module tests", "Format", "Checks"]
CHOICES = {
    "Platform": ["ios", "macos", "android", "none"],
    "CI": ["github-actions", "xcode-cloud", "none"],
    "Ticket review": ["yes", "no"],
    "Review": ["light", "balanced", "strict"],
    "PR artifacts": ["yes", "no"],
}
PATTERN_FIELDS = ["Skip tests for", "Light review for", "Balanced review for", "Strict review for"]
KNOWN_FIELDS = set(REQUIRED_FIELDS + COMMAND_FIELDS + PATTERN_FIELDS + list(CHOICES))
CLOSE_NAME = 0.8
DRAFT_NOTE = "Draft by Atelier:"
GUIDE = "docs/project-commands.md"

SWIFT_FILES = ("*.xcodeproj", "*.xcworkspace", "Package.swift")
GRADLE_FILES = ("gradlew", "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts")
ANDROID_BUILD_FILES = (*GRADLE_FILES[1:], "libs.versions.toml")
ANDROID_PLUGIN = "com.android"
MAX_BUILD_FILE_BYTES = 512 * 1024
XCODE_CLOUD_SCRIPTS = "ci_scripts"
SWIFT_PLATFORMS = {"ios", "macos"}
NOT_A_PROGRAM = re.compile(r"^(?:[A-Za-z_][A-Za-z0-9_]*=|[^A-Za-z0-9_./~-])")
SHELL_WORDS = frozenset(
    ". cd pushd popd for if while until case test export unset set source eval exec time command echo printf".split()
)


def section_lines(text):
    """None when the file has no section."""
    section = SECTION.search(text)
    return None if section is None else section.group(1).splitlines()


def _known_field_like(name):
    """None for a name that is like no field: a line of a list of notes under the fields."""
    return next(iter(difflib.get_close_matches(name, sorted(KNOWN_FIELDS), n=1, cutoff=CLOSE_NAME)), None)


def fields_in(lines):
    """The (name, value) of each line with the name of a field, or one close to it, in their order.
    A name can be there twice."""
    found = (FIELD.match(line) for line in lines)
    fields = [(match.group(1), (match.group(2) or "").strip()) for match in found if match]
    return [(name, value) for name, value in fields if name in KNOWN_FIELDS or _known_field_like(name)]


def _names_in(folder):
    try:
        return sorted(os.listdir(folder))
    except OSError:
        return []


def _matches(name, patterns):
    return any(fnmatch.fnmatch(name, pattern) for pattern in patterns)


def _folders_below(project):
    """One folder down, where a monorepo keeps its app."""
    names = [name for name in _names_in(project) if not name.startswith(".")]
    return [os.path.join(project, name) for name in names if os.path.isdir(os.path.join(project, name))]


def _has(folder, patterns):
    return any(_matches(name, patterns) for name in _names_in(folder))


def _has_below(project, patterns):
    folders = [folder for folder in _folders_below(project) if not _matches(os.path.basename(folder), patterns)]
    return any(_has(folder, patterns) for folder in folders)


def _names_the_android_plugin(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            return ANDROID_PLUGIN in file.read(MAX_BUILD_FILE_BYTES)
    except OSError:
        return False


def _is_android(project):
    folders = [project, *_folders_below(project)]
    files = (os.path.join(folder, name) for folder in folders for name in _names_in(folder) if name in ANDROID_BUILD_FILES)
    return any(map(_names_the_android_plugin, files))


def shown_platforms(project):
    swift = SWIFT_PLATFORMS if _has(project, SWIFT_FILES) or _has_below(project, SWIFT_FILES) else set()
    return swift | ({"android"} if _is_android(project) else set())


def _first_named(project, pattern):
    return next((name for name in _names_in(project) if fnmatch.fnmatch(name, pattern)), None)


def _xcode_build(option, file_name):
    scheme = file_name.rsplit(".", 1)[0]
    words = ["xcodebuild", "build", option, file_name, "-scheme", scheme, "-destination", "generic/platform=iOS Simulator"]
    return {"Platform": "ios", "Build": "`{}`".format(" ".join(map(shlex.quote, words)))}


def _swift_guesses(project):
    if os.path.isfile(os.path.join(project, "Package.swift")):
        return {"Platform": "ios", "Build": "`swift build`", "Fast tests": "`swift test`"}
    workspace = _first_named(project, "*.xcworkspace")
    if workspace:
        return _xcode_build("-workspace", workspace)
    return _xcode_build("-project", _first_named(project, "*.xcodeproj"))


def _gradle_guesses(project):
    gradle = "./gradlew" if os.path.isfile(os.path.join(project, "gradlew")) else "gradle"
    if not _is_android(project):
        return {"Build": "`{} assemble`".format(gradle), "Fast tests": "`{} test`".format(gradle)}
    return {
        "Platform": "android",
        "Build": "`{} assembleDebug`".format(gradle),
        "Fast tests": "`{} testDebugUnitTest`".format(gradle),
    }


def _build_guesses(project):
    """What the project's own folder shows wins over a folder below: a shared Gradle build can hold an Xcode project."""
    if _has(project, SWIFT_FILES):
        return _swift_guesses(project)
    if _has(project, GRADLE_FILES):
        return _gradle_guesses(project)
    if _has_below(project, SWIFT_FILES):
        return {"Platform": "ios"}
    return {"Platform": "android"} if _is_android(project) else {}


def _ci_guess(project):
    workflows = _names_in(os.path.join(project, ".github", "workflows"))
    if any(name.endswith((".yml", ".yaml")) for name in workflows):
        return {"CI": "github-actions"}
    has_scripts = any(os.path.isdir(os.path.join(folder, XCODE_CLOUD_SCRIPTS)) for folder in [project, *_folders_below(project)])
    return {"CI": "xcode-cloud"} if has_scripts else {}


def guessed_fields(project):
    """Only the fields that the files of the repo show. A draft writes `none` in the others, and says so."""
    return {**_build_guesses(project), **_ci_guess(project)}


def _listed(names):
    return names[0] if len(names) == 1 else "{} and {}".format(", ".join(names[:-1]), names[-1])


def _sentence(start, names, end):
    return "{} {}{} ".format(start, _listed(names), end) if names else ""


def draft(project):
    guesses = guessed_fields(project)
    guessed = [name for name in REQUIRED_FIELDS if name in guesses]
    not_known = [name for name in REQUIRED_FIELDS if name not in guesses]
    lines = ["- {}: {}".format(name, guesses.get(name, "none")) for name in REQUIRED_FIELDS]
    note = (
        "{} nobody checked these lines. {}{}"
        "This file is new and git does not track it: check each line, fix it, delete this note "
        "and commit the file in the project. The format is in `{}` of Atelier. "
        "An agent that reads this note shows these lines to the user "
        "and asks them to confirm before it uses any of them."
    ).format(
        DRAFT_NOTE,
        _sentence("It guessed", guessed, " from the files in this repo."),
        _sentence("It does not know", not_known, ": there, `none` means not known, not that the project has none."),
        GUIDE,
    )
    title = os.path.basename(os.path.abspath(project))
    return "# {}\n\n## Project commands\n\n{}\n\n{}\n".format(title, "\n".join(lines), note)


def _command_of(value):
    """The text in the backticks that start the value, "" for `none`, and None for any other shape."""
    if re.match(r"none\b", value):
        return ""
    command = re.match(r"`([^`]+)`", value)
    return command.group(1) if command else None


def _program_finding(command, project):
    words = command.split()
    program = words[0].rstrip(";") if words else ""
    if not program or NOT_A_PROGRAM.match(program) or program in SHELL_WORDS:
        return None
    if "/" in program:
        path = os.path.join(project, os.path.expanduser(program))
        return None if os.path.exists(path) else "the script '{}' is not in the project".format(program)
    return None if shutil.which(program) else "the program '{}' is not on your PATH".format(program)


def _value_finding(name, value, project):
    if name in CHOICES:
        choice = value.split()[0].strip("`") if value else ""
        return None if choice in CHOICES[name] else "'{}' is not one of {}".format(choice, ", ".join(CHOICES[name]))
    if name in COMMAND_FIELDS:
        command = _command_of(value)
        return "write the command in backticks, or 'none'" if command is None else _program_finding(command, project)
    return None


def _field_findings(fields, project):
    seen = set()
    for name, value in fields:
        if name not in KNOWN_FIELDS:
            yield "unknown field '{}': no tool reads it. Is it '{}'?".format(name, _known_field_like(name))
        elif name in seen:
            yield "'{}' is there more than once".format(name)
        else:
            finding = _value_finding(name, value, project)
            if finding:
                yield "{}: {}".format(name, finding)
        seen.add(name)


def _platform_finding(platform, project):
    """Nothing for `none`: the user may have chosen it for a repo that shows a platform."""
    shown = shown_platforms(project)
    if platform == "none" or platform not in CHOICES["Platform"] or platform in shown:
        return None
    if SWIFT_PLATFORMS & shown:
        return "Platform is {}, but the repo shows Swift code: is it ios or macos?".format(platform)
    if "android" in shown:
        return "Platform is {}, but the repo shows an Android build: is it android?".format(platform)
    looked_for = "no Android build" if platform == "android" else "no Xcode project and no Swift package"
    return "Platform is {}, but the repo shows {}".format(platform, looked_for)


def findings(text, project):
    lines = section_lines(text)
    if lines is None:
        return ["AGENTS.md has no '## Project commands' section"]
    fields = fields_in(lines)
    names = [name for name, _ in fields]
    found = list(_field_findings(fields, project))
    found.extend("missing field: {}".format(name) for name in REQUIRED_FIELDS if name not in names)
    platform = dict(reversed(fields)).get("Platform", "")
    found.append(_platform_finding(platform.split()[0] if platform else "", project))
    if any(line.startswith(DRAFT_NOTE) for line in lines):
        found.append("the draft note is still there: check each line, then delete the note")
    return [finding for finding in found if finding]
