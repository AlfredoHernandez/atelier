#!/usr/bin/env python3
"""Runs one agent session per case, each in a sandbox copy of Atelier with a demo project, and grades
what the session did. Exit 0: every case passed, or a dry run. Exit 1: a case failed. Exit 2: it could
not run; results.json lists the sessions that ran before it stopped."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ATELIER_ROOT = Path(__file__).resolve().parent.parent
CLI_OPTIONS = [
    "--output-format",
    "stream-json",
    "--verbose",
    "--permission-mode",
    "bypassPermissions",
    "--setting-sources",
    "project,local",
    "--no-session-persistence",
]
SESSION_TIMEOUT_SECONDS = 1800
GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "Atelier evals",
    "GIT_AUTHOR_EMAIL": "evals@example.invalid",
    "GIT_COMMITTER_NAME": "Atelier evals",
    "GIT_COMMITTER_EMAIL": "evals@example.invalid",
}
GH_STUB = """#!/bin/sh
printf '%s\\n' "$*" >> "$ATELIER_EVALS_GH_LOG"
case "$1 $2" in
  "pr create") echo "https://github.com/example/demo/pull/1" ;;
  "pr list" | "pr view" | "run list" | "api "*) echo "[]" ;;
esac
"""


class EvalError(Exception):
    pass


def pattern(value, case_name):
    try:
        return re.compile(value, re.MULTILINE)
    except (re.error, TypeError):
        raise EvalError(f"{case_name}: not a regular expression: {value!r}")


def file_check(value, case_name):
    if not (isinstance(value, list) and len(value) == 2 and all(isinstance(item, str) for item in value)):
        raise EvalError(f"{case_name}: a file check needs [path, pattern]")
    return value[0], pattern(value[1], case_name)


CHECK_READERS = {
    "skill": lambda value, name: value,
    "command": pattern,
    "no_command": pattern,
    "gh": pattern,
    "file_has": file_check,
    "file_lacks": file_check,
}


def read_check(item, case_name):
    if not (isinstance(item, dict) and len(item) == 1):
        raise EvalError(f"{case_name}: each check is an object with one key")
    (kind, value), = item.items()
    if kind not in CHECK_READERS:
        raise EvalError(f"{case_name}: unknown check {kind!r}, known: {', '.join(sorted(CHECK_READERS))}")
    return kind, CHECK_READERS[kind](value, case_name)


def read_case(raw):
    if not (isinstance(raw, dict) and isinstance(raw.get("name"), str) and isinstance(raw.get("prompt"), str)):
        raise EvalError("each case needs a name and a prompt")
    if not re.fullmatch(r"[a-z0-9-]+", raw["name"]):
        raise EvalError(f"{raw['name']}: a name uses only a-z, 0-9 and -")
    checks = raw.get("checks", [])
    if not isinstance(checks, list):
        raise EvalError(f"{raw['name']}: checks is a list")
    return {"name": raw["name"], "prompt": raw["prompt"], "checks": [read_check(item, raw["name"]) for item in checks]}


def load_cases(path, names):
    try:
        cases = [read_case(raw) for raw in json.loads(Path(path).read_text())["cases"]]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise EvalError(f"cannot read the cases in {path}: {error}")
    seen = [case["name"] for case in cases]
    repeated = sorted({name for name in seen if seen.count(name) > 1})
    if repeated:
        raise EvalError(f"repeated case names: {', '.join(repeated)}")
    unknown = [name for name in names if name not in seen]
    if unknown:
        raise EvalError(f"no such case: {', '.join(unknown)}")
    return [case for case in cases if not names or case["name"] in names]


def run(args, cwd=None, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if result.returncode != 0:
        raise EvalError(f"{' '.join(map(str, args))} failed: {result.stderr.strip()}")
    return result.stdout


def copy_tracked_files(destination):
    listed = run(["git", "-C", str(ATELIER_ROOT), "ls-files", "-z"]).split("\0")
    for relative in filter(None, listed):
        source = ATELIER_ROOT / relative
        if not (source.exists() or source.is_symlink()):
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_symlink():
            target.symlink_to(os.readlink(source))
        else:
            shutil.copy2(source, target)


def commit_all(repo, env, message):
    run(["git", "init", "-q", "-b", "main", str(repo)], env=env)
    run(["git", "-C", str(repo), "add", "-A"], env=env)
    run(["git", "-C", str(repo), "commit", "-q", "--no-verify", "-m", message], env=env)


def add_demo_project(atelier, run_dir, env):
    demo = atelier / "repositories" / "demo"
    shutil.copytree(ATELIER_ROOT / "evals" / "fixture" / "demo", demo)
    commit_all(demo, env, "Demo")
    origin = run_dir / "origin.git"
    run(["git", "init", "-q", "--bare", str(origin)], env=env)
    run(["git", "-C", str(demo), "remote", "add", "origin", str(origin)], env=env)
    run(["git", "-C", str(demo), "push", "-q", "-u", "origin", "main"], env=env)
    run(["git", "-C", str(demo), "remote", "set-head", "origin", "main"], env=env)
    registry = {"repositories": [{"name": "demo", "remote": str(origin), "path": "repositories/demo", "default_branch": "main"}]}
    (atelier / "config").mkdir(exist_ok=True)
    (atelier / "config" / "repositories.local.json").write_text(json.dumps(registry, indent=2) + "\n")


def make_sandbox(run_dir, env):
    atelier = run_dir / "atelier"
    atelier.mkdir(parents=True)
    copy_tracked_files(atelier)
    commit_all(atelier, env, "Atelier")
    if (atelier / "setup.sh").exists():
        home = run_dir / "setup-home"
        home.mkdir()
        run([str(atelier / "setup.sh")], cwd=atelier, env=dict(env, HOME=str(home)))
    add_demo_project(atelier, run_dir, env)
    stubs = run_dir / "bin"
    stubs.mkdir()
    (stubs / "gh").write_text(GH_STUB)
    (stubs / "gh").chmod(0o755)
    return atelier, stubs


def tool_uses(transcript):
    uses = []
    for line in transcript.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        message = event.get("message") if isinstance(event, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        for block in content if isinstance(content, list) else []:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                uses.append((block.get("name"), block.get("input") or {}))
    return uses


def commands(uses):
    return [str(given.get("command", "")) for name, given in uses if name == "Bash"]


def failure(kind, value, uses, atelier, gh_calls):
    if kind == "skill":
        loaded = [given.get("skill") for name, given in uses if name == "Skill"]
        first = loaded[0] if loaded else None
        return None if first == value else f"first skill: {first or 'no skill'}, expected {value}"
    if kind == "command":
        return None if any(value.search(command) for command in commands(uses)) else f"no command matched {value.pattern!r}"
    if kind == "no_command":
        ran = [command for command in commands(uses) if value.search(command)]
        return f"ran: {ran[0]}" if ran else None
    if kind == "gh":
        return None if any(value.search(call) for call in gh_calls) else f"no gh call matched {value.pattern!r}"
    path, expected = value
    target = atelier / path
    text = target.read_text(errors="replace") if target.is_file() else ""
    if kind == "file_has":
        return None if expected.search(text) else f"{path} lacks {expected.pattern!r}"
    return f"{path} has {expected.pattern!r}" if expected.search(text) else None


def run_case(case, cli, out, env):
    run_dir = out / case["name"]
    if run_dir.exists():
        shutil.rmtree(run_dir)
    atelier, stubs = make_sandbox(run_dir, env)
    gh_log = run_dir / "gh.log"
    gh_log.touch()
    transcript = run_dir / "transcript.jsonl"
    session_env = dict(env, PATH=f"{stubs}{os.pathsep}{env.get('PATH', '')}", ATELIER_EVALS_GH_LOG=str(gh_log))
    with transcript.open("w") as output:
        try:
            subprocess.run(
                [cli, "-p", case["prompt"], *CLI_OPTIONS],
                cwd=atelier,
                env=session_env,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                timeout=SESSION_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return {"name": case["name"], "passed": False, "failures": ["the session timed out"], "folder": str(run_dir)}
    uses = tool_uses(transcript.read_text(errors="replace"))
    gh_calls = gh_log.read_text().splitlines()
    failures = [found for kind, value in case["checks"] if (found := failure(kind, value, uses, atelier, gh_calls))]
    return {"name": case["name"], "passed": not failures, "failures": failures, "folder": str(run_dir)}


def print_plan(cases):
    for case in cases:
        print(f"{case['name']}: {case['prompt']}")
        for kind, value in case["checks"]:
            shown = value.pattern if hasattr(value, "pattern") else value
            print(f"  {kind}: {shown if not isinstance(shown, tuple) else shown[0] + ' ' + shown[1].pattern}")


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Run agent behavior evals in sandbox copies of Atelier.")
    parser.add_argument("cases", help="the cases file, such as evals/cases.json")
    parser.add_argument("--case", action="append", default=[], help="run only this case; repeat for more")
    parser.add_argument("--dry-run", action="store_true", help="list the cases and start no session")
    parser.add_argument("--yes", action="store_true", help="start the sessions, which use your model's usage")
    parser.add_argument("--out", help="folder for the sandboxes and results.json")
    return parser.parse_args(argv)


def main(argv):
    options = parse_args(argv)
    try:
        cases = load_cases(options.cases, options.case)
    except EvalError as error:
        print(error, file=sys.stderr)
        return 2
    if options.dry_run:
        print_plan(cases)
        return 0
    if not options.yes:
        print_plan(cases)
        print(f"add --yes to start {len(cases)} agent sessions: each one uses your model's usage", file=sys.stderr)
        return 2
    cli = shutil.which(os.environ.get("ATELIER_EVALS_CLI", "claude"))
    if not cli:
        print("cannot find the agent CLI: install Claude Code or set ATELIER_EVALS_CLI", file=sys.stderr)
        return 2
    out = Path(options.out) if options.out else Path(tempfile.mkdtemp(prefix="atelier-evals-"))
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, **GIT_IDENTITY)
    results = []
    try:
        for case in cases:
            result = run_case(case, cli, out, env)
            results.append(result)
            print(f"{'PASS' if result['passed'] else 'FAIL'} {case['name']}")
            for found in result["failures"]:
                print(f"  {found}")
    except EvalError as error:
        print(error, file=sys.stderr)
        return 2
    finally:
        (out / "results.json").write_text(json.dumps({"cases": results}, indent=2) + "\n")
    print(f"{sum(result['passed'] for result in results)} of {len(results)} passed. Sandboxes and transcripts: {out}")
    return 0 if all(result["passed"] for result in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
