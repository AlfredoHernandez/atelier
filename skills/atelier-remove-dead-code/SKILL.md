---
name: atelier-remove-dead-code
description: Removes code that nothing uses in a project in the Atelier registry, or in Atelier, in small steps guarded by tests. Use it when the user asks to remove dead or unused code, or when a change in progress leaves code unused.
---

# Remove dead code

Remove code that nothing uses, without changing what the app does. Tests guard each step against regressions.

This is a code change: follow "Changing a project's code" in Atelier's `AGENTS.md`. This skill is its code step. If a step fails or you cannot continue, stop and explain why.

## 1. Prepare

Find the repo: a project in the registry, or Atelier itself. For a project, follow "Working on a project" in Atelier's `AGENTS.md`, with the platform rule. If its folder has no `.git`, stop: git would act on the Atelier repo.

- During a feature, stay on its branch. The scope is the code that the change touched, and the code that it left unused.
- On a request from the user, start a branch with the `atelier-start-task` skill, unless you are already on the branch of this task. The scope is what the user named: a file, a module, a feature or the whole project. If they named none, ask.

Commit or put aside the changes in progress before you start, as the flow says: each removal is its own commit, and a failed step is put back with `git restore`.

## 2. Get a green baseline

Run all the fast tests with the `atelier-test` skill, and build with the `Build` command of the project's `AGENTS.md`. If something fails before you remove anything, stop and say so: a failure later would not show which step broke it.

## 3. Find the candidates

Look for:

- Unused files, types, functions, properties, parameters, imports and resources such as images, strings and colors.
- Commented-out code, unreachable branches, and feature flags that are always on or always off.
- Code and tests that the change made unused, such as an old path that a new one replaced.

If the project already has a tool for this, use it: its command in `AGENTS.md`, Periphery for Swift, or Android Lint's `UnusedResources` and detekt for Kotlin. Do not install one without asking.

Search for every use before you call it unused. A search for the name in code is not enough. Check too:

- Uses by name in strings: storyboards, XIBs, `@objc` selectors, key paths, reflection, Android XML layouts and the manifest, ProGuard or R8 rules.
- Dependency injection, annotations and code generators, such as Hilt, Dagger, Room, `Codable` keys and serialization.
- Entry points: `@main`, app and scene delegates, activities, services, receivers, deep links, widgets, extensions and SwiftUI previews.
- Other targets, modules, flavors and build configurations. A `public` API of a library may have users outside the repo.
- Keys saved on disk, remote config keys and analytics events: removing the code that reads them may lose data or break an older version of the app.

Put each candidate in one group:

- Safe: private or internal, and no use found.
- Unsure: one of the checks above may use it, or it is public. Do not remove it. List it and say why.
- Used only by tests: say so. The test may be its only user, or the code may be waiting for a feature that is not done. Ask.

Ask before you remove code that the change did not touch. Show the list with the file and line of each candidate, its group and how you checked it. During a feature, you may remove without asking what the change itself made unused.

## 4. Cover what stays

Before you remove anything, the behavior that stays must have tests. For each candidate, find the code that used it or sits next to it, and the tests that run that code.

- If a behavior that stays has no test, write one first, with the platform's testing role. It checks what the app does, not the dead code. It passes before the removal: removing dead code changes no behavior, so this is the one case where a new test does not fail first. Say so in the report, as a gap.
- Delete a test only when all it checks is the code you removed. A test that also checks a behavior that stays is changed, not deleted. Do not change a test just to make it pass.

Run the new tests, then all the fast tests, and commit them with `atelier-commit` before the first removal.

## 5. Remove in small steps

Remove one group at a time: one type, one file, one flag, or the imports of one module. After each step:

1. Build with the `Build` command.
2. Run all the fast tests with the `atelier-test` skill.
3. If the build or a test fails, put that step back with `git restore` on the files of that step only. Do not fix the failure by changing a test. The failure shows a use that the search missed: move the candidate to Unsure, and say what used it.
4. If both pass, commit the step with `atelier-commit`. The message says what was removed and why nothing used it.

Remove the code that becomes unused only because of a step in a later step, after the same checks.

## 6. Report

- What you removed, with the commit of each step.
- What you kept as Unsure or Used only by tests, and why.
- The tests you added, changed or deleted, and why. The `check-test-changes.py` step of `atelier-finish-feature` lists files with fewer tests: say there that those tests only checked removed code.
- The gaps in the tests, and what could not be checked, such as uses from outside the repo.

Run the slow tests only before the PR, with `atelier-finish-feature`. During a feature, go back to the feature's flow.
