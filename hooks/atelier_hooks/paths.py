import os
import tempfile

PROJECTS = "repositories"


def _ignores_case(path):
    return os.path.exists(path.upper()) and os.path.exists(path.lower())


def case_folder(root):
    return str.lower if _ignores_case(root) else str


def workspace_check(root, cwd):
    """The check takes the directories that lead to a folder from `cwd`, each relative to the one before."""
    root = os.path.realpath(root)
    fold = case_folder(root)

    def is_workspace_folder(directories):
        target = os.path.realpath(os.path.join(cwd or ".", *map(os.path.expanduser, directories)))
        if not is_inside(target, root, fold):
            return False
        parts = os.path.relpath(fold(target), fold(root)).split(os.sep)
        return not (parts[0] == PROJECTS and len(parts) > 1)

    return is_workspace_folder


def _system_temporary_folders():
    try:
        # It writes a file to try each folder, and raises when it can write in none, such as with a full disk.
        own = tempfile.gettempdir()
    except OSError:
        own = os.environ.get("TMPDIR")
    return ["/tmp", own] if own else ["/tmp"]


def temporary_check(root, folders=None):
    """The check takes a real path. Nothing in Atelier is temporary, wherever Atelier is."""
    root = os.path.realpath(root)
    folders = [os.path.realpath(folder) for folder in folders or _system_temporary_folders()]

    def is_temporary(path):
        in_a_temporary_folder = any(path != folder and is_inside(path, folder, str) for folder in folders)
        return in_a_temporary_folder and not is_inside(path, root, str)

    return is_temporary


def is_inside(target, folder, fold):
    folder = fold(folder)
    return os.path.commonpath([fold(target), folder]) == folder
