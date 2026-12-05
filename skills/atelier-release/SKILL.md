---
name: atelier-release
description: Cuts a store release of a project in the Atelier registry, then tags it once the store publishes it. Use it when the user asks to release, ship or publish a version of an app.
---

# Release

Take the default branch to a store release: a `release/X.Y.Z` branch with all the release changes, a PR, and, once the store publishes the version, a tag and a GitHub release.

This skill never merges the release PR on its own and never force pushes. If a step fails or you cannot continue, stop and explain why.

## 1. Prepare

Follow "Working on a project" in Atelier's `AGENTS.md`. Every git command uses `git -C <path>`. Every `gh` command runs from the repo root, as `(cd <path> && gh ...)`. `<default_branch>` is `default_branch` in the registry.

Find the project's release rules: in its `AGENTS.md`, in the files it tells you to read first, and in its `CHANGELOG.md`. They say where the version lives, what a push publishes, which commit gets the tag, and other steps, such as a "What's New" text. When they disagree with this skill, the project's rules win, as "Working rules" in Atelier's `AGENTS.md` says. If they do not say where the version lives, look for `MARKETING_VERSION` (iOS) or `versionName` (Android), and ask before you change it.

Check that no release is in progress:

```bash
git -C <path> fetch origin
git -C <path> branch -r --list 'origin/release/*'
(cd <path> && gh pr list --state open --search 'head:release/' --json number,headRefName,url)
```

A release branch whose version has no tag yet, or an open release PR, is a release in progress. Show it and ask: it may still wait for the store.

## 2. Pick the version

Read what changed since the last release: the `## [Unreleased]` section of `CHANGELOG.md`, and `git -C <path> log --oneline <last tag>..origin/<default_branch>`. Use the style of the existing tags (`git -C <path> tag --sort=-v:refname`), with or without a `v`.

Propose a version with semantic versioning: a minor version when something was added, a patch when there are only fixes. Say the reason. Use the version the user gives. If the user gave none, ask.

## 3. Make the release branch

The working tree must be clean. If it is not, ask. Then:

```bash
git -C <path> switch <default_branch>
git -C <path> pull --ff-only
git -C <path> switch -c release/<version>
```

Make every release change on this branch, before the first push:

- `CHANGELOG.md`: move `## [Unreleased]` to a section for the version with today's date, in the format the file already uses, and leave an empty `## [Unreleased]`. Update the compare links at the bottom if it has them. Add each user-facing change of the log that the changelog lacks. If there is no changelog, ask before you create one.
- The version, where the project keeps it. If the project takes it from the branch name, change nothing.
- `README.md` and other files that name the current version.
- Every other step in the project's release rules.

Commit each logical change with the `atelier-commit` skill. Run all the tests, fast and slow, with the `atelier-test` skill: this is the code that ships. Do not continue with a failing test.

## 4. Push and open the PR

A push of a release branch may publish the app: a workflow may build it and send it to the store. Read the project's workflows (`.github/workflows/`) and rules, and say what the push will start. If a second push would publish again, push all the commits at once.

You need permission to push and to open the PR. Show the commits (`git -C <path> log --oneline origin/<default_branch>..HEAD`), what the push starts, the PR title and body, and the labels, and ask. A request to release is not that permission.

The PR title is `Release <version>`. The body has the changelog section of the version and a line that says not to merge until the store has approved and published the version. End it with the version line that the `atelier-finish-feature` skill describes in its step 5. Use only labels from `gh label list --limit 500`. Write the title and body to files in the temporary folder, outside Atelier. Then:

```bash
git -C <path> push -u origin release/<version>
(cd <path> && gh pr create --base <default_branch> --head release/<version> --assignee @me --title "$(cat <title-file>)" --body-file <body-file>)
```

## 5. Report and wait for the store

Report the PR URL, the version, the release changes, what ran and its result, and what the push started. Then say:

- The user uploads the build, unless a workflow does it. Upload the build of the release branch head.
- Do not merge the release PR until the store has approved and published the version.
- Do not merge other PRs into the default branch while the release is in progress, until the release PR is merged.

## After the store publishes

Only when the user says the store published the version:

1. Find the commit to tag. Use the one that the project's release rules name. If they name none, use the commit that was built for the store: the head of the release branch, not the default branch, which may have moved on. If you do not know which commit was built, ask.
2. Tagging, pushing the tag and creating the GitHub release need permission. Show the commit, the tag name and the notes, and ask. The notes are the changelog section of the version, in a file in the temporary folder.

   ```bash
   git -C <path> tag -a <tag> <commit> -m "<app name> <version>"
   git -C <path> push origin <tag>
   (cd <path> && gh release create <tag> --verify-tag --title "<version>" --notes-file <notes-file>)
   ```

3. Merging the release PR needs the user's word in the chat. If the project's rules tag the merge commit, merge first and tag after it.
4. After the merge, update the default branch and delete the release branch as "After the merge" in the `atelier-finish-feature` skill says.
