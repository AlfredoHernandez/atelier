import functools
import os
import subprocess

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


def _none_when_unknown(question):
    """Answers None when the folder does not exist or git does not finish, and False when it has no repository."""

    @functools.wraps(question)
    def answer(repository, *arguments):
        if not os.path.isdir(repository.directory):
            return None
        try:
            has_repository = repository._output("rev-parse", "--git-dir") is not None
            return has_repository and question(repository, *arguments)
        except GitDidNotFinish:
            return None

    return answer


class GitRepository:
    def __init__(self, directory):
        self.directory = directory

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
        # On a disk that ignores the letter case, git finds a branch by a name that is not exactly its own.
        names = {branch.lower() for branch in branches}
        local = (self._output("for-each-ref", "--format=%(refname:lstrip=2)", "refs/heads") or "").splitlines()
        deleted = [branch for branch in local if branch.lower() in names]
        return any(self._loses_commits_of(branch, deleted) for branch in deleted)

    def _loses_commits_of(self, branch, deleted):
        excluded = ["--exclude=" + name for name in deleted]
        kept = ["--not", *excluded, "--branches", "--remotes", "--tags"]
        own_commit = self._output("rev-list", "--max-count=1", "refs/heads/" + branch, *kept)
        return own_commit != "" and not self._was_squash_merged("refs/heads/" + branch)

    def _was_squash_merged(self, branch):
        """Whether a recent commit of the remote is what merging the whole branch into its parent gives."""
        options = ["--first-parent", "--max-count={}".format(RECENT_COMMITS), "--no-commit-header", "--format=%T %P"]
        commits = self._output("rev-list", *options, REMOTE_DEFAULT_BRANCH, "--not", branch) or ""
        with_parent = [line.split()[:2] for line in commits.splitlines() if " " in line.strip()]
        return any(self._output("merge-tree", "--write-tree", parent, branch) == tree + "\n" for tree, parent in with_parent)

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


def git_repository_in(cwd):
    return lambda directories: GitRepository(os.path.join(cwd or ".", *map(os.path.expanduser, directories)))
