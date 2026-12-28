import contextlib
import json
import math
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


def _valid_mark(mark):
    if not isinstance(mark, dict) or not isinstance(mark.get("branch", ""), str):
        return None
    time = mark.get("time")
    return mark if isinstance(time, (int, float)) and math.isfinite(time) else None


def _valid_told(told):
    return told if isinstance(told, dict) and all(isinstance(time, (int, float)) for time in told.values()) else {}


def _read(path):
    """Something that cannot be read counts as nothing."""
    try:
        with open(path, encoding="utf-8") as file:
            state = json.load(file)
    except (OSError, ValueError, RecursionError):
        state = {}
    state = state if isinstance(state, dict) else {}
    return {"mark": _valid_mark(state.get("mark")), "told": _valid_told(state.get("told"))}


def _names_in(folder):
    try:
        return os.listdir(folder)
    except OSError:
        return []


class OtherSessions:
    """It only tells: it never rejects an edit. An agent that a session called is part of that session.

    Each session writes only its own file, so two sessions that save at the same time lose nothing.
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
        own = digest(session)
        for project in self._projects_with_state():
            mine = self._recent(project).get(own)
            if mine and mine["told"]:
                self._save(project, own, dict(mine, told={}))

    def forget_stale(self):
        for project in self._projects_with_state():
            self._recent(project)

    def _visit(self, project, session, agent, works):
        """With `agent` as None, the visit tells nothing."""
        states = self._recent(project)
        own = digest(session)
        mine = states.get(own, {"mark": None, "told": {}})
        others = [state["mark"] for key, state in states.items() if key != own and state["mark"]]
        notice = None
        if others and agent is not None and digest(agent) not in mine["told"]:
            mine["told"][digest(agent)] = self._seconds()
            notice = self._notice(project, max(others, key=lambda mark: mark["time"]))
        if works:
            mine["mark"] = {"time": self._seconds(), "branch": self._branch(project)}
        if works or notice:
            self._save(project, own, mine)
        return notice

    def _notice(self, project, mark):
        branch = ", on branch {}".format(mark["branch"]) if mark.get("branch") else ""
        return Notice(
            "",
            "Atelier: another session worked on this checkout, {}/{}, {}{}. "
            "It may be closed now. Before you edit, check `git status` and the branch, and do not delete or overwrite changes "
            "that this task did not make. To work in parallel, ask the user about a worktree.".format(
                PROJECTS, project, _ago(self._seconds() - mark["time"]), branch
            ),
        )

    def _seconds(self):
        return self._now().timestamp()

    def _recent(self, project):
        """Each session's state, with no mark that is no longer recent.
        When no session has a recent mark, it deletes the project's state: what a session was told ends with it."""
        folder = os.path.join(self._folder, project)
        names = [name for name in _names_in(folder) if name.endswith(".json")]
        states = {name[: -len(".json")]: _read(os.path.join(folder, name)) for name in names}
        oldest = self._seconds() - RECENT.total_seconds()
        for state in states.values():
            if state["mark"] and state["mark"]["time"] <= oldest:
                state["mark"] = None
        if any(state["mark"] for state in states.values()):
            return states
        self._delete(folder)
        return {}

    def _delete(self, folder):
        for name in _names_in(folder):
            with contextlib.suppress(OSError):
                os.remove(os.path.join(folder, name))
        with contextlib.suppress(OSError):
            os.rmdir(folder)

    def _save(self, project, session_key, state):
        path = os.path.join(self._folder, project, session_key + ".json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        temporary = "{}.{}.new".format(path, os.getpid())
        with open(temporary, "w", encoding="utf-8") as file:
            json.dump(state, file)
        os.replace(temporary, path)

    def _projects_with_state(self):
        return [name for name in _names_in(self._folder) if os.path.isdir(os.path.join(self._folder, name))]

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
