import json
import os
import re
from datetime import timedelta

from .decision import Notice, joined
from .digest import digest
from .paths import PROJECTS, case_folder, is_inside
from .shell import git_calls

FOLDER = os.path.join(".state", "checkout-sessions")
RECENT = timedelta(hours=2)
BRANCH = re.compile(r"ref: refs/heads/([A-Za-z0-9._/-]{1,100})\n?")
ONLY_THE_SHELL_KNOWS = re.compile(r"[$`~]")


def _ago(seconds):
    minutes = int(seconds // 60)
    if minutes < 1:
        return "less than a minute ago"
    return "1 minute ago" if minutes == 1 else "{} minutes ago".format(minutes)


def _context_key(session, agent):
    return "{}/{}".format(digest(session), digest(agent))


def _valid_marks(marks):
    if not isinstance(marks, dict):
        return {}
    are_valid = (
        isinstance(mark, dict) and isinstance(mark.get("time"), (int, float)) and isinstance(mark.get("branch", ""), str)
        for mark in marks.values()
    )
    return marks if all(are_valid) else {}


def _valid_told(told):
    return told if isinstance(told, dict) and all(isinstance(time, (int, float)) for time in told.values()) else {}


class OtherSessions:
    """Notes which session last worked in each project's checkout, and tells another session about it once.

    It only tells: it never rejects an edit. An agent that a session called is part of that session.
    """

    def __init__(self, root, now):
        self._root = os.path.realpath(root)
        self._fold = case_folder(self._root)
        self._folder = os.path.join(self._root, FOLDER)
        self._now = now

    def record_edit(self, path, session, agent):
        project = self._project_of(path, least_parts=3)
        return self._visit(project, session, agent, works=True) if project and session else None

    def record_commit(self, command, cwd, session):
        for project in self._projects_committed_in(command, cwd):
            if session:
                self._visit(project, session, None, works=True)

    def notice_on_read(self, projects, session, agent):
        if not session:
            return None
        return joined([self._visit(project, session, agent, works=False) for project in projects])

    def reset(self, session):
        own = digest(session) + "/"
        for project in self._projects_with_state():
            state = self._load(project)
            kept = {key: time for key, time in state["told"].items() if not key.startswith(own)}
            if kept != state["told"]:
                self._save(project, dict(state, told=kept))

    def forget_stale(self):
        for project in self._projects_with_state():
            self._save(project, self._load(project))

    def _visit(self, project, session, agent, works):
        """With `agent` as None, the visit tells nothing."""
        state = self._load(project)
        own = digest(session)
        others = [mark for key, mark in state["marks"].items() if key != own]
        notice = None
        if others and agent is not None and _context_key(session, agent) not in state["told"]:
            state["told"][_context_key(session, agent)] = self._seconds()
            notice = self._notice(project, max(others, key=lambda mark: mark["time"]))
        if works:
            state["marks"][own] = {"time": self._seconds(), "branch": self._branch(project)}
        if works or notice or not state["marks"]:
            self._save(project, state)
        return notice

    def _notice(self, project, mark):
        branch = ", on branch {}".format(mark["branch"]) if mark.get("branch") else ""
        return Notice(
            "",
            "Atelier: another session worked on this checkout, {}/{}, {}{}. "
            "Before you edit, check `git status` and the branch, and do not delete or overwrite changes "
            "that this task did not make. To work in parallel, ask the user about a worktree.".format(
                PROJECTS, project, _ago(self._seconds() - mark["time"]), branch
            ),
        )

    def _seconds(self):
        return self._now().timestamp()

    def _load(self, project):
        """Without the marks that are no longer recent. Something that cannot be read counts as nothing."""
        try:
            with open(self._file(project), encoding="utf-8") as file:
                state = json.load(file)
        except (OSError, ValueError):
            state = {}
        state = state if isinstance(state, dict) else {}
        oldest = self._seconds() - RECENT.total_seconds()
        marks = {key: mark for key, mark in _valid_marks(state.get("marks")).items() if mark["time"] > oldest}
        return {"marks": marks, "told": _valid_told(state.get("told")) if marks else {}}

    def _save(self, project, state):
        path = self._file(project)
        if not state["marks"]:
            if os.path.lexists(path):
                os.remove(path)
            return
        os.makedirs(self._folder, exist_ok=True)
        temporary = "{}.{}.new".format(path, os.getpid())
        with open(temporary, "w", encoding="utf-8") as file:
            json.dump(state, file)
        os.replace(temporary, path)

    def _file(self, project):
        return os.path.join(self._folder, project + ".json")

    def _projects_with_state(self):
        try:
            names = os.listdir(self._folder)
        except OSError:
            return []
        return [name[: -len(".json")] for name in names if name.endswith(".json")]

    def _project_of(self, path, least_parts):
        target = os.path.realpath(path)
        if not is_inside(target, self._root, self._fold):
            return None
        parts = target.split(os.sep)[len(self._root.split(os.sep)) :]
        if len(parts) < least_parts or parts[0].lower() != PROJECTS:
            return None
        return parts[1]

    def _projects_committed_in(self, command, cwd):
        try:
            commits = [call for call in git_calls(command) if call.subcommand == "commit"]
        except ValueError:
            return []
        folders = [
            os.path.join(cwd or ".", *call.directories)
            for call in commits
            if not call.is_folder_hidden and not any(map(ONLY_THE_SHELL_KNOWS.search, call.directories))
        ]
        return list(filter(None, (self._project_of(folder, least_parts=2) for folder in folders)))

    def _branch(self, project):
        try:
            with open(os.path.join(self._root, PROJECTS, project, ".git", "HEAD"), encoding="utf-8") as head:
                found = BRANCH.fullmatch(head.read(200))
        except (OSError, ValueError):
            return ""
        return found.group(1) if found else ""
