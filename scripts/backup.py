#!/usr/bin/env python3
"""Copies the text notes and the local config of this workspace to <folder>/<UTC time>/. It deletes nothing.
With --status, prints one line when a backup is due, for the workspace check.
Exit 0: done, or nothing to copy. Exit 2: it could not run."""
import fnmatch
import json
import math
import os
import shlex
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

USAGE = "usage: atelier backup <folder>"
ROOT = Path(__file__).resolve().parent.parent
NOTES = Path("memories/knowledge")
CONFIG = Path("config")
REGISTRY = CONFIG / "repositories.local.json"
STATE = Path(".state/backup.json")
SETUP_CHOICES = {CONFIG / "open.local.json", CONFIG / "installed-agents.local.json"}
LOCAL_CONFIG = "*.local.*"
TEXT_SUFFIXES = {".md", ".txt", ".json", ".yml", ".yaml"}
CONFIG_SUFFIXES = {".json", ".md", ".swiftformat"}
MEDIA_FOLDERS = ("demo-*", "verify-*")
MAX_BYTES = 1024 * 1024
UNFINISHED = ".unfinished"
MAX_AGE_DAYS = 14
DAY = 24 * 60 * 60
SKIP_REASONS = {
    "link": ("link", "links"),
    "media": ("in a media folder", "in media folders"),
    "kind": ("not a text file", "not text files"),
    "size": ("over 1 MB", "over 1 MB"),
}


class BackupError(Exception):
    pass


class UnreadableNotes(BackupError):
    pass


def now():
    """Seconds since 1970. The tests set ATELIER_NOW."""
    return int(os.environ.get("ATELIER_NOW") or time.time())


def is_inside(path, folder):
    """Compares the folders themselves: on a disk that ignores the letter case, the same one has many names."""
    current = nearest_folder(path)
    while not os.path.samefile(current, folder):
        parent = os.path.dirname(current)
        if parent == current:
            return False
        current = parent
    return True


def skip_reason(path, suffixes):
    if path.is_symlink():
        return "link"
    if path.name.startswith(".") or path.suffix.lower() not in suffixes or not path.is_file():
        return "kind"
    return "size" if path.stat().st_size > MAX_BYTES else None


def is_media_folder(name):
    return any(fnmatch.fnmatch(name, pattern) for pattern in MEDIA_FOLDERS)


def cannot_read(error):
    raise UnreadableNotes(f"cannot read {error.filename}: {error.strerror}")


def count_files(folder):
    """Counts what it can read: the backup skips this folder anyway."""
    return sum(len(files) for _, _, files in os.walk(folder))


def walk_notes(root, skipped):
    for parent, folders, files in os.walk(root / NOTES, onerror=cannot_read):
        parent = Path(parent)
        kept = []
        for name in sorted(folders):
            if (parent / name).is_symlink():
                skipped["link"] += 1
            elif parent.parent == root / NOTES and is_media_folder(name):
                skipped["media"] += count_files(parent / name)
            elif not name.startswith("."):
                kept.append(name)
        folders[:] = kept
        yield from (parent / name for name in sorted(files))


def note_files(root, skipped):
    notes = root / NOTES
    if not notes.is_dir():
        return []
    if any(folder.is_symlink() for folder in (notes, notes.parent)):
        print(f"warning: {NOTES} is a link: its notes were not copied", file=sys.stderr)
        return []
    return [path for path in walk_notes(root, skipped) if not counts_as_skipped(path, skipped, TEXT_SUFFIXES)]


def counts_as_skipped(path, skipped, suffixes):
    reason = skip_reason(path, suffixes)
    if reason:
        skipped[reason] += 1
    return reason


def config_files(root, skipped):
    config = root / CONFIG
    if not config.is_dir() or config.is_symlink():
        return []
    local = sorted(path for path in config.iterdir() if fnmatch.fnmatch(path.name, LOCAL_CONFIG))
    return [path for path in local if not counts_as_skipped(path, skipped, CONFIG_SUFFIXES)]


def files_to_copy(root):
    skipped = Counter()
    files = config_files(root, skipped) + note_files(root, skipped)
    return [path.relative_to(root) for path in files], skipped


def registry_has_projects(path):
    try:
        return bool(json.loads(path.read_text())["repositories"])
    except (OSError, ValueError, KeyError, TypeError):
        return True


def is_worth_a_backup(root, files):
    """The setup writes a registry with no projects, and can write its choices again: they are nothing to lose."""
    kept = [path for path in files if path not in SETUP_CHOICES]
    return any(path != REGISTRY or registry_has_projects(root / path) for path in kept)


def nearest_folder(path):
    while not os.path.isdir(path):
        path = os.path.dirname(path)
    return path


def git_would_commit(destination):
    folder = nearest_folder(destination)
    try:
        inside = subprocess.run(["git", "-C", folder, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        if inside.returncode != 0:
            return None
        # With the slash, a pattern for folders such as `backups/` matches one that does not exist yet.
        as_folder = destination.rstrip(os.sep) + os.sep
        ignored = subprocess.run(["git", "-C", folder, "check-ignore", "-q", "--", as_folder], capture_output=True)
    except OSError:
        return None
    return None if ignored.returncode == 0 else inside.stdout.strip()


def checked_destination(argument, root):
    destination = os.path.realpath(os.path.abspath(argument))
    if is_inside(destination, str(root)):
        raise BackupError(
            f"{destination} is inside Atelier: a backup there is lost with the workspace. Give a folder outside it"
        )
    repository = git_would_commit(destination)
    if repository:
        raise BackupError(
            f"{destination} is in the git repository {repository} and git does not ignore it: "
            "a commit there could publish your notes. Give another folder, or add it to that .gitignore"
        )
    return Path(destination)


def make_private_folders(folder):
    missing = []
    while not folder.is_dir():
        missing.append(folder)
        folder = folder.parent
    for folder in reversed(missing):
        folder.mkdir(mode=0o700)
        folder.chmod(0o700)


def copy_private(source, target):
    make_private_folders(target.parent)
    reading = os.open(source, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(reading, "rb") as origin:
        writing = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(writing, "wb") as copy:
            copy.write(origin.read(MAX_BYTES + 1))
    target.chmod(0o600)


def write_state(root, moment, destination):
    state = root / STATE
    state.parent.mkdir(parents=True, exist_ok=True)
    temporary = state.with_name(state.name + ".new")
    temporary.write_text(json.dumps({"time": moment, "folder": str(destination)}))
    os.replace(temporary, state)


def skipped_text(skipped):
    total = sum(skipped.values())
    if not total:
        return ""
    parts = [f"{skipped[key]} {SKIP_REASONS[key][skipped[key] > 1]}" for key in SKIP_REASONS if skipped[key]]
    return f" Skipped {total}: {', '.join(parts)}."


def back_up(argument, root):
    destination = checked_destination(argument, root)
    try:
        files, skipped = files_to_copy(root)
    except UnreadableNotes as error:
        raise BackupError(f"{error}. Nothing was copied")
    if not files:
        print("Nothing to back up: no notes and no local config.")
        return
    moment = now()
    copy = destination / time.strftime("%Y-%m-%dT%H%M%SZ", time.gmtime(moment))
    unfinished = copy.with_name(copy.name + UNFINISHED)
    for folder in (copy, unfinished):
        if folder.exists() or folder.is_symlink():
            raise BackupError(f"{folder} already exists: run it again in a second")
    make_private_folders(unfinished)
    try:
        for path in files:
            copy_private(root / path, unfinished / path)
    except OSError as error:
        raise BackupError(f"the copy stopped: {error}. The part that it copied is in {unfinished}: delete it")
    unfinished.rename(copy)
    write_state(root, moment, destination)
    print(f"Backup done: {len(files)} file{'s' if len(files) > 1 else ''} in {copy}.{skipped_text(skipped)}")


def last_backup(root):
    try:
        state = json.loads((root / STATE).read_text())
        moment, folder = state["time"], state["folder"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    is_number = isinstance(moment, (int, float)) and not isinstance(moment, bool)
    is_valid = is_number and math.isfinite(moment) and moment <= now() and isinstance(folder, str)
    return (moment, folder) if is_valid else None


def status(root):
    try:
        files, _ = files_to_copy(root)
    except UnreadableNotes as error:
        return f"your notes cannot be backed up: {error}"
    if not is_worth_a_backup(root, files):
        return None
    last = last_backup(root)
    if last is None:
        return "your notes and local config have no backup. Run: atelier backup <folder>, with a folder outside Atelier"
    days = int((now() - last[0]) // DAY)
    if days <= MAX_AGE_DAYS:
        return None
    folder = shlex.quote(last[1])
    return f"the last backup of your notes and local config is {days} days old. Run: atelier backup {folder}"


def main(arguments):
    if arguments == ["--status"]:
        line = status(ROOT)
        if line:
            print(line)
        return 0
    if len(arguments) != 1 or arguments[0].startswith("-"):
        raise BackupError(USAGE)
    back_up(arguments[0], ROOT)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (BackupError, OSError, ValueError) as error:
        print(f"backup: {error}", file=sys.stderr)
        sys.exit(2)
