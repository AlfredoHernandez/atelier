---
name: atelier-ci-check
description: Finds why a CI run failed, in GitHub Actions or Xcode Cloud, and proposes a fix without changing code. Use it when the user asks why CI, a check or a cloud build failed.
---

# CI check

Find why a CI run failed, and say what would fix it.

This skill changes no code, makes no commits and pushes nothing. A fix follows "Changing a project's code" in Atelier's `AGENTS.md`, after the user agrees. If a step fails or you cannot continue, stop and explain why.

For an open PR whose GitHub Actions check fails, suggest the `babysit` role: it reads the log, fixes the failure and pushes. This skill is for the rest: Xcode Cloud, runs with no PR such as a build on the default branch, and a diagnosis with no change.

## 1. Prepare

Find the repo: a project in the registry, or Atelier itself. For a project, follow "Working on a project" in Atelier's `AGENTS.md`. Every git command uses `git -C <path>`. Every `gh` command runs from the repo root, as `(cd <path> && gh ...)`.

Read what the project says about its CI: `.github/workflows/`, and the docs that its `AGENTS.md` names, such as a CI or release doc. They may list failures already known, and what a workflow publishes.

## 2. Find the failed run

Start from what the user gives: a PR, a branch, a commit, a run URL, or "the last failure". Without one, list the latest failures:

```bash
(cd <path> && gh run list --status failure --limit 10 --json databaseId,workflowName,headBranch,headSha,createdAt,url)
```

That list has only GitHub Actions. To see every check of a commit, Xcode Cloud too:

```bash
(cd <path> && gh api repos/{owner}/{repo}/commits/<sha>/check-runs --paginate --jq '.check_runs[] | select(.conclusion != "success" and .conclusion != "skipped") | {id, name, app: .app.slug, conclusion, details_url}')
(cd <path> && gh api repos/{owner}/{repo}/commits/<sha>/status --jq '.statuses[] | select(.state != "success") | {context, state, description, target_url}')
```

A check with `conclusion` `null` still runs: say so, and do not wait for it.

## 3. Read the failure

GitHub Actions (`app` is `github-actions`):

```bash
(cd <path> && gh run view <run-id> --log-failed > <log-file>)
```

Save the log in the temporary folder, outside Atelier, and search it for the first error, such as `error:`, `e: `, `FAILED`, `BUILD FAILED` or `Process completed with exit code`. GitHub keeps logs for a limited time: if the log is empty, say so.

Xcode Cloud (`app` is `xcode-cloud`): it writes its errors and failed tests to the check:

```bash
(cd <path> && gh api repos/{owner}/{repo}/check-runs/<id> --jq '.output.title, .output.summary, .output.text')
```

The text is HTML: the errors are in `<code>` tags. The full log and the button to rerun are only in App Store Connect. Do not sign in to App Store Connect and do not ask for its API keys: if the check does not say enough, give the user its `details_url` and ask them to read the log there.

Another app or a status: report its `details_url` and what it says.

## 4. Find the cause

Compare with the last run of the same workflow that passed, with `gh run list --workflow <name> --status success --limit 1`, and read the commits in between with `git -C <path> log --oneline <good-sha>..<bad-sha>`.

Put the failure in one group:

- Known: the project's docs describe it. Follow what they say.
- Code: a compile error or a failed test that the commits explain. To confirm it, you may run that test or build with the `atelier-test` or `atelier-build` skill on the same commit. Get the commit as step 2 of the `atelier-verify-feature` skill says, with its rules about the working tree and the branch, and switch back at the end.
- Setup: signing, secrets, tool or system versions, the runner's image, or a workflow file.
- Passing: a timeout, the network or the runner, with no change that explains it.

## 5. Rerun only with permission

Ask before you rerun a workflow, even one that looks like a passing failure. A rerun of a release or internal build workflow may publish the app again. Say what the workflow does, from its file, and ask. Then:

```bash
(cd <path> && gh run rerun <run-id> --failed)
```

Do not cancel runs, and do not change workflows, secrets or settings.

## 6. Report

- The repo, the workflow or check, the run URL, the commit and its branch.
- The cause and its group, with the few log lines that show it.
- What you ran to confirm it, and the branch the project is on now.
- What you could not read, such as an expired log or an Xcode Cloud log.
- The fix you propose, as steps.

Then ask whether to fix it. For an open PR with a GitHub Actions failure, ask whether to start the `babysit` role instead.
