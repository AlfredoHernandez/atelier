import os

from .decision import ask, deny
from .paths import case_folder, is_inside

READ_MARKERS = os.path.join(".state", "agents-read")
PROTECTED = (
    "hooks",
    os.path.join(".claude", "settings.json"),
    os.path.join(".claude", "settings.local.json"),
    os.path.join(".cursor", "hooks.json"),
)


class OwnFiles:
    """A clone of Atelier inside the workspace is a project like any other: its hooks are not the ones that run."""

    def __init__(self, root):
        self._root = os.path.realpath(root)
        self._fold = case_folder(self._root)

    def check_edit(self, path, tool):
        folder, file_name = os.path.split(path)
        targets = [os.path.realpath(path), os.path.join(os.path.realpath(folder), file_name)]
        if self._contains(READ_MARKERS, targets):
            return None if tool == "Delete" else deny("Atelier: only the hooks write in {}.".format(READ_MARKERS))
        name = next((name for name in PROTECTED if self._contains(name, targets)), None)
        return name and ask(
            "Atelier: '{}' decides what the hooks of this folder check. Changing it needs the user's permission. "
            "To change Atelier itself, use its clone in repositories/.".format(name)
        )

    def _contains(self, name, targets):
        # The settings, or their folder, can be a link to another place, such as a dotfiles folder.
        own = os.path.join(self._root, name)
        return any(is_inside(target, place, self._fold) for target in targets for place in (own, os.path.realpath(own)))
