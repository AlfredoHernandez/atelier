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

## Concurrency

A project's `AGENTS.md` wins. If the project already uses another model, such as RxJava or callbacks, follow it in the code it owns, and ask before you migrate it.

- Use coroutines and `Flow` for new asynchronous code. Do not add new threads, executors, callbacks or `AsyncTask` for it. Wrap a single callback with `suspendCancellableCoroutine`, and cancel the request in `invokeOnCancellation`. Wrap repeated callbacks with `callbackFlow`, and end it with `awaitClose` that removes the listener.
- Start coroutines in a scope that owns the work: `viewModelScope`, `lifecycleScope`, an injected scope, or `LaunchedEffect` and `rememberCoroutineScope` in Compose. Never use `GlobalScope`. Do not use `runBlocking` in production code or tests.
- Inject dispatchers instead of naming `Dispatchers.IO` or `Dispatchers.Default` in the code. A suspend function is safe to call from the main thread: it moves its blocking work with `withContext`.
- View models expose state as `StateFlow`. The UI collects it with the lifecycle, such as `collectAsStateWithLifecycle()` in Compose or `repeatOnLifecycle` in views.
- When you catch `Exception` or `Throwable` in a coroutine, rethrow `CancellationException`, or cancellation stops working. `runCatching` around a suspend call catches it too, so do not use it there, or rethrow it.
- Protect shared mutable state with `Mutex`, `MutableStateFlow.update` or a dispatcher that runs one coroutine at a time, such as `limitedParallelism(1)` on an injected dispatcher. Like an actor, it lets other coroutines run at each suspend call, so check the state again after one. Do not hold a lock (`synchronized`, `ReentrantLock`, `@Synchronized`) across a suspend call. `Mutex` is not reentrant: do not nest `withLock` on the same one.
- In tests, use `runTest`, so delays use virtual time. Pass the code a test dispatcher made from `runTest`'s `testScheduler`, so all of them share one clock. If the code uses `Dispatchers.Main`, as `viewModelScope` does, call `Dispatchers.setMain` before each test and `Dispatchers.resetMain` after it.
