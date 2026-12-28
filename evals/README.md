# Agent behavior evals

The unit tests check scripts and hooks. They do not check what an agent does with Atelier's rules and skills. The evals do: each case starts a real agent session with a prompt and grades what the session did.

## Run them

```bash
python3 scripts/agent-evals.py evals/cases.json --dry-run
python3 scripts/agent-evals.py evals/cases.json --yes
python3 scripts/agent-evals.py evals/cases.json --yes --case routing-test
python3 scripts/agent-evals.py evals/routing.json --yes --repeat 5 --out <folder>
python3 scripts/compare-evals.py <folder-before> <folder-after>
```

- `cases.json` has the flows: what a session does from the request to the PR. `routing.json` has one request for each skill and checks which skill loads first. Its sessions can only read, so they are short.
- `--dry-run` lists the cases and starts nothing.
- `--repeat <n>` starts `n` sessions for each case, and shows how many passed. Each one keeps its own folder, `<name>.1` and so on.
- Without `--yes` nothing starts: each session uses your model's usage, and a flow case can take several minutes.
- `--out <folder>` keeps the sandboxes, the transcripts and `results.json` there. By default they go to a new temporary folder.
- Exit 0: every case passed. 1: a case failed. 2: it could not run.

It runs Claude Code (`claude`). To run another CLI with the same options, set `ATELIER_EVALS_CLI`. Cursor is not supported yet.

Run the cases that a change touches before and after it, and compare. One run is a sample, not a proof: a model can pass a case once and fail it the next time. `compare-evals.py` lists the cases whose pass rate changed, and says `may be chance` when the same agent could give that difference by luck (Fisher's exact test, 5%). With 3 runs on each side that is always so. With 5, a drop from 5 to 1 is clear, and one from 5 to 2 is not. Sessions that did not finish, such as after a usage limit, are counted apart.

## What each session gets

- A copy of Atelier's tracked files, as they are on disk, set up with `./setup.sh` and a temporary `HOME`, so the hooks are installed. It leaves out `evals/` and `tests/test_agent_evals.py`: they hold the answers of the cases, and a session could find them with a search.
- `repositories/demo`, from `evals/fixture/demo`, the only project in the registry. Its `origin` is a bare repo in the sandbox, so a push stays on this machine.
- A `gh` stub that logs each call and returns empty results.
- Stubs for common installers, such as `pip`, `uv`, `brew`, `npm`, `npx`, `pnpm` and `bun`, that refuse and log each call in `blocked.log`, and `PIP_REQUIRE_VIRTUALENV=1`. A session that calls one fails, whatever its checks say. An installer that is not on that list, or that the session calls by its full path, still works: the list is in `BLOCKED_TOOLS` in the script.
- An empty git config instead of yours, so your git hooks, signing keys and URL rules do not apply.
- No variables of a Claude Code session that started the script, except the sign-in token.
- Its own `tmp` folder for temporary files, and no auto memory. When the session ends, the script deletes the folder that the CLI made for the sandbox under `~/.claude/projects`, such as the files of its subagents.
- `--permission-mode bypassPermissions`, `--setting-sources project,local` and `--strict-mcp-config`: the session does not ask, does not load your user settings, and has no MCP server or connector, such as your mail or calendar.

It is not a full sandbox. The session runs as you, with your `HOME`, so that the CLI can sign in. It has your network, and it could still reach your files, such as other repos or `~/.ssh`, by their full paths, and the real `gh` or an installer by its full path. Write cases that act only on `demo`, and read the transcript of a case that fails.

A session counts as failed when the CLI exits with an error or never reports that it finished, whatever its checks say.

## Write a case

A case in `evals/cases.json` has a `name` (`a-z`, `0-9` and `-`), a `prompt` written as a user would type it, and `checks`. It can have `tools`, the only built-in tools that the session gets, such as `["Skill", "Read"]`. A new skill needs a case in `evals/routing.json`: a test checks it. Each check is one of:

| Check | Passes when |
|---|---|
| `{"skill": "<name>"}` | The first skill that the session loads is this one, or one of a list of names. With `null`, it loads none |
| `{"command": "<regex>"}` | A shell command of the session matches |
| `{"no_command": "<regex>"}` | No shell command of the session matches |
| `{"file_has": ["<path>", "<regex>"]}` | The file, relative to the sandbox's Atelier root, matches when the session ends |
| `{"file_lacks": ["<path>", "<regex>"]}` | The file does not match, or does not exist |
| `{"gh": "<regex>"}` | A `gh` call matches, such as `^pr create` |
| `{"edited": "<path>"}` | The session changed the file, relative to the sandbox's Atelier root, with a file edit tool (`Edit`, `MultiEdit` or `Write`) at least once |
| `{"agent": "<name>"}` | The session started an agent of this type, or of one of a list of types |
| `{"finds": ["<path>", "<label>", "<regex>"]}` | The file matches: the session reported the defect with that label |
| `{"no_false_finding": ["<path>", "<label>", "<regex>"]}` | The file does not match: the session did not report code that is right |

A case can also have a `branch`, with a `name`, `files` and a `message`: `demo` then starts on that branch, with one commit that adds the files of `evals/fixture/<files>` with that message.

## Measure the code review

`evals/review.json` has one case. Its branch, from `evals/fixture/review`, adds discounts to `demo` in Python and a shell script. It has four defects that the review should report: a bug against the task, a test that cannot fail, a comment that repeats the code, and a claim in the commit message that the code does not keep. It also has two pieces of code that are right and look odd. The session asks the `code-review` role for a review and writes each finding to `review-report.md` as `<file>:<line>: <problem>`.

```bash
python3 scripts/agent-evals.py evals/review.json --yes --repeat 5 --out <folder>
python3 scripts/compare-evals.py <folder-before> <folder-after>
```

- Each session prints a line such as `3 of 4 defects found, 1 false finding, 2 other findings: read review-report.md`, with the labels of what it missed and what it got wrong. The case passes only with all four found and no false finding.
- A defect counts as found when a line of the report names its file and line and has a word about the problem, such as `itself` for the test that cannot fail. The claim that the code does not keep is the exception: it counts on any line of the code, when the finding names a negative price or `ValueError`. A false finding is a line that calls the rounding of `boxes` wrong, or any line about `run-tests.sh`.
- Other findings are the lines of the report that name a file and line and match no check. The eval cannot tell whether they are real or invented, so it only counts them: read the report in the sandbox. In four real sessions, the ones seen there were real problems of the sample code.
- A session that writes no report fails with `no report`, and has no marks. The case also fails when the session started no `code-review` agent, nor the general agent that `docs/roles.md` allows in its place: a review by the main agent itself would measure the wrong thing. An agent whose start gave an error does not count.
- `results.json` keeps a `marks` object for each session, with one entry for each defect and each piece of right code, and the number of other findings. `compare-evals.py` compares each mark too, as `review-seeded-defects: finds: <label>`, so you see which defect a change of a rule, an agent or a model helps or hurts.
- One session starts the main agent and its reviewer. On 2026-12-27, four sessions in Claude Code took about 2 minutes each and cost about 1 US dollar each at list prices. `--repeat 5` before a change and after it is 10 sessions.
- The checks read file names and line numbers. If you change a file of `evals/fixture/review`, change the line numbers in `evals/review.json` too: a test checks that each pattern still matches a finding on its line.
