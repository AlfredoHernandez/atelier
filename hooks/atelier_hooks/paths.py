import os


def _ignores_case(path):
    return os.path.exists(path.upper()) and os.path.exists(path.lower())


def case_folder(root):
    return str.lower if _ignores_case(root) else str


def is_inside(target, folder, fold):
    folder = fold(folder)
    return os.path.commonpath([fold(target), folder]) == folder
