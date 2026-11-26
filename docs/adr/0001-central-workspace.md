# 0001. Use a central workspace

Date: 2026-11-25. Status: accepted.

## Context

Atelier needs to share skills, rules and hooks across several personal projects.

## Options

- **A. Install at user level.** It is simpler, but the skills show up in every project.
- **B. Central workspace.** The agent is opened at the Atelier root and projects live in `repositories/`.

## Decision

Option B.

## Consequences

- Everything stays isolated, with a single place for rules, memory and configuration.
- It needs a project registry, path rules and a hook that forces reading each project's `AGENTS.md`.
- Projects are cloned into `repositories/`. Existing folders are not moved or deleted.
