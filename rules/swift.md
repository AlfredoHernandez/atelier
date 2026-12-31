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

## Concurrency

A project's `AGENTS.md` wins. If the project already uses another model, such as Combine or completion handlers, follow it in the code it owns, and ask before you migrate it.

- Use Swift Concurrency for new asynchronous code: `async`/`await`, actors, `AsyncSequence` and tasks. Do not add new completion handlers, `DispatchQueue` or semaphores for it. Wrap a single callback with `withCheckedContinuation` or `withCheckedThrowingContinuation`, and resume it exactly once. For repeated callbacks, use `AsyncStream`, and remove the listener in `onTermination`.
- Turn on complete concurrency checking, or the Swift 6 language mode, in new targets. Do not silence a data race error: in production code, never use `@unchecked Sendable` or `nonisolated(unsafe)`. Test doubles follow the `swift-test-doubles-architect` role. Use `@preconcurrency import` only for a module that has no `Sendable` annotations yet, with a short comment at each use.
- Follow the target's default isolation. `async` does not move work off the main actor. In Swift 6.2 and later, mark a slow CPU `async` function `@concurrent`. Before Swift 6.2, a `nonisolated async` function runs off the actor.
- Put UI state and view models on `@MainActor`, unless the target already isolates to it by default. Keep other shared mutable state in an actor, in a `Mutex` (iOS 18 and later) or `OSAllocatedUnfairLock` when callers must not wait, or make the type `Sendable` and immutable. In an actor, state can change at each `await`: check it again after one.
- Prefer structured concurrency: `async let`, task groups and SwiftUI's `.task`, which cancel with their owner. Make view model actions `async`, so the view starts the task and tests await the action. Use `Task { }` only where no owner can await it, keep its handle if it must be cancelled or awaited in a test, and avoid `Task.detached`.
- Support cancellation in long work: call `try Task.checkCancellation()` or check `Task.isCancelled`.
- Cancellation is not a failure. In a `catch` around async work, call `try Task.checkCancellation()`, or return if `Task.isCancelled`, before a fallback, a retry or an error message. Do not look only for `CancellationError`: a cancelled `URLSession` request throws a `URLError` with the code `.cancelled`. `try?` hides a cancellation too: check after it.
- A cancelled or replaced task must not change the state of the one that replaced it. After each `await`, and in a `defer`, a task that is no longer the current one leaves alone the result, the error and flags such as `isLoading`. SwiftUI's `.task(id:)` cancels the old task but does not wait for it. If you keep the handle, give each load a number and compare it before you write. Test it: start a load, cancel it, start another, and then let the first one end.
- Never block a thread waiting for async work: no semaphores, `DispatchQueue.main.sync` or `Thread.sleep`.
- In tests, use `async` test functions. Inject a clock, such as `any Clock<Duration>`, instead of waiting real time, and await the work instead of sleeping. If the project has no test clock, write a small one, or ask before you add a library for it.

## Leave Combine

Only when the user agrees to migrate. New code next to Combine code does not need it: read a publisher with `for await value in publisher.values`, or `for try await` if it can fail.

1. Write tests for what the code does today, if it has none, as "Existing code" in Atelier's `rules/architecture.md` says. Check results and states, not publishers, so that the same tests pass after the change.
2. Move one type at a time, first the ones that call no other Combine code, such as the network client. Add the `async` function next to the publisher, move its callers, and then delete the publisher. The app builds and the tests pass after each step, and each step is a commit.
3. Replace each piece with its match: a publisher that gives one value with an `async throws` function, one that gives many with an `AsyncSequence`, `@Published` with `@Observable` if the minimum system version allows it (iOS 17, macOS 14), `receive(on:)` the main queue with `@MainActor`, and `switchToLatest` with a task that cancels the one before.
4. Remove `import Combine`, the stored cancellables and the test schedulers when nothing uses them.

This changes with no compile error, so test it:

- Releasing an `AnyCancellable` cancels its work. Releasing the handle of a `Task` does not: cancel it, or let `.task` own it.
- A stored `Task` that loops over `values` and uses `self` keeps the object alive, so a cancel in `deinit` does not run while the publisher lives. Capture `[weak self]` and use `self?.` inside the loop, or let `.task` own the loop.
- A cancelled `sink` gets no completion. A cancelled `async` call usually throws, so its `catch` runs: see "Cancellation is not a failure" above. A cancelled loop over `values` ends with no error, so the code after it runs: check `Task.isCancelled` there.
- While the loop is busy, `values` loses what a `PassthroughSubject` sends, and keeps only the latest value of a `CurrentValueSubject` or `@Published`. Put `buffer(size:prefetch:whenFull:)` before it if each value matters. A `sink` subscribes at once, but a loop in a new `Task` starts later: what a `PassthroughSubject` sends before that is lost, also with a buffer.
- `Future` starts its work when it is created, with no subscriber. For an old caller that still needs a publisher, wrap it in `Deferred`, and inside it cancel the task in `handleEvents(receiveCancel:)`: Combine does not cancel it. In the Swift 6 language mode, put this wrapper in a `@MainActor` function, because the promise of a `Future` is not `Sendable`.
