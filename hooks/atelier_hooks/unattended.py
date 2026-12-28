import hashlib
import json
import os
import re
import unicodedata
from datetime import datetime, timedelta

from .decision import Notice, deny
from .digest import digest
from .paths import case_folder, is_inside

FOLDER = os.path.join(".state", "unattended")
REQUEST = "pending.json"
DEFAULT_LIMIT = timedelta(hours=12)
LONGEST_LIMIT = timedelta(days=7)
MAX_TEXT = 500
LINE_BREAKING_CATEGORIES = {"Cc", "Cf", "Zl", "Zp"}
YES = {"sí", "si", "dale", "ok", "yes", "go"}
EXPECTED = (
    '{"project": "<name>", "features": [{"name": "...", "done": "..."}], '
    '"until": "<optional ISO 8601 time with offset>", "device": "<optional Android emulator name for slow tests>"}'
)
EMULATOR_NAME = re.compile(r"[A-Za-z0-9._-]+")


class InvalidRequest(ValueError):
    pass


def _text(value, field):
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT:
        raise InvalidRequest("'{}' must be a non-empty text of at most {} characters".format(field, MAX_TEXT))
    if any(unicodedata.category(character) in LINE_BREAKING_CATEGORIES for character in value):
        raise InvalidRequest("'{}' must be one line, without control or invisible characters".format(field))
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
        # Python 3.9, which macOS ships, does not read a final "Z".
        moment = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except (AttributeError, TypeError, ValueError):
        raise InvalidRequest("'until' must be an ISO 8601 time")
    if moment.tzinfo is None:
        raise InvalidRequest("'until' needs a time zone offset")
    return moment


def _sha256(content):
    return hashlib.sha256(content).hexdigest()


def is_yes(prompt):
    return unicodedata.normalize("NFC", prompt).strip().lower().rstrip(".!") in YES


def _read_bytes(path):
    with open(path, "rb") as source:
        return source.read()


def _remove(*paths):
    for path in paths:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass


def _device_note(request):
    if "device" not in request:
        return ""
    return " Slow tests may uninstall the app and its data on {}.".format(request["device"])


class UnattendedMode:
    def __init__(self, root, now):
        self._root = os.path.realpath(root)
        self._folder = os.path.join(self._root, FOLDER)
        self._request_file = os.path.join(self._folder, REQUEST)
        self._now = now
        self._fold = case_folder(self._root)

    def check_edit(self, path, tool):
        target = os.path.realpath(path)
        if tool == "Delete" or not is_inside(target, self._folder, self._fold) or self._same_path(target, self._request_file):
            return None
        return deny("Atelier: only the hooks write in {}. Write a request to {} instead.".format(FOLDER, os.path.join(FOLDER, REQUEST)))

    def record_request(self, path, session, agent):
        if not self._same_path(os.path.realpath(path), self._request_file) or not session:
            return None
        if agent:
            _remove(self._request_file)
            return Notice("", "Atelier: a subagent wrote {}, so it was deleted. Only the main agent writes the request.".format(os.path.join(FOLDER, REQUEST)))
        try:
            content = _read_bytes(self._request_file)
            request = self._parse(content)
            self._keep_pending(session, content)
        except FileNotFoundError:
            return Notice("", "Atelier: the unattended mode request is not there. Write it again as {}.".format(EXPECTED))
        except OSError as problem:
            return Notice("", "Atelier: the unattended mode request could not be saved, so the mode stays off: {}".format(problem))
        except InvalidRequest as problem:
            _remove(self._request_file)
            return Notice("", "Atelier: the unattended mode request is not valid: {}. Write it again as {}.".format(problem, EXPECTED))
        message = self._request_message(request)
        return Notice(message, "{} Wait for the user's answer and do not start the work yet.".format(message))

    def answer(self, session, prompt):
        pending = self._pending(session)
        if not session or not os.path.exists(pending):
            return None
        content = _read_bytes(pending)
        confirmed = self._stored_hash(session) == _sha256(content) and is_yes(prompt)
        _remove(pending, self._hash(session))
        try:
            request = self._parse(content) if confirmed else None
        except InvalidRequest:
            request = None
        if request is None:
            cancelled = "Atelier: the unattended mode request was cancelled. To try again, write a new request."
            return Notice(cancelled, cancelled)
        try:
            line = self._turn_on(session, request)
        except OSError as problem:
            line = "Atelier: unattended mode could not be turned on, so it is off: {}".format(problem)
        return Notice(line, line)

    def restore(self, session):
        active_file = self._active(session)
        if not session or not os.path.exists(active_file):
            return None
        try:
            with open(active_file) as source:
                active = json.load(source)
            line = self._line(session, active)
            expired = self._now() >= _time(active["expires_at"])
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
            expired = True
        if expired:
            _remove(active_file)
            return None
        return Notice("", line)

    def end(self, session):
        if session:
            _remove(self._pending(session), self._hash(session), self._active(session))

    def _same_path(self, path, other):
        return self._fold(path) == self._fold(other)

    def _parse(self, content):
        try:
            request = json.loads(content.decode("utf-8"))
        except ValueError:
            raise InvalidRequest("it is not JSON")
        if not isinstance(request, dict):
            raise InvalidRequest("it is not a JSON object")
        _text(request.get("project"), "project")
        _features(request.get("features"))
        if "until" in request:
            self._check_limit(_time(request["until"]))
        if "device" in request and not EMULATOR_NAME.fullmatch(_text(request["device"], "device")):
            raise InvalidRequest("'device' must be one Android emulator name, such as Medium_Phone")
        return request

    def _check_limit(self, moment):
        remaining = moment - self._now()
        if remaining <= timedelta(0):
            raise InvalidRequest("'until' has passed")
        if remaining > LONGEST_LIMIT:
            raise InvalidRequest("'until' must be at most {} days from now".format(LONGEST_LIMIT.days))

    def _keep_pending(self, session, content):
        os.replace(self._request_file, self._pending(session))
        with open(self._hash(session), "w") as target:
            target.write(_sha256(content))

    def _turn_on(self, session, request):
        expiry = _time(request["until"]) if "until" in request else self._now() + DEFAULT_LIMIT
        active = {"project": request["project"], "features": request["features"], "expires_at": expiry.isoformat()}
        if "device" in request:
            active["device"] = request["device"]
        with open(self._active(session), "w") as target:
            json.dump(active, target)
        return self._line(session, active)

    def _request_message(self, request):
        limit = self._shown(_time(request["until"])) if "until" in request else "12 hours after your yes"
        features = "; ".join("{} (done: {})".format(feature["name"], feature["done"]) for feature in request["features"])
        return "Atelier: unattended mode for {}: {}, until {}.{} Answer yes in your next message to turn it on.".format(
            request["project"], features, limit, _device_note(request)
        )

    def _line(self, session, active):
        return "Atelier: Unattended mode on until {} for {}: {}.{} File {}.".format(
            self._shown(_time(active["expires_at"])),
            active["project"],
            ", ".join(feature["name"] for feature in active["features"]),
            _device_note(active),
            os.path.join(FOLDER, os.path.basename(self._active(session))),
        )

    def _shown(self, moment):
        return moment.astimezone(self._now().tzinfo).isoformat(timespec="minutes")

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
