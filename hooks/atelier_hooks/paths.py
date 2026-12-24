import os

PROJECTS = "repositories"


def _ignores_case(path):
    return os.path.exists(path.upper()) and os.path.exists(path.lower())


def case_folder(root):
    return str.lower if _ignores_case(root) else str


def workspace_folder(root, cwd):
    """Tells whether a folder, as the directories that lead to it from `cwd`, is in Atelier and in no project."""
    root = os.path.realpath(root)
    fold = case_folder(root)

    def is_workspace_folder(directories):
        target = os.path.realpath(os.path.join(cwd or ".", *map(os.path.expanduser, directories)))
        if not is_inside(target, root, fold):
            return False
        parts = os.path.relpath(fold(target), fold(root)).split(os.sep)
        return not (parts[0] == PROJECTS and len(parts) > 1)

    return is_workspace_folder


def is_inside(target, folder, fold):
    folder = fold(folder)
    return os.path.commonpath([fold(target), folder]) == folder
