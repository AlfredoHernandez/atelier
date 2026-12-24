import json
import os
import re
from datetime import datetime, timedelta

from .decision import Notice, deny
from .digest import digest
from .paths import case_folder, is_inside
from .publishing import REMOTE, UPSTREAM_OPTIONS
from .repository import GitRepository

PROJECTS = "repositories"
FOLDER = os.path.join(".state", "release")
LIMIT = timedelta(hours=4)
VERSION = re.compile(r"v?(\d+)\.(\d+)\.(\d+)", re.ASCII)
COMMAND = re.compile(
    r"release[ \t]+(?P<project>[\w.-]+)[ \t]+(?:(?P<bump>patch|minor|major)|v?(?P<version>\d+\.\d+\.\d+))\.?",
    re.ASCII | re.IGNORECASE,
)


def _next_version(tags, bump):
    released = [tuple(map(int, match.groups())) for match in map(VERSION.fullmatch, tags) if match]
    if not released:
        return None
    major, minor, patch = max(released)
    following = {"major": (major + 1, 0, 0), "minor": (major, minor + 1, 0), "patch": (major, minor, patch + 1)}
    return ".".join(map(str, following[bump]))


def is_release_command(text):
    return COMMAND.fullmatch(text.strip()) is not None


def _notice(text):
    return Notice(text, text)


class ReleasePermission:
    """Agents' reports also arrive as user prompts, always with text around them.

    So only a prompt that is the whole command, and nothing else, gives the permission.
    """

    def __init__(self, root, now, repository_at=GitRepository):
        self._root = os.path.realpath(root)
        self._folder = os.path.join(self._root, FOLDER)
        self._now = now
        self._repository_at = repository_at

    def request(self, session, agent, text, unattended):
        command = COMMAND.fullmatch(text.strip())
        if not session or agent or not (command or unattended):
            return None
        self.end(session)
        if unattended:
            return _notice("Atelier: unattended mode makes no releases, so no release is allowed.") if command else None
        return _notice(self._allow(session, command))

    def _allow(self, session, command):
        project = self._project_named(command.group("project"))
        if project is None:
            return "Atelier: there is no project '{}' with its own git repository in {}/, so no release is allowed.".format(
                command.group("project"), PROJECTS
            )
        version = command.group("version") or _next_version(
            self._repository_at(self._path_of(project)).tags(), command.group("bump").lower()
        )
        if version is None:
            return "Atelier: {0} has no version tag to count from. Send the exact version: release {0} 1.0.0".format(project)
        expires_at = self._now() + LIMIT
        try:
            self._save(session, project, version, expires_at)
        except OSError as problem:
            return "Atelier: the release permission could not be saved, so the hook asks as usual: {}".format(problem)
        return self._line(project, version, expires_at)

    def restore(self, session):
        active = self._active(session)
        return Notice("", self._line(*active)) if active else None

    def end(self, session):
        try:
            os.remove(self._file(session))
        except OSError:
            pass

    def covers(self, session, agent, cwd, call):
        words = [word for word in call.arguments if word not in UPSTREAM_OPTIONS]
        if agent or call.subcommand != "push" or call.options or len(words) != 2 or words[0] != REMOTE:
            return False
        active = self._active(session)
        if not active:
            return False
        project, version, _ = active
        directory = os.path.realpath(os.path.join(cwd or ".", *call.directories))
        return directory == os.path.realpath(self._path_of(project)) and self._is_release_ref(directory, version, words[1])

    def check_edit(self, path, tool):
        if tool == "Delete" or not is_inside(os.path.realpath(path), self._folder, case_folder(self._root)):
            return None
        return deny("Atelier: only the hooks write in {}. The user allows a release with the command in the chat.".format(FOLDER))

    def _is_release_ref(self, directory, version, refspec):
        repository, branch = self._repository_at(directory), "release/" + version
        if not repository.is_top_level():
            return False
        if refspec == "{0}:refs/heads/{0}".format(branch):
            return repository.is_branch(branch)
        return any(
            refspec == "refs/tags/{0}:refs/tags/{0}".format(tag) and tag in repository.tags() for tag in (version, "v" + version)
        )

    def _project_named(self, name):
        try:
            projects = os.listdir(os.path.join(self._root, PROJECTS))
        except FileNotFoundError:
            return None
        project = next((project for project in projects if project.lower() == name.lower()), None)
        return project if project and self._repository_at(self._path_of(project)).is_top_level() else None

    def _path_of(self, project):
        return os.path.join(self._root, PROJECTS, project)

    def _save(self, session, project, version, expires_at):
        os.makedirs(self._folder, exist_ok=True)
        active = {"project": project, "version": version, "expires_at": expires_at.isoformat()}
        with open(self._file(session), "w") as target:
            json.dump(active, target)

    def _active(self, session):
        if not session:
            return None
        try:
            with open(self._file(session), encoding="utf-8") as source:
                active = json.load(source)
            project, version, expires_at = active["project"], active["version"], datetime.fromisoformat(active["expires_at"])
            is_valid = isinstance(project, str) and isinstance(version, str) and self._now() < expires_at
        except (OSError, ValueError, KeyError, TypeError):
            return None
        return (project, version, expires_at) if is_valid else None

    def _line(self, project, version, expires_at):
        return (
            "Atelier: the user asked to release {0} {1}, until {2}. Without a question from this hook, the main agent can push "
            "only these, each alone in its command: `git -C <path> push -u origin release/{1}:refs/heads/release/{1}` and "
            "`git -C <path> push origin refs/tags/<tag>:refs/tags/<tag>`, where <tag> is {1} or v{1}."
        ).format(project, version, expires_at.astimezone(self._now().tzinfo).isoformat(timespec="minutes"))

    def _file(self, session):
        return os.path.join(self._folder, "{}.json".format(digest(session)))
