---
name: atelier-compare-platforms
description: Compares one feature in the iOS and Android apps of one product and lists where they differ. Use it when the user asks if both apps match, or what one app lacks.
---

# Compare platforms

Find where the iOS and the Android app of one product do not behave the same for one feature. Write a report with each difference and where it is in the code of each app.

This skill changes no code and makes no commits. If you find a bug, report it. To fix it, the user asks for the change, and "Changing a project's code" in Atelier's `AGENTS.md` runs for each app.

## 1. Pick the two projects

Read `config/repositories.local.json` at the Atelier root. Use the two projects that the user named. If they named one product, look for an iOS and an Android project with the same name before the platform, such as `shop-ios` and `shop-android`, and say which ones you picked. If you do not find exactly one iOS and one Android project, ask.

For each one, follow "Working on a project" in Atelier's `AGENTS.md`: read its `AGENTS.md` and check that its `Platform` is `ios` or `android`. If it is not, say so and ask. If it has `.codegraph/`, use it to find code.

Every git command uses `git -C <path>`. Do not switch a project's branch: read the code of another commit with `git -C <path> show <ref>:<file>` and `git -C <path> grep -n <pattern> <ref>`. Only the device check in step 4 switches it, with the rules of `atelier-verify-feature`, and switches it back. CodeGraph and the files on disk show the branch that is checked out: use them to find code, but take each file and line from `git show` or `git grep -n` at the commit you compare. When the ref is in a variable, write `${R}:<file>` with braces: in zsh, `$R:` followed by a letter is a modifier, even inside double quotes, so `$R:app/...` turns into another path.

## 2. Know what to compare

The scope is what the user named:

- A feature: compare it on each default branch, after `git -C <path> fetch origin`. Read `origin/<default_branch>`.
- A PR on each app: read each PR's text and diff with `(cd <path> && gh pr view <number> --json title,body,headRefOid)` and `(cd <path> && gh pr diff <number>)`. Get its code with `git -C <path> fetch origin pull/<number>/head`, and compare the code at each `headRefOid`.
- One PR on one app: get it as above, and compare its change with the code of the other app that does the same job, on `origin/<default_branch>` after `git -C <path> fetch origin`, to find what the other app is missing.

If the scope is unclear, ask.

If part of the feature is in a package that the app depends on, read the version that the app pins at the commit you compare, such as with `git -C <path> show <ref>:<path-to>/Package.resolved` or the Gradle version catalog. Read the package's source at that version from the build tool's checkout or cache, with `git show <revision>:<file>` in a checkout. Do not check out, fetch, resolve or download anything there. In the report, name the package and its version next to each of its files. If that version or its source is not there, mark its rows **Unsure**.

## 3. List the behaviors

Find the code of the feature in each app. Then list what a user could notice, each as one row:

- Screens and the order to reach them.
- Texts, in every language that each app ships: on iOS, string catalogs or `Localizable.strings`; and `.stringsdict` for plurals; on Android, `strings.xml` in `values/` and in each `values-<language>` folder. A text that one app translates and the other does not is a difference.
- States: loading, empty, error, offline, and what retries.
- Rules: validation, rounding, limits, dates and time zones, sorting.
- Data: which endpoints, fields and keys each app reads or saves, and the defaults when a value is missing.
- Feature flags and remote config keys, with their default values.
- Analytics events and their parameters.
- Accessibility: labels, and what a screen reader says.

Skip a group only when neither app has anything in it for this feature. For each row, note the file and line in each app.

## 4. Compare

Give each row one result:

- **Same**: both apps do the same thing.
- **Differs**: both apps have it, but it is not the same.
- **Missing on iOS** or **Missing on Android**.
- **Platform convention**: it differs on purpose, because each platform does it its own way, such as the back button or the share sheet. Say why you think so. A different text for the same thing, such as "Continue" and "Got it!" on the same button, is **Differs**.
- **Unsure**: the code does not settle it, for example because the value comes from the server.

For a row that shows on screen and is still unsure, check it on a device with the `atelier-verify-feature` skill, without its step 6, on each app, if the user agrees. In an automatic session, do it without asking, but skip each part where that skill would ask, such as a working tree that is not clean, a branch that is not the default one, a newer app on the device or a real account: keep those rows **Unsure** and say why. In unattended mode, do not: mark it **Unsure**.

## 5. Report

Save the report as `memories/knowledge/<ios-project>/parity-<name>.md`, where `<name>` is short, such as `checkout`. Git ignores that folder. Keep real user data out of it. Put in it what the list below asks for, and after the table, the **Same** rows in one short list. Start it with what you read, one line for each file or folder: the project, the full commit and the path from the project's root. Name only the files that the report depends on. `./scripts/doctor.sh` warns when one of them differs on the default branch. For a report about an open PR, leave this list out, because it would warn until the merge:

```markdown
---
sources:
  - shop-ios <commit> Shop/Features/Checkout
  - shop-android <commit> app/src/main/java/com/example/checkout
---
```

In the chat, say:

- The two projects, and the commit of each that you read.
- A table with the rows that are not **Same**: behavior, iOS, Android, result, and the file and line in each app.
- How many rows were **Same**.
- What you could not compare, and why.
- Which differences look like bugs, and in which app.

End by naming the differences that the user may want to fix. In an automatic session, do not ask: list them, since fixing one is a new request.
