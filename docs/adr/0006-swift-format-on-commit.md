# 0006. Every commit formats its Swift files

Date: 2026-11-26. Status: accepted.

## Context

Swift code should follow one style. An instruction to format can be forgotten, and it does not cover commits made by hand.

## Decision

- The shared settings are in `config/swift/`: `.swiftformat` and `.swift-version`. They come from one of the author's apps, without its file header.
- A user's own options, such as a file header with their name, go in `config/swift.local.swiftformat`, which git ignores.
- A project's own files win. If it has a `.swiftformat`, Atelier's two config files are not used. If it has a `.swift-version`, Atelier's version is not used.
- A git pre-commit hook in each project runs `scripts/swift-format-staged.sh`. It formats the `.swift` files of the commit and adds the result to it.
- A file that is only partly staged is not changed. The commit goes on only if its staged part is already formatted. This way a file with two changes can still make two commits.
- `scripts/swift-format.sh` formats chosen files with the same settings, to run it before the tests.
- `add-project.sh` installs the hook in a project that has Swift files. For other cases: `scripts/swift-hook.sh --install <project>`. `doctor.sh` warns when such a project does not have it.
- The hook is a small script, not a link. If Atelier moves, the commit fails instead of going on without format.
- It never replaces another pre-commit hook, and writes nothing when the repo sets `core.hooksPath`, a folder that other repos can share.
- It stops the commit when SwiftFormat is missing or fails.

## Discarded

- Only an instruction for the agent: it can be forgotten.
- An agent hook before `git commit`: it does not see commits made by hand.
- Formatting a partly staged file and adding it whole: it would add changes left out of the commit.
- Sharing the author's file header: other users would get that name in their code.

## Limits

- Some rules change code, not only layout. For example, `isEmpty` rewrites `count == 0`. The hook does not build or test, so format before testing.
- A merge commit is not formatted, so that other people's changes stay as they are. `git merge` without conflicts and a rebase do not run this hook either.
- `git commit <paths>` with Swift files is stopped. Stage the files first.
- `git commit --no-verify` skips the hook.
- Symbolic links are not formatted.
- A `.swiftformat` or `.swift-version` that git does not track counts only at the project root.
- If SwiftFormat fails, some files may already be changed.
- A project's `Format` command can use other settings. The commit then applies the hook's ones.
- The hook has the path of the Atelier folder. If you move it, delete each project's `.git/hooks/pre-commit` and install again.
- The tests use a fake SwiftFormat. A trial on 2026-11-26 with SwiftFormat 0.63.1, in a temporary copy of Atelier, covered formatting on commit, a partly staged file, and a project's own files.
