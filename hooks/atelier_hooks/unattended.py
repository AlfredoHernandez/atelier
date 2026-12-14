import hashlib
import json
import os
from datetime import datetime, timedelta

from .decision import Notice, deny
from .digest import digest

FOLDER = os.path.join(".state", "unattended")
REQUEST = "pending.json"
DEFAULT_LIMIT = timedelta(hours=12)
YES = {"sí", "si", "dale", "ok", "yes", "go"}
EXPECTED = '{"project": "<name>", "features": [{"name": "...", "done": "..."}], "until": "<optional ISO 8601 time with offset>"}'


class InvalidRequest(ValueError):
    pass


def _text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise InvalidRequest("'{}' must be a non-empty text".format(field))
    return value


def _features(value):
    if not isinstance(value, list) or not value:
        raise InvalidRequest("'features' must be a non-empty list")
    for feature in value:
        if not isinstance(feature, dict):
            raise InvalidRequest("each feature must be an object")
        _text(feature.get("name"), "name")
        _text(feature.get("done"), "done")
    return value


def _time(value):
    try:
        moment = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        raise InvalidRequest("'until' must be an ISO 8601 time")
    if moment.tzinfo is None:
        raise InvalidRequest("'until' needs a time zone offset")
    return moment


def _sha256(content):
    return hashlib.sha256(content).hexdigest()


def _is_yes(prompt):
    return prompt.strip().lower().rstrip(".!") in YES


def _remove(*paths):
    for path in paths:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass


class UnattendedMode:
    """The user turns it on by confirming, in their next message, a request that a hook showed them."""

    def __init__(self, root, now):
        self._root = os.path.realpath(root)
        self._folder = os.path.join(self._root, FOLDER)
        self._now = now

    def check_edit(self, path, tool):
        target = os.path.realpath(path)
        if tool == "Delete":
            return None
        inside = os.path.commonpath([target, self._folder]) == self._folder
        if not inside or target == os.path.join(self._folder, REQUEST):
            return None
        return deny("Atelier: only the hooks write in {}. Write a request to {} instead.".format(FOLDER, os.path.join(FOLDER, REQUEST)))

    def record_request(self, path, session, agent):
        request_file = os.path.join(self._folder, REQUEST)
        if os.path.realpath(path) != request_file or agent or not session:
            return None
        with open(request_file, "rb") as source:
            content = source.read()
        try:
            request = self._parse(content)
        except InvalidRequest as problem:
            _remove(request_file)
            return Notice("", "Atelier: the unattended mode request is not valid: {}. Write it again as {}.".format(problem, EXPECTED))
        os.replace(request_file, self._pending(session))
        with open(self._hash(session), "w") as target:
            target.write(_sha256(content))
        message = "Atelier: unattended mode for {}: {}, until {}. Answer yes in your next message to turn it on.".format(
            request["project"], "; ".join("{name} (done: {done})".format(**f) for f in request["features"]), self._shown(self._expiry(request))
        )
        return Notice(message, "{} Wait for the user's answer and do not start the work yet.".format(message))

    def answer(self, session, prompt):
        pending = self._pending(session)
        if not session or not os.path.exists(pending):
            return None
        with open(pending, "rb") as source:
            content = source.read()
        confirmed = self._stored_hash(session) == _sha256(content) and _is_yes(prompt)
        _remove(pending, self._hash(session))
        try:
            request = self._parse(content) if confirmed else None
        except InvalidRequest:
            request = None
        if request is None:
            cancelled = "Atelier: the unattended mode request was cancelled. To try again, write a new request."
            return Notice(cancelled, cancelled)
        active = dict(request, expires_at=self._expiry(request).isoformat())
        active.pop("until", None)
        with open(self._active(session), "w") as target:
            json.dump(active, target)
        line = self._line(session, active)
        return Notice(line, line)

    def restore(self, session):
        active_file = self._active(session)
        if not session or not os.path.exists(active_file):
            return None
        try:
            with open(active_file) as source:
                active = json.load(source)
            expired = self._now() >= _time(active["expires_at"])
        except (ValueError, KeyError, TypeError):
            expired = True
        if expired:
            _remove(active_file)
            return None
        return Notice("", self._line(session, active))

    def end(self, session):
        if session:
            _remove(self._pending(session), self._hash(session), self._active(session))

    def _parse(self, content):
        try:
            request = json.loads(content.decode("utf-8"))
        except ValueError:
            raise InvalidRequest("it is not JSON")
        if not isinstance(request, dict):
            raise InvalidRequest("it is not a JSON object")
        _text(request.get("project"), "project")
        _features(request.get("features"))
        if "until" in request and _time(request["until"]) <= self._now():
            raise InvalidRequest("'until' has passed")
        return request

    def _expiry(self, request):
        return _time(request["until"]) if "until" in request else self._now() + DEFAULT_LIMIT

    def _line(self, session, active):
        return "Atelier: Unattended mode on until {} for {}: {}. File {}.".format(
            self._shown(_time(active["expires_at"])),
            active["project"],
            ", ".join(feature["name"] for feature in active["features"]),
            os.path.join(FOLDER, os.path.basename(self._active(session))),
        )

    def _shown(self, moment):
        return moment.isoformat(timespec="minutes")

    def _stored_hash(self, session):
        try:
            with open(self._hash(session)) as source:
                return source.read()
        except FileNotFoundError:
            return None

    def _pending(self, session):
        return os.path.join(self._folder, "pending-{}.json".format(digest(session)))

    def _hash(self, session):
        return os.path.join(self._folder, "pending-{}.sha256".format(digest(session)))

    def _active(self, session):
        return os.path.join(self._folder, "{}.json".format(digest(session)))
