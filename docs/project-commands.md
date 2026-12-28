# Project commands

Each project says how to build and test it in its own `AGENTS.md`, in a section named `## Project commands`. This keeps the skills generic: they read the commands there. A project has no template file. The format is below.

## The format

```markdown
## Project commands
- Platform: ios | android | none
- Build: <command>
- Fast tests: <command>
- Slow tests: <command>
- Skip tests for: <git glob pathspecs> | none (optional: files that no test or build reads, such as docs; a change only to them runs no tests)
- Module tests: <command with `<module>`> | none (optional: the fast tests of one module; while working, they run for the changed modules and every module that uses them)
- Format: <command, changed files only>
- Tickets: <tracker, such as linear, plane or jira>, <place> | none (with a tracker, the agent changes the status of the ticket of its task: in progress when it starts, done when its PR merges; the place says where it creates the ticket of a task that has none, in the tracker's own word, such as `plane, project ABC` or `linear, team Mobile`, and without it a supervised session asks and the others create none)
- Ticket review: yes | no (optional: with `no`, a supervised session asks nothing before it creates a ticket, and writes its own choices in it; without the line it is `yes`)
- CI: github-actions | xcode-cloud | none
- Checks: <command> | none (optional: the project's own rules that a script can check; a failure blocks the PR)
- Review: light | balanced | strict (optional: how strict the code review of this project is; without the line it is `balanced`; a file in no list that matches `Skip tests for` gets `light`)
- Light review for: <git glob pathspecs> | none (optional: files whose changes get a `light` review, such as docs)
- Balanced review for: <git glob pathspecs> | none (optional)
- Strict review for: <git glob pathspecs> | none (optional: files whose changes always get a `strict` review, such as hooks, payments or saved data; when the files of a branch ask for different levels, the highest wins)
- PR artifacts: yes | no (optional: with `no`, the agent does not publish the recorded screens or the report of a check on a device in the PR; without the line it is `yes`, and any other value counts as `no`)
```

- Each field is one line that starts with `- `, the name as written above, a colon and a space.
- Write a command in backticks, such as ``- Build: `swift build` ``. Write `none` when the project has no such command.
- The lines without "optional" are required: `Platform`, `Build`, `Fast tests`, `Slow tests`, `Format`, `Tickets` and `CI`.
- A note for the agent can follow a value on the same line, or go in a list under the fields.

## The draft for a new project

`atelier add-project` writes a draft `AGENTS.md` when the project has none. It never changes one that exists. The draft has the required fields, with guesses from the files in the repo:

| The repo has | The draft says |
|---|---|
| `Package.swift` in its folder | `Platform: ios`, `Build: swift build`, `Fast tests: swift test` |
| An `.xcworkspace` or `.xcodeproj` in its folder | `Platform: ios` and an `xcodebuild build` line with the scheme named like the file. No tests: they need a simulator that the repo does not name |
| `gradlew` or a Gradle file in its folder, and a Gradle file or `libs.versions.toml` that names `com.android` | `Platform: android`, `Build: ./gradlew assembleDebug`, `Fast tests: ./gradlew testDebugUnitTest`, with `gradle` when there is no `gradlew` |
| `gradlew` or a Gradle file in its folder, and no file that names `com.android` | `Build: ./gradlew assemble`, `Fast tests: ./gradlew test`, and no platform |
| An Xcode project, a Swift package or an Android build one folder down, and nothing in its folder | Only the `Platform` |
| A `.yml` or `.yaml` file in `.github/workflows/` | `CI: github-actions` |
| No workflow, and a `ci_scripts` folder in its folder or one folder down | `CI: xcode-cloud` |

Swift wins when the project's folder shows both. What the project's folder shows wins over a folder below, so a shared Gradle build with an Xcode project in a folder is drafted as Gradle.

The draft writes `none` in each field that it could not guess. There, `none` means "not known", not "the project has none". Xcode Cloud needs no file in the repo, so a `CI: none` in a draft can be wrong.

The draft ends with a note that starts with `Draft by Atelier:`. It names the guessed fields and the ones that it does not know. Nobody ran those commands. The draft is a new file that git does not track, and Atelier does not commit it: check each line, fix it, delete the note, and commit the file in the project. Until then, `atelier-start-task` stops on the new file, and the agent shows you the lines and asks you to confirm before it uses any of them. In unattended mode, the note blocks the feature.

## Checking a project

```bash
atelier check-project <name>
```

Without the `atelier` command, run `./scripts/check-project-commands.py <name or path>`. A name is a folder in `repositories/`; write a path with a `/`, such as `./demo`, to check another folder. It reads the section and runs none of the commands. It lists:

- A required field that is missing, and a field that is there twice.
- A field with a name close to one that a tool reads, such as `Fast test` or `Light Review For`. Any other line with a colon, such as `- Simulator: iPhone 18 Pro`, counts as a note.
- A command that is not in backticks, and a value that is not one of the choices of `Platform`, `CI`, `Ticket review`, `Review` and `PR artifacts`. For `Platform` it also accepts `macos`. A choice can be in backticks.
- A command whose program is not on your `PATH`, or whose script is not in the project. It looks only at the first word of the command. It skips a command that starts with shell syntax, such as `cd app && ...`, `. ./env.sh && ...`, `(...)` or `NAME=value ...`.
- A `Platform` that the files of the repo do not show, such as `ios` with no Xcode project and no Swift package, or `android` with no Gradle file that names `com.android`. It never reports `none`.
- The note of a draft that nobody reviewed.

It exits with 0 when it finds nothing, 1 when it lists something and 2 when it cannot run, such as for a project with no `AGENTS.md`. It does not read the patterns of the review lines: `scripts/review-level.py` does. `atelier doctor` does not run this check.
