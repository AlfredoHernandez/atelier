# Swift format on commit

In a project with Swift files, a git pre-commit hook (a script that git runs before each commit) formats the Swift files of that commit with [SwiftFormat](https://github.com/nicklockwood/SwiftFormat). It covers your commits and the agent's. Install it with `brew install swiftformat`.

`add-project.sh` installs the hook. For a project that you added before, or to remove it:

```bash
./scripts/swift-hook.sh --install <project>
```

```bash
./scripts/swift-hook.sh --uninstall <project>
```

- Settings: [config/swift/](../config/swift/). A `.swiftformat` or `.swift-version` at the root of a project wins.
- To leave out generated or copied code, use `--exclude <path>`, relative to the project root.
- Your own options go in `config/swift.local.swiftformat`, which git ignores. For example, a file header: `--header "//\n//  Copyright © {year} Your Name. All rights reserved.\n//"`. **Careful:** it replaces the header of every Swift file that you commit, also someone else's copyright notice. Do not use it if you work on other people's code in a project without its own `.swiftformat`.
- It never replaces another pre-commit hook.
- A partly staged file is not changed: the commit goes on only if that part is already formatted. To format before a commit, run `../../scripts/swift-format.sh <file.swift>...` from the project root.
- Some rules change code, not only layout. See the limits in [ADR 0006](adr/0006-swift-format-on-commit.md).
