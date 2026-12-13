---
description: Rules for Swift and iOS code
globs: "**/*.swift"
alwaysApply: false
paths:
  - "**/*.swift"
---

# Swift

- Build and test with the commands in the project's `AGENTS.md`.
- Organize code as Atelier's `rules/architecture.md` says. A module is a Swift package target or a framework target.
- For tests, use the `swift-testing` role. "Roles" in Atelier's `AGENTS.md` says how to find it.
- Format only the files you changed. From the project root, run `../../scripts/swift-format.sh <file.swift>...`: it uses the same settings as the commit. Format before you test, because some rules change code.
- In a project with Atelier's pre-commit hook, each commit formats its `.swift` files. Settings are in Atelier's `config/swift/`; the project's own `.swiftformat` and `.swift-version` win. Never skip the hook.
- The hook does not change a file that is partly staged. Format it first, then stage its parts.
- If a commit changed more than layout, build and run the fast tests again.
- If `scripts/doctor.sh` says that a project lacks the hook, tell the user.
