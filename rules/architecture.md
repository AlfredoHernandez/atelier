---
description: How to organize an app's code in features and layers
globs: "**/*.swift,**/*.kt,**/*.kts"
alwaysApply: false
paths:
  - "**/*.swift"
  - "**/*.kt"
  - "**/*.kts"
---

# Code organization

A project's `AGENTS.md` wins over this rule. If it describes its own structure, follow that. If it does not, but the code already follows a clear structure, follow that structure in new code. Say once per task how it differs from this rule, and ask before you change it.

## Slices

- Slice by feature first: each feature, such as login or settings, has its own folder or module. A feature never imports another feature. Code that more than one feature needs goes in a shared folder or module, which imports no feature. When a feature needs another, it declares an interface in its domain, and the composition root connects them.
- A shared folder or module holds only code that more than one feature uses and that belongs to none of them, such as a network client or the design system's components. Move code there when a second feature needs it, not before. A feature's models and screens stay in the feature. If the shared module grows into parts that have nothing in common, split it.
- A feature does not navigate to another feature. It says that the user wants to leave, such as with a closure or an event like `onLoggedIn`, and the composition root, or a router or coordinator that it owns, decides which screen comes next.
- Then slice each feature by layer:
  - Domain: models, use cases and the interfaces that the feature needs, such as a repository. No UI framework, network, database or dependency injection framework.
  - Presentation: view models and presenters. They turn domain results into what the UI shows. They do not import SwiftUI, UIKit or Compose. On Android, a view model may extend Jetpack's `ViewModel`.
  - UI: views and screens. They show what presentation gives them and send user actions to it.
  - Data: the clients, stores and mappers that implement the domain's interfaces, such as an API or a database.
- Dependencies point toward the domain. UI imports presentation. Presentation and data import the domain. The domain imports none of them. An interface lives with the code that uses it, not with the code that implements it.
- Only the composition root creates concrete types and connects the layers and features: the app target or its main module. Do not create them inside a feature. With a dependency injection framework, such as Hilt, its graph is the composition root, also when a feature holds its own bindings. Follow the project's setup.
- Combine sources in the composition root, such as "load from the network, save a copy, and use the copy if the network fails". Write it there as a small function, or as a type that implements the domain's interface and wraps the others. The view model, the network client and the store each keep one job and do not know about the strategy. A business rule in it, such as how old a copy can be, stays in the domain. If the project already combines sources in another place, such as its repositories, follow that.
- A mapper is a pure function: the same input always gives the same output, with no network, disk, clock or saved state. In the data layer, it takes the raw answer, such as the body and the status code, or the type that a library already decoded, and returns a domain model or throws. The type with the shape of the API stays private to the data layer, so that a change in the API stops at the mapper. In presentation, it takes a domain model and returns what the screen shows, and it gets the current date, the locale and the time zone as parameters. Test it with direct calls and no test doubles.

## Dependencies

Choose the smallest shape that does the job when a type needs something from outside. If the project already uses one shape for the same case, follow that.

| What the type needs | Shape |
|---|---|
| One operation, or one event to report, such as `load` or `onLoggedIn` | A function: a closure in Swift, a function type in Kotlin |
| Several operations that belong together, such as read, save and delete | An interface: a protocol in Swift |
| One operation with several implementations that share contract tests, or that the dependency injection framework must bind | An interface |
| Code with no network, disk, clock or other edge, such as a mapper or a business rule | The concrete type, with no interface |

- For one operation, do not add an interface only because a test needs a double: a function can be replaced too. For several operations at an edge, such as the network or the disk, an interface with one implementation is fine.
- Where this file says that a feature declares an interface, one operation can be a function type instead.
- When a type gets several functions that always travel together, make them one interface.
- When two functions have the same signature, the parameter's name must say which is which.

## Folders or modules

- Folders in one target are fine for a small app, but nothing stops a wrong import there. When a rule above must be checked by the build, propose to move the feature or the layer to its own module. Ask first, and move it as "Existing code" says.
- In a module, keep types internal by default. Make public only what another module uses.
- Do not add a module for one type. Add one when it keeps a dependency rule, lets features or layers build and test apart, or is used by more than one app.

## Existing code

- New code follows this rule, unless the project has its own structure, as the top of this rule says.
- When a change touches code that breaks it, such as a view that calls the network or a feature that imports another, say so and propose where it goes. Ask before you move it.
- A move goes in its own commit, with no change in behavior, on the branch of the task unless the user asks for its own PR. Its tests pass before and after. If the code has no tests, write them first, as `atelier-remove-dead-code` does for the behavior that stays.
