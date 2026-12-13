---
description: Rules for Kotlin and Android code
globs: "**/*.kt,**/*.kts"
alwaysApply: false
paths:
  - "**/*.kt"
  - "**/*.kts"
---

# Kotlin

- Build and test with the commands in the project's `AGENTS.md`.
- Organize code as Atelier's `rules/architecture.md` says. A module is a Gradle module, and `internal` keeps a type inside it.
- For tests, use the `kotlin-testing` role. "Roles" in Atelier's `AGENTS.md` says how to find it.
- Gradle's connected tests can uninstall the app. Before you run them, follow "Ask before a run that removes the app" in the `atelier-test` skill. Pass that section to an agent that you ask to write or run tests.
- Format only the files you changed.
