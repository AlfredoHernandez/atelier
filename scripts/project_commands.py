"""Reads the ## Project commands section of a project's AGENTS.md, and what the files of a repo show about it.
The format is in docs/project-commands.md."""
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
# A longer line that starts like a field is a sentence with a colon in it.
MAX_WORDS_IN_A_NAME = 3
DRAFT_NOTE = "Draft by Atelier:"
GUIDE = "docs/project-commands.md"

SWIFT_FILES = ("*.xcodeproj", "*.xcworkspace", "Package.swift")
GRADLE_FILES = ("gradlew", "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts")
SWIFT_PLATFORMS = {"ios", "macos"}
GRADLE_PLATFORMS = {"android"}
NOT_A_PROGRAM = re.compile(r"^(?:[A-Za-z_][A-Za-z0-9_]*=|[^A-Za-z0-9_./~-])")
SHELL_WORDS = frozenset("cd for if while until case test export set source eval exec time command echo printf".split())


def section_lines(text):
    """None when the file has no section."""
    section = SECTION.search(text)
    return None if section is None else section.group(1).splitlines()


def fields_in(lines):
    """The (name, value) of each line written as a field, in their order. A name can be there twice."""
    found = (FIELD.match(line) for line in lines)
    fields = [(match.group(1), (match.group(2) or "").strip()) for match in found if match]
    return [(name, value) for name, value in fields if len(name.split()) <= MAX_WORDS_IN_A_NAME]


def _names_in(folder):
    try:
        return sorted(os.listdir(folder))
    except OSError:
        return []


def _matches(name, patterns):
    return any(fnmatch.fnmatch(name, pattern) for pattern in patterns)


def _shows(project, patterns):
    """In the project's folder or one folder down, where a monorepo keeps its app."""
    top = _names_in(project)
    folders = [name for name in top if not name.startswith(".") and os.path.isdir(os.path.join(project, name))]
    below = (name for folder in folders if not _matches(folder, patterns) for name in _names_in(os.path.join(project, folder)))
    return any(_matches(name, patterns) for name in [*top, *below])


def shown_platforms(project):
    swift = SWIFT_PLATFORMS if _shows(project, SWIFT_FILES) else set()
    gradle = GRADLE_PLATFORMS if _shows(project, GRADLE_FILES) else set()
    return swift | gradle


def _first_named(project, pattern):
    return next((name for name in _names_in(project) if fnmatch.fnmatch(name, pattern)), None)


def _xcode_build(option, file_name):
    scheme = file_name.rsplit(".", 1)[0]
    words = ["xcodebuild", "build", option, file_name, "-scheme", scheme, "-destination", "generic/platform=iOS Simulator"]
    return {"Platform": "ios", "Build": "`{}`".format(" ".join(map(shlex.quote, words)))}


def _swift_guesses(project):
    if os.path.isfile(os.path.join(project, "Package.swift")):
        return {"Platform": "ios", "Build": "`swift build`", "Fast tests": "`swift test`"}
    for option, pattern in (("-workspace", "*.xcworkspace"), ("-project", "*.xcodeproj")):
        file_name = _first_named(project, pattern)
        if file_name:
            return _xcode_build(option, file_name)
    return {"Platform": "ios"}


def _gradle_guesses(project):
    if not any(os.path.isfile(os.path.join(project, name)) for name in GRADLE_FILES):
        return {"Platform": "android"}
    gradle = "./gradlew" if os.path.isfile(os.path.join(project, "gradlew")) else "gradle"
    return {
        "Platform": "android",
        "Build": "`{} assembleDebug`".format(gradle),
        "Fast tests": "`{} testDebugUnitTest`".format(gradle),
    }


def _has_workflow(project):
    workflows = _names_in(os.path.join(project, ".github", "workflows"))
    return any(name.endswith((".yml", ".yaml")) for name in workflows)


def guessed_fields(project):
    """Only the fields that the files of the repo show. The others are `none` in a draft."""
    guesses = {}
    if _shows(project, SWIFT_FILES):
        guesses = _swift_guesses(project)
    elif _shows(project, GRADLE_FILES):
        guesses = _gradle_guesses(project)
    if _has_workflow(project):
        guesses["CI"] = "github-actions"
    return guesses


def _listed(names):
    return names[0] if len(names) == 1 else "{} and {}".format(", ".join(names[:-1]), names[-1])


def draft(project):
    guesses = guessed_fields(project)
    names = [name for name in REQUIRED_FIELDS if name in guesses]
    guessed = "It guessed {} from the files in this repo. ".format(_listed(names)) if names else ""
    lines = ["- {}: {}".format(name, guesses.get(name, "none")) for name in REQUIRED_FIELDS]
    note = (
        "{} nobody checked these lines. {}Where the repo does not show a value, it wrote `none`. "
        "Check each line, fix it and delete this note. The format is in `{}` of Atelier. "
        "An agent that reads this note tells the user that these commands are guesses."
    ).format(DRAFT_NOTE, guessed, GUIDE)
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
        choice = value.split()[0] if value else ""
        return None if choice in CHOICES[name] else "'{}' is not one of {}".format(choice, ", ".join(CHOICES[name]))
    if name in COMMAND_FIELDS:
        command = _command_of(value)
        return "write the command in backticks, or 'none'" if command is None else _program_finding(command, project)
    return None


def _field_findings(fields, project):
    seen = set()
    for name, value in fields:
        if name not in KNOWN_FIELDS:
            yield "unknown field '{}': no tool reads it. Fix its name, or write it as a note under the list".format(name)
        elif name in seen:
            yield "'{}' is there more than once".format(name)
        else:
            finding = _value_finding(name, value, project)
            if finding:
                yield "{}: {}".format(name, finding)
        seen.add(name)


def _platform_finding(platform, project):
    shown = shown_platforms(project)
    if platform not in CHOICES["Platform"] or platform in shown:
        return None
    if SWIFT_PLATFORMS & shown:
        return "Platform is {}, but the repo shows Swift code: is it ios or macos?".format(platform)
    if GRADLE_PLATFORMS & shown:
        return "Platform is {}, but the repo shows a Gradle build: is it android?".format(platform)
    if platform == "none":
        return None
    looked_for = "no Gradle build" if platform == "android" else "no Xcode project and no Swift package"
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
