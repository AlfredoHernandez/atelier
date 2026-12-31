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

## See a composable without a device

If `android preview --help` works, Google's `android` CLI can turn a `@Preview` into an image, with no emulator. Use it for a quick look while you change how something looks. It builds the module first.

```bash
(cd <path> && android preview list <module> --format=json)
(cd <path> && android preview render <module> --fqn=<methodFqn> --output=<temporary-folder> --format=json)
```

- `<module>` is the folder of the Gradle module, such as `app`. `<methodFqn>` comes from the list. Repeat `--fqn` for each preview, such as the light and the dark one: without it, every preview of the module is rendered.
- Do not install or update the CLI without asking. The first run of each version downloads its own packages: if `~/.android/cli/packs/<version>/preview` does not exist, with the version that `android --version` prints, ask before that first run.
- Look at each image. A non-zero exit, or an `error` in a result, means that nobody saw that preview.
- If no preview shows the state that you changed, add one only if the project would keep it.
- It does not replace the project's screenshot tests, nor the app on a device: a preview uses made-up data, and shows no navigation. In the PR, say that you saw the preview, not the app.

## Concurrency

A project's `AGENTS.md` wins. If the project already uses another model, such as RxJava or callbacks, follow it in the code it owns, and ask before you migrate it.

- Use coroutines and `Flow` for new asynchronous code. Do not add new threads, executors, callbacks or `AsyncTask` for it. Wrap a single callback with `suspendCancellableCoroutine`, and cancel the request in `invokeOnCancellation`. Wrap repeated callbacks with `callbackFlow`, and end it with `awaitClose` that removes the listener.
- Start coroutines in a scope that owns the work: `viewModelScope`, `lifecycleScope`, an injected scope, or `LaunchedEffect` and `rememberCoroutineScope` in Compose. Never use `GlobalScope`. Do not use `runBlocking` in production code or tests.
- Inject dispatchers instead of naming `Dispatchers.IO` or `Dispatchers.Default` in the code. A suspend function is safe to call from the main thread: it moves its blocking work with `withContext`.
- View models expose state as `StateFlow`. The UI collects it with the lifecycle, such as `collectAsStateWithLifecycle()` in Compose or `repeatOnLifecycle` in views.
- When you catch `Exception` or `Throwable` in a coroutine, rethrow `CancellationException`, or cancellation stops working. `runCatching` around a suspend call catches it too, so do not use it there, or rethrow it. Rethrow it before a fallback, a retry or an error message. `withTimeout` throws one too, but a timeout is a failure: use `withTimeoutOrNull` when a timeout needs a fallback or an error.
- A cancelled or replaced coroutine must not change the state of the one that replaced it. Its `finally` still runs, so a line there such as `isLoading = false` can hide the new load. Prefer `collectLatest` or `flatMapLatest`, which wait for the old block to end before they start the new one. If you keep the `Job`, call `cancelAndJoin()` before the new load, or compare the job before you write. Test it: start a load, cancel it, start another, and then let the first one end.
- Protect shared mutable state with `Mutex`, `MutableStateFlow.update` or a dispatcher that runs one coroutine at a time, such as `limitedParallelism(1)` on an injected dispatcher. Like an actor, it lets other coroutines run at each suspend call, so check the state again after one. Do not hold a lock (`synchronized`, `ReentrantLock`, `@Synchronized`) across a suspend call. `Mutex` is not reentrant: do not nest `withLock` on the same one.
- In tests, use `runTest`, so delays use virtual time. Pass the code a test dispatcher made from `runTest`'s `testScheduler`, so all of them share one clock. If the code uses `Dispatchers.Main`, as `viewModelScope` does, call `Dispatchers.setMain` before each test and `Dispatchers.resetMain` after it.
