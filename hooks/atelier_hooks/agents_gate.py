import os
import shutil
import sys

from .decision import deny
from .digest import digest
from .paths import PROJECTS, case_folder, is_inside


def _last_change(folder):
    paths = [folder]
    for parent, folders, files in os.walk(folder):
        paths.extend(os.path.join(parent, name) for name in folders + files)
    return max(os.lstat(path).st_mtime for path in paths)


class AgentsGate:
    """Each session, and each subagent, has its own context and must read for itself."""

    def __init__(self, root):
        self._root = os.path.realpath(root)
        self._fold = case_folder(self._root)
        self._state = os.path.join(self._root, ".state", "agents-read")

    def record_read(self, path, session, agent):
        target = self._real(path)
        read = [project for project in self._projects() if self._real(self._agents_file(project)) == target]
        for project in read:
            self._note_read(self._marker(project, session, agent))
        return sorted(read)

    def _note_read(self, marker):
        try:
            os.makedirs(os.path.dirname(marker), exist_ok=True)
            open(marker, "w").close()
        except OSError as problem:
            print("Atelier: the read could not be noted: {}".format(problem), file=sys.stderr)

    def check_edit(self, path, session, agent):
        project = self._project_of(path)
        if project is None or path.lower().endswith(".md"):
            return None
        name = "{}/{}/AGENTS.md".format(PROJECTS, project)
        if not os.path.isfile(self._agents_file(project)):
            return deny(
                "Atelier: the project has no AGENTS.md. Before editing code, "
                "suggest that the user create {}, then read it.".format(name)
            )
        if os.path.exists(self._marker(project, session, agent)):
            return None
        return deny("Atelier: first read {} with the file read tool, then retry the edit.".format(name))

    def reset(self, session):
        shutil.rmtree(self._session_folder(session), ignore_errors=True)

    def forget_sessions_unused_since(self, timestamp, current_session):
        current = digest(current_session)
        for name in self._names_in(self._state):
            folder = os.path.join(self._state, name)
            is_session = os.path.isdir(folder) and not os.path.islink(folder)
            if is_session and name != current and _last_change(folder) < timestamp:
                shutil.rmtree(folder, ignore_errors=True)

    def _projects(self):
        return self._names_in(os.path.join(self._root, PROJECTS))

    def _names_in(self, folder):
        try:
            return os.listdir(folder)
        except FileNotFoundError:
            return []

    def _real(self, path):
        return self._fold(os.path.realpath(path))

    def _project_of(self, path):
        target = os.path.realpath(path)
        if not is_inside(target, self._root, self._fold):
            return None
        parts = target.split(os.sep)[len(self._root.split(os.sep)) :]
        # macOS paths are case-insensitive.
        if len(parts) < 3 or parts[0].lower() != PROJECTS:
            return None
        return parts[1]

    def _agents_file(self, project):
        return os.path.join(self._root, PROJECTS, project, "AGENTS.md")

    def _session_folder(self, session):
        return os.path.join(self._state, digest(session))

    def _marker(self, project, session, agent):
        return os.path.join(self._session_folder(session), digest(agent), project)
