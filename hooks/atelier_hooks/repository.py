import functools
import os
import re
import subprocess

ONLY_THE_SHELL_KNOWS = re.compile(r"[$`]")
GIT_TIMEOUT_SECONDS = 5
REMOTE_DEFAULT_BRANCH = "refs/remotes/origin/HEAD"
RECENT_COMMITS = 50


class GitDidNotFinish(Exception):
    pass


def _folders_of(name):
    parts = name.split("/")
    return {"/".join(parts[:end]) for end in range(1, len(parts))}


def _files_replaced_at(path, by_a_file):
    if os.path.islink(path) or not os.path.isdir(path):
        return [path]
    if not by_a_file:
        return []
    return (os.path.join(folder, name) for folder, _, names in os.walk(path) for name in names)


class UnknownRepository:
    def is_branch(self, name):
        return False

    def is_folder(self, path):
        return False

    def is_file(self, path):
        return False

    def loses_changes(self, source, paths):
        return None

    def loses_commits_without(self, branches):
        return None

    def has_stash(self):
        return None

    def loses_work_in_reset(self, target):
        return None

    def loses_files_in_clean(self, arguments):
        return None

    def sends_elsewhere(self, destination):
        return None


def _none_when_unknown(question):
    """Answers None when the folder does not exist or git does not finish, and False when nothing there can be lost."""

    @functools.wraps(question)
    def answer(repository, *arguments):
        if not os.path.isdir(repository.directory):
            return None
        try:
            has_work = not repository.is_disposable() and repository._git_folder() is not None
            return has_work and question(repository, *arguments)
        except GitDidNotFinish:
            return None

    return answer


def _is_on_this_computer(address):
    """As git reads it: a colon before the first slash is a protocol, a helper or another computer."""
    return address.lower().startswith("file://") or ":" not in address.split("/", 1)[0]


class GitRepository:
    def __init__(self, directory, is_temporary=lambda path: False):
        self.directory = directory
        self._is_temporary = is_temporary

    def is_disposable(self):
        # A worktree there can belong to a repository somewhere else.
        places = [self.directory, os.path.join(self.directory, (self._git_folder() or "").rstrip("\n"))]
        return all(self._is_temporary(os.path.realpath(place)) for place in places)

    def _git_folder(self):
        return self._output("rev-parse", "--git-common-dir")

    def is_branch(self, name):
        return self._run("show-ref", "--verify", "--quiet", "refs/heads/" + name) is not None

    def is_folder(self, path):
        return os.path.isdir(os.path.join(self.directory, path))

    def is_file(self, path):
        """Also a file that was deleted and that git still has."""
        if os.path.exists(os.path.join(self.directory, path)):
            return not self.is_folder(path)
        return self._run("--literal-pathspecs", "ls-files", "-z", "--", path) == path + "\0"

    @_none_when_unknown
    def loses_changes(self, source, paths):
        """Whether taking these paths from `source` discards uncommitted work. No source: the index. No paths: all."""
        pathspec = ["--", *(paths or [":/"])]
        tracked = ["--untracked-files=no", "--ignore-submodules=all"]
        if self._output("--no-optional-locks", "status", "--porcelain", *tracked, *pathspec):
            return True
        if not source:
            return False
        tree = self._tree_of(source)
        if tree is None:
            return False if paths or self.is_file(source) else None
        return self._overwrites_new_files(tree, pathspec)

    def _tree_of(self, source):
        # git switches to a branch that is only on the remote by its short name.
        for name in ("@{-1}" if source == "-" else source, "refs/remotes/origin/" + source):
            tree = self._output("rev-parse", "--verify", "--quiet", name + "^{tree}")
            if tree:
                return tree.strip()
        return None

    def _overwrites_new_files(self, tree, pathspec):
        # Starts from what git writes: a list of the new and ignored files takes seconds with a big build folder.
        options = ["--cached", "--no-renames", "--diff-filter=D", "--ignore-submodules=all", "--name-only", "-z"]
        written = set((self._output("diff-index", *options, tree, *pathspec) or "").split("\0")) - {""}
        top_level = (self._output("rev-parse", "--show-toplevel") or "").rstrip("\n")
        places = written.union(*map(_folders_of, written))
        in_the_way = [place for place in places if os.path.lexists(os.path.join(top_level, place))]
        if not in_the_way:
            return False
        # On a disk that ignores the letter case, a tracked file can be there under another name.
        tracked = set((self._output("ls-files", "-z", "--full-name", "--", ":/") or "").lower().split("\0"))
        return any(
            os.path.relpath(file, top_level).lower() not in tracked
            for place in in_the_way
            for file in _files_replaced_at(os.path.join(top_level, place), place in written)
        )

    @_none_when_unknown
    def has_stash(self):
        return self._output("rev-parse", "--verify", "--quiet", "refs/stash") is not None

    @_none_when_unknown
    def loses_commits_without(self, branches):
        deleted = self._local_branches(branches)
        return any(self._loses_commits_of("refs/heads/" + branch, deleted) for branch in deleted)

    def _local_branches(self, names):
        # On a disk that ignores the letter case, git finds a branch by a name that is not exactly its own.
        names = {name.lower() for name in names}
        local = (self._output("for-each-ref", "--format=%(refname:lstrip=2)", "refs/heads") or "").splitlines()
        return [branch for branch in local if branch.lower() in names]

    def _loses_commits_of(self, tip, moved_branches, *kept_commits):
        excluded = ["--exclude=" + name for name in moved_branches]
        kept = ["--not", *kept_commits, *excluded, "--branches", "--remotes", "--tags"]
        own_commit = self._output("rev-list", "--max-count=1", tip, *kept)
        return own_commit != "" and not self._was_squash_merged(tip)

    def _was_squash_merged(self, branch):
        """Whether a recent commit of the remote is what merging the whole branch into its parent gives."""
        options = ["--first-parent", "--max-count={}".format(RECENT_COMMITS), "--no-commit-header", "--format=%T %P"]
        commits = self._output("rev-list", *options, REMOTE_DEFAULT_BRANCH, "--not", branch) or ""
        with_parent = [line.split()[:2] for line in commits.splitlines() if " " in line.strip()]
        return any(self._output("merge-tree", "--write-tree", parent, branch) == tree + "\n" for tree, parent in with_parent)

    @_none_when_unknown
    def loses_work_in_reset(self, target):
        commit = self._output("rev-parse", "--verify", "--quiet", target + "^{commit}")
        has_commits = self._output("rev-parse", "--verify", "--quiet", "HEAD") is not None
        if not has_commits:
            return self.loses_changes(target if commit else "", [])
        if commit is None:
            return None
        loses_changes = self.loses_changes(target, [])
        if loses_changes is not False:
            return loses_changes
        current = (self._output("symbolic-ref", "--quiet", "HEAD") or "").strip()
        moved = self._local_branches([current[len("refs/heads/") :]])
        return self._loses_commits_of("HEAD", moved, commit.strip())

    @_none_when_unknown
    def loses_files_in_clean(self, arguments):
        deleted = self._output("clean", "--dry-run", *arguments)
        return None if deleted is None else deleted != ""

    def sends_elsewhere(self, destination):
        """Whether a push leaves this computer. An empty destination: the one that git picks. None: it cannot tell."""
        try:
            if self._output("rev-parse", "--git-dir") is None:
                return None
            remotes = (self._output("remote") or "").splitlines()
            configured = r"^(branch\..*\.(push)?remote|remote\.pushdefault)$"
            destinations = [destination] if destination else remotes + self._configured(configured)
            if any(self._is_elsewhere(name, remotes) for name in destinations):
                return True
            # Another name with no slash can be a group of remotes.
            are_known = destinations and all(name in remotes or name in (".", "..") or "/" in name for name in destinations)
            return False if are_known else None
        except GitDidNotFinish:
            return None

    def _configured(self, names):
        settings = (self._output("config", "-z", "--get-regexp", names) or "").split("\0")
        return [setting.split("\n", 1)[1] for setting in settings if "\n" in setting]

    def _is_elsewhere(self, destination, remotes):
        if destination in remotes:
            addresses = self._output("remote", "get-url", "--push", "--all", destination)
            return addresses is None or not all(map(_is_on_this_computer, addresses.splitlines()))
        rewritten = self._configured(r"^url\..*insteadof$")
        return any(map(destination.startswith, rewritten)) or not _is_on_this_computer(destination)

    def tags(self):
        return (self._run("tag", "--list", "--no-column") or "").splitlines()

    def is_top_level(self):
        top_level = self._run("rev-parse", "--show-toplevel")
        return bool(top_level) and os.path.samefile(top_level.rstrip("\n"), self.directory)

    def _run(self, *arguments):
        try:
            return self._output(*arguments)
        except GitDidNotFinish:
            return None

    def _output(self, *arguments):
        command = ["git", "-C", self.directory, *arguments]
        try:
            result = subprocess.run(command, capture_output=True, timeout=GIT_TIMEOUT_SECONDS)
        except (OSError, subprocess.SubprocessError, ValueError) as problem:
            raise GitDidNotFinish from problem
        return result.stdout.decode("utf-8", "replace") if result.returncode == 0 else None


def git_repository_in(cwd, is_temporary=lambda path: False):
    def repository_in(directories):
        if any(directory == "-" or ONLY_THE_SHELL_KNOWS.search(directory) for directory in directories):
            return UnknownRepository()
        return GitRepository(os.path.join(cwd or ".", *map(os.path.expanduser, directories)), is_temporary)

    return repository_in
