---
name: atelier-remove-dead-code
description: Removes code that nothing uses in a project in the Atelier registry, in small steps guarded by tests. Use it when the user asks to remove dead or unused code, or when a change in progress leaves code unused.
---

# Remove dead code

Remove code that nothing uses, without changing what the app does. Tests guard each step against regressions.

This is a code change: follow "Changing a project's code" in Atelier's `AGENTS.md`. This skill is its code step. If a step fails or you cannot continue, stop and explain why.

## 1. Prepare

Follow "Working on a project" in Atelier's `AGENTS.md`, with the platform rule. If the project's folder has no `.git`, stop: git would act on the Atelier repo. Every git command uses `git -C <path>`.

- During a feature, stay on its branch. The scope is the code that the change touched, and the code that it left unused.
- On a request from the user, start a branch with the `atelier-start-task` skill, unless you are already on the branch of this task. The scope is what the user named: a file, a module, a feature or the whole project. If they named none, ask.

Start from a clean tree: each removal is its own commit, and a failed step is put back from the last commit. Commit the work of this task with `atelier-commit`. If other changes remain, show them and ask. Do not stash or discard them without permission.

## 2. Get a green baseline

Build with the `Build` command of the project's `AGENTS.md`, as step 2 of the `atelier-build` skill runs it, without its fix step. If `Build` is `none`, skip the build here and in step 5. If it is missing, ask. Then run all the fast tests with the `atelier-test` skill.

If something fails before you remove anything, stop and say so: a failure later would not show which step broke it.

## 3. Find the candidates

Look for:

- Unused files, types, functions, properties, parameters, imports and resources such as images, strings and colors.
- Commented-out code, unreachable branches, and feature flags that are always on or always off.
- Code and tests that the change made unused, such as an old path that a new one replaced.
- Settings that repeat an inherited value, such as an activity's `android:theme` equal to the application's, or that have no effect, such as an XML namespace with no use. A repeated value is Safe only if it is equal in every flavor and build configuration. The system, a library or a build tool may read a setting that no code names, such as an `Info.plist` key or a manifest `<meta-data>`: keep it as Unsure, unless its documentation shows that it has no effect.
- Declared dependencies that no code uses. They are always Unsure, also when the change made them unused: another library may need one when the app runs, and removing it may change the versions that the build picks.

If the project already has a tool for this, use it: its command in `AGENTS.md`, Periphery for Swift, or Android Lint's `UnusedResources` and detekt for Kotlin. Do not install one without asking. Read its report, not only its exit code: Lint also fails on errors that are not dead code. Tell the user about those, do not fix them here, and go on with the search. If Lint is part of `Build`, step 2 applies: stop.

A clean report does not mean that nothing is left. The Kotlin and Swift compilers and Android Lint do not report an unused import. Check the imports of every file in the scope yourself:

- Kotlin: look for each imported name, or its `as` name, in the rest of its file. Some are used without their name: `getValue` and `setValue` by `by`, operators such as `plus`, and `component1` by destructuring.
- Swift: an import names a module. Look in the file for a type, function or member of that module. A build that passes without the import is not proof: another file of the target may import it. If you are not sure, keep it as Unsure.

Search for every use before you call it unused. Before you trust a search, such as a script that counts names, check it on a name that you know is used: it must find that use. If the project has a `.codegraph/` folder, list the callers of each type and function with `codegraph callers <name> -p <path>`. It does not index every language, such as shell scripts, so check it like any other search. No callers in the graph is not proof either: the graph misses the uses below. A search for the name in code is not enough. Check too:

- iOS uses by name: storyboards and XIBs, `Info.plist` and extension class names such as `UISceneDelegateClassName` and `NSExtensionPrincipalClass`, entitlements, `@objc` selectors, `NSClassFromString`, key paths and KVO, Objective-C files and the bridging header, App Intents and App Shortcuts.
- Android uses by name: XML layouts, the manifest, navigation graphs, data binding expressions, WorkManager workers, JNI `external` functions and the methods and fields that native code finds by name, `@Keep`, `tools:keep`, and ProGuard or R8 rules.
- Names built at runtime: `UIImage(named:)` or `getIdentifier` with a name made from parts, reflection, and keys that come from a server.
- Dependency injection, annotations and code generators, such as Hilt, Dagger, Room, `Codable` keys and serialization.
- Entry points: `@main`, app and scene delegates, activities, services, receivers, deep links, widgets, extensions and SwiftUI previews.
- Tests that the test runner finds by name, such as test classes, and imports that run code when they load, such as one that changes the import path.
- Build files: Xcode build phases, Gradle scripts, CI config and Fastlane.
- Scripts, hooks, skills and docs that name a file or a function by its path.
- Other targets, modules, flavors and build configurations. A `public` API of a library may have users outside the repo.
- Keys saved on disk, remote config keys and analytics events: removing the code that reads them may lose data or break an older version of the app.

The build and the fast tests do not catch most of these uses: they fail only when the app runs. Keep such a candidate as Unsure.

Put each candidate in one group:

- Safe: private or internal, and no use found.
- Unsure: one of the checks above may use it, or it is public. List it and say why. Do not remove it, unless the user asks for it after they see the list.
- Used only by tests: say so. The test may be its only user, or the code may be waiting for a feature that is not done. Ask.

Before you put a candidate in Unsure, do the check that would settle it, if you can. For example, read the build setting that could name an asset. Say what you checked and what you found. If you cannot settle it, keep it as Unsure and say what you could not check, such as users outside the repo.

Show the list with the file and line of each candidate, its group and how you checked it. On a request from the user, ask before you remove anything. During a feature, you may remove without asking what the change itself made unused. Ask before you remove code that the change did not touch.

## 4. Cover what stays

Before you remove anything, the behavior that stays must have tests. For each candidate, find the code that used it or sits next to it, and the tests that run that code.

- If a behavior that stays has no test, write one first, with the `swift-testing` or `kotlin-testing` role, as the platform rule says. With `Platform: none`, write it yourself, in the style of the project's tests. It checks what the app does, not the dead code. It passes before the removal: removing dead code changes no behavior, so this is the one case where a new test does not fail first. To be sure it can fail, break the behavior it checks for a moment, see the test fail on what it checks, not on a compile error, then put the code back. Say in the report that it never failed on its own: it is a gap.
- Plan the test changes of each candidate. Delete a test only when all it checks is the code you removed. A test that also checks a behavior that stays is changed, not deleted. These changes go in the removal step of that candidate, in step 5.

Run the new tests, then all the fast tests, and commit the new tests with `atelier-commit` before the first removal.

## 5. Remove in small steps

Remove one piece at a time: one type, one file, one flag, one setting, one dependency, or the imports of one module. The step also makes the test changes that step 4 planned for it. When you delete a file, change the project file too if it lists the file, such as `project.pbxproj`. When you remove a string, remove its translations too, such as in `values-<lang>/strings.xml`: the release build fails on a translation with no string. After each step:

1. Build with the `Build` command, as in step 2.
2. Run all the fast tests with the `atelier-test` skill.
3. If the build or a test fails, put that step back from the last commit, on the files of that step only, with the project file:

   ```bash
   git -C <path> restore --source=HEAD --staged --worktree -- <file> <file>
   ```

   Delete a file that the step created and did not stage: do not pass it to `git restore`, or the whole command fails. Do not fix the failure by changing a test that step 4 did not plan. The failure shows a use that the search missed: move the candidate to Unsure, and say what used it.
4. If both pass, commit the step with `atelier-commit`. The message says what was removed and why nothing used it.

If a step leaves more code unused, remove it in a new step, with the same checks.

## 6. Report

- What you removed, with the commit of each step.
- What you kept as Unsure or Used only by tests, and why.
- The tests you added, changed or deleted, and why. The `check-test-changes.py` step of `atelier-finish-feature` lists files with fewer tests: say in the PR that those tests only checked removed code.
- The gaps in the tests, and what could not be checked, such as uses from outside the repo or uses that only show when the app runs.

If the review in `atelier-finish-feature` finds more dead code, treat it as new candidates: check them as in step 3, with its rules on when to ask. Put what you must ask in one question. Remove them with steps 4 and 5.

Run the slow tests only before the PR, with `atelier-finish-feature`. During a feature, go back to the feature's flow.
