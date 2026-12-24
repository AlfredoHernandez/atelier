from .decision import deny
from .repository import UnknownRepository

OTHER_FOLDER_OPTIONS = ("--git-dir", "--work-tree", "--namespace", "core.worktree")

# Programs that change nothing that another git command could lose. `git fetch` is not one: it moves the target of a reset.
HARMLESS_BEFORE = frozenset(
    "cd echo printf true : pwd ls cat head tail grep rg wc sort sleep test [ date mkdir mktemp export set for done fi".split()
    + ["git " + name for name in "status log diff show rev-parse rev-list ls-files ls-remote merge-base".split()]
)

IF_FULL = "If it is already like that, git does not know that name or did not answer in time: ask the user."
NAME_THE_FOLDER = deny(
    "Atelier: nothing ran. The hook cannot see in which folder this runs or what it names, so it cannot check what it "
    "would lose. Write it in full, with no variable, `~` or shortened option, in a command of its own: "
    "`git -C <absolute-path> ...`. " + IF_FULL
)
RUN_IT_ALONE = deny(
    "Atelier: nothing ran. The hook cannot read this command, and it has a git command that can lose work. "
    "Run that one in a command of its own, with no braces: `git -C <absolute-path> ...`."
)


class Folders:
    """The folder where a call runs, and the start folder when a `cd` before the call may not have run."""

    def __init__(self, call, repository_in):
        is_elsewhere = any(option.split("=", 1)[0].lower() in OTHER_FOLDER_OPTIONS for option in call.options)
        is_unknown = is_elsewhere or call.is_folder_hidden
        self.target = UnknownRepository() if is_unknown else repository_in(list(call.directories))
        has_cd = list(call.own_directories) != list(call.directories)
        self.start = repository_in(list(call.own_directories)) if has_cd else None

    def answer(self, question):
        """True and False are about the folder of the call. None: the hook cannot tell."""
        answer = question(self.target)
        if answer is False and self.start and question(self.start) is not False:
            return None
        return answer

    def are_disposable(self):
        return all(folder.is_disposable() for folder in (self.target, self.start) if folder)

    def is_file(self, path):
        return self.target.is_file(path)

    def is_folder(self, path):
        return any(folder.is_folder(path) for folder in (self.target, self.start) if folder)
