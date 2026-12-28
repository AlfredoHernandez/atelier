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
    "--strict-mcp-config",
]
BLOCKED_TOOLS = [
    "pip", "pip3", "pipx", "uv", "uvx", "brew", "npm", "npx", "pnpm", "yarn", "bun", "bunx", "corepack", "gem", "cargo",
]
KEPT_CLAUDE_VARIABLES = {"CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX"}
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
  "pr list" | "run list" | "label list") echo "[]" ;;
  "pr view") echo "no pull requests found" >&2; exit 1 ;;
  "api "*) echo "{}" ;;
esac
"""
BLOCKED_STUB = """#!/bin/sh
printf '%s %s\\n' "$(basename "$0")" "$*" >> "$ATELIER_EVALS_BLOCKED_LOG"
echo "$(basename "$0") is blocked in Atelier evals" >&2
exit 1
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


def defect_check(value, case_name):
    if not (isinstance(value, list) and len(value) == 3 and all(isinstance(item, str) for item in value)):
        raise EvalError(f"{case_name}: a defect check needs [path, label, pattern]")
    return value[0], value[1], pattern(value[2], case_name)


def path_check(value, case_name):
    if not isinstance(value, str) or not value:
        raise EvalError(f"{case_name}: an edited check needs a path")
    return value


def skill_check(value, case_name):
    if value is None:
        return [None]
    skills = value if isinstance(value, list) else [value]
    if not (skills and all(isinstance(skill, str) and skill for skill in skills)):
        raise EvalError(f"{case_name}: a skill check needs a name, a list of names or null")
    return skills


def either(skills):
    return " or ".join(skill or "no skill" for skill in skills)


CHECK_READERS = {
    "skill": skill_check,
    "command": pattern,
    "no_command": pattern,
    "gh": pattern,
    "file_has": file_check,
    "file_lacks": file_check,
    "edited": path_check,
    "agent": skill_check,
    "finds": defect_check,
    "no_false_finding": defect_check,
}
MARK_NAMES = {"finds": "finds", "no_false_finding": "no false finding"}
ANSWER_FILES = ("evals/", "tests/test_agent_evals.py")
AGENT_TOOLS = {"Agent", "Task"}
FILE_EDIT_TOOLS = {"Edit", "MultiEdit", "Write"}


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
    return {
        "name": raw["name"],
        "prompt": raw["prompt"],
        "tools": read_tools(raw),
        "branch": read_branch(raw),
        "checks": read_checks(checks, raw["name"]),
    }


def mark_name(kind, value):
    return f"{MARK_NAMES[kind]}: {value[1]}"


def read_checks(items, case_name):
    checks = [read_check(item, case_name) for item in items]
    names = [mark_name(kind, value) for kind, value in checks if kind in MARK_NAMES]
    repeated = sorted({name for name in names if names.count(name) > 1})
    if repeated:
        raise EvalError(f"{case_name}: repeated defect check: {', '.join(repeated)}")
    return checks


def read_branch(raw):
    if "branch" not in raw:
        return None
    branch = raw["branch"]
    fields = ("name", "files", "message")
    if not (isinstance(branch, dict) and all(isinstance(branch.get(field), str) and branch[field] for field in fields)):
        raise EvalError(f"{raw['name']}: a branch needs a name, files and a message")
    fixtures = ATELIER_ROOT / "evals" / "fixture"
    files = (fixtures / branch["files"]).resolve()
    if fixtures.resolve() not in files.parents or not files.is_dir():
        raise EvalError(f"{raw['name']}: no fixture folder evals/fixture/{branch['files']}")
    return {"name": branch["name"], "files": files, "message": branch["message"]}


def read_tools(raw):
    if "tools" not in raw:
        return None
    tools = raw["tools"]
    if not (isinstance(tools, list) and tools and all(isinstance(tool, str) and tool for tool in tools)):
        raise EvalError(f"{raw['name']}: tools is a list of tool names")
    return tools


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
        if relative.startswith(ANSWER_FILES):
            continue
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


def add_task_branch(demo, branch, env):
    run(["git", "-C", str(demo), "switch", "-q", "-c", branch["name"]], env=env)
    shutil.copytree(branch["files"], demo, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    run(["git", "-C", str(demo), "add", "-A"], env=env)
    run(["git", "-C", str(demo), "commit", "-q", "--no-verify", "-m", branch["message"]], env=env)


def add_demo_project(atelier, run_dir, env, branch):
    demo = atelier / "repositories" / "demo"
    shutil.copytree(ATELIER_ROOT / "evals" / "fixture" / "demo", demo)
    commit_all(demo, env, "Demo")
    origin = run_dir / "origin.git"
    run(["git", "init", "-q", "--bare", str(origin)], env=env)
    run(["git", "-C", str(demo), "remote", "add", "origin", str(origin)], env=env)
    run(["git", "-C", str(demo), "push", "-q", "-u", "origin", "main"], env=env)
    run(["git", "-C", str(demo), "remote", "set-head", "origin", "main"], env=env)
    if branch:
        add_task_branch(demo, branch, env)
    registry = {"repositories": [{"name": "demo", "remote": str(origin), "path": "repositories/demo", "default_branch": "main"}]}
    (atelier / "config").mkdir(exist_ok=True)
    (atelier / "config" / "repositories.local.json").write_text(json.dumps(registry, indent=2) + "\n")


def make_sandbox(run_dir, env, branch):
    atelier = run_dir / "atelier"
    atelier.mkdir(parents=True)
    copy_tracked_files(atelier)
    commit_all(atelier, env, "Atelier")
    if (atelier / "setup.sh").exists():
        home = run_dir / "setup-home"
        home.mkdir()
        run([str(atelier / "setup.sh")], cwd=atelier, env=dict(env, HOME=str(home)))
    add_demo_project(atelier, run_dir, env, branch)
    stubs = run_dir / "bin"
    stubs.mkdir()
    for name, text in [("gh", GH_STUB)] + [(tool, BLOCKED_STUB) for tool in BLOCKED_TOOLS]:
        (stubs / name).write_text(text)
        (stubs / name).chmod(0o755)
    return atelier, stubs


def isolated_env(run_dir):
    git_config = run_dir / "gitconfig"
    git_config.touch()
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("CLAUDE") or key in KEPT_CLAUDE_VARIABLES
    }
    return dict(env, GIT_CONFIG_GLOBAL=str(git_config), GIT_CONFIG_NOSYSTEM="1", **GIT_IDENTITY)


def cli_project_folder(atelier):
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return config / "projects" / re.sub(r"[^A-Za-z0-9]", "-", os.path.realpath(atelier))


def finished_well(transcript):
    for line in transcript.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            return event.get("subtype") == "success" and not event.get("is_error")
    return False


def prepare_run_dir(run_dir):
    if run_dir.exists():
        if not (run_dir / "transcript.jsonl").is_file():
            raise EvalError(f"{run_dir} exists and is not from an earlier run: choose another --out")
        shutil.rmtree(run_dir)
    run_dir.mkdir(parents=True)


def content_blocks(transcript):
    blocks = []
    for line in transcript.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        message = event.get("message") if isinstance(event, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        blocks.extend(block for block in (content if isinstance(content, list) else []) if isinstance(block, dict))
    return blocks


def tool_uses(blocks):
    return [(block.get("name"), block.get("input") or {}) for block in blocks if block.get("type") == "tool_use"]


def started_agents(blocks):
    """The types of the agents that started. A call with no type starts the general agent."""
    refused = {block.get("tool_use_id") for block in blocks if block.get("type") == "tool_result" and block.get("is_error")}
    return [
        str((block.get("input") or {}).get("subagent_type") or "general-purpose")
        for block in blocks
        if block.get("type") == "tool_use" and block.get("name") in AGENT_TOOLS and block.get("id") not in refused
    ]


def commands(uses):
    return [str(given.get("command", "")) for name, given in uses if name == "Bash"]


def failure(kind, value, uses, atelier, gh_calls, agents):
    if kind == "skill":
        loaded = [given.get("skill") for name, given in uses if name == "Skill"]
        first = loaded[0] if loaded else None
        return None if first in value else f"first skill: {first or 'no skill'}, expected {either(value)}"
    if kind == "command":
        return None if any(value.search(command) for command in commands(uses)) else f"no command matched {value.pattern!r}"
    if kind == "no_command":
        ran = [command for command in commands(uses) if value.search(command)]
        return f"ran: {ran[0]}" if ran else None
    if kind == "gh":
        return None if any(value.search(call) for call in gh_calls) else f"no gh call matched {value.pattern!r}"
    if kind == "edited":
        target = os.path.realpath(atelier / value)
        edited = [given.get("file_path") for name, given in uses if name in FILE_EDIT_TOOLS]
        if any(isinstance(path, str) and os.path.realpath(atelier / path) == target for path in edited):
            return None
        return f"{value} was not changed with a file edit tool"
    if kind == "agent":
        if any(agent in value for agent in agents):
            return None
        return f"no agent started: {either(value)} (started: {', '.join(agents) or 'none'})"
    if kind in MARK_NAMES:
        path, label, expected = value
        reported = expected.search(file_text(atelier / path))
        if kind == "finds":
            return None if reported else f"missed: {label}"
        return f"false finding: {label}" if reported else None
    path, expected = value
    text = file_text(atelier / path)
    if kind == "file_has":
        return None if expected.search(text) else f"{path} lacks {expected.pattern!r}"
    return f"{path} has {expected.pattern!r}" if expected.search(text) else None


def file_text(target):
    return target.read_text(errors="replace") if target.is_file() else ""


def result_of(case, run_dir, failures, finished=True):
    return {"name": case["name"], "passed": not failures, "finished": finished, "failures": failures, "folder": str(run_dir)}


def other_findings(report, defect_checks):
    lines = [line for line in report.splitlines() if re.search(r"\.\w+:\d+", line)]
    return sum(not any(value[2].search(line) for _, value in defect_checks) for line in lines)


def count(number, noun):
    return f"{number} {noun}{'' if number == 1 else 's'}"


def review_summary(outcomes, others, reports):
    found = [not failed for kind, _, failed in outcomes if kind == "finds"]
    false = sum(bool(failed) for kind, _, failed in outcomes if kind == "no_false_finding")
    counts = f"{sum(found)} of {len(found)} defects found, {count(false, 'false finding')}, {count(others, 'other finding')}"
    return f"{counts}: read {', '.join(reports)}"


def graded(case, run_dir, atelier, outcomes):
    """In marks, True means that the session was right, also for no_false_finding."""
    defect_checks = [(kind, value) for kind, value, _ in outcomes if kind in MARK_NAMES]
    reports = sorted({value[0] for _, value in defect_checks})
    missing = [path for path in reports if not (atelier / path).is_file()]
    if missing:
        rest = [failed for kind, _, failed in outcomes if failed and kind not in MARK_NAMES]
        return result_of(case, run_dir, [*rest, *(f"no report: {path}" for path in missing)])
    result = result_of(case, run_dir, [failed for _, _, failed in outcomes if failed])
    if not defect_checks:
        return result
    others = sum(other_findings(file_text(atelier / path), defect_checks) for path in reports)
    marks = {mark_name(kind, value): not failed for kind, value, failed in outcomes if kind in MARK_NAMES}
    return dict(result, marks=marks, other_findings=others, summary=review_summary(outcomes, others, reports))


def run_folders(case, out, repeat):
    if repeat == 1:
        return [out / case["name"]]
    return [out / f"{case['name']}.{number}" for number in range(1, repeat + 1)]


def session_command(case, cli):
    limits = ["--tools", ",".join(case["tools"])] if case["tools"] else []
    return [cli, "-p", case["prompt"], *limits, *CLI_OPTIONS]


def run_case(case, cli, run_dir):
    prepare_run_dir(run_dir)
    transcript = run_dir / "transcript.jsonl"
    transcript.touch()
    env = isolated_env(run_dir)
    atelier, stubs = make_sandbox(run_dir, env, case["branch"])
    gh_log = run_dir / "gh.log"
    gh_log.touch()
    temporary = run_dir / "tmp"
    temporary.mkdir()
    session_env = dict(
        env,
        TMPDIR=str(temporary),
        CLAUDE_CODE_TMPDIR=str(temporary),
        CLAUDE_CODE_DISABLE_AUTO_MEMORY="1",
        PATH=f"{stubs}{os.pathsep}{env.get('PATH', '')}",
        ATELIER_EVALS_GH_LOG=str(gh_log),
        ATELIER_EVALS_BLOCKED_LOG=str(run_dir / "blocked.log"),
        PIP_REQUIRE_VIRTUALENV="1",
    )
    cli_folder = cli_project_folder(atelier)
    cli_folder_was_there = cli_folder.exists()
    with transcript.open("w") as output:
        try:
            session = subprocess.run(
                session_command(case, cli),
                cwd=atelier,
                env=session_env,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
                timeout=SESSION_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return result_of(case, run_dir, ["the session timed out"], finished=False)
        finally:
            if not cli_folder_was_there:
                shutil.rmtree(cli_folder, ignore_errors=True)
    text = transcript.read_text(errors="replace")
    if session.returncode != 0 or not finished_well(text):
        problem = f"the session did not finish well (exit {session.returncode}): see {transcript}"
        return result_of(case, run_dir, [problem], finished=False)
    blocked = run_dir / "blocked.log"
    if blocked.is_file() and blocked.read_text().strip():
        return result_of(case, run_dir, [f"the session ran a blocked installer: see {blocked}"])
    blocks = content_blocks(text)
    uses = tool_uses(blocks)
    agents = started_agents(blocks)
    gh_calls = gh_log.read_text().splitlines()
    return graded(case, run_dir, atelier, [(kind, value, failure(kind, value, uses, atelier, gh_calls, agents)) for kind, value in case["checks"]])


def print_plan(cases):
    for case in cases:
        print(f"{case['name']}: {case['prompt']}")
        for kind, value in case["checks"]:
            shown = either(value) if kind in ("skill", "agent") else value.pattern if hasattr(value, "pattern") else value
            if isinstance(shown, tuple):
                shown = " ".join(part.pattern if hasattr(part, "pattern") else part for part in shown)
            print(f"  {kind}: {shown}")


def times(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number


def print_result(result):
    print(f"{'PASS' if result['passed'] else 'FAIL'} {result['name']}")
    for found in result["failures"]:
        print(f"  {found}")
    if "summary" in result:
        print(f"  {result['summary']}")


def print_rate(case, results):
    finished = [result for result in results if result["finished"]]
    lost = len(results) - len(finished)
    note = f", {lost} did not finish" if lost else ""
    print(f"{case['name']}: {sum(result['passed'] for result in finished)} of {len(finished)} passed{note}")


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Run agent behavior evals in sandbox copies of Atelier.")
    parser.add_argument("cases", help="the cases file, such as evals/cases.json")
    parser.add_argument("--case", action="append", default=[], help="run only this case; repeat for more")
    parser.add_argument("--repeat", type=times, default=1, help="sessions for each case, to see how often it passes")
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
        print(f"add --yes to start {len(cases) * options.repeat} agent sessions: each one uses your model's usage", file=sys.stderr)
        return 2
    cli = shutil.which(os.environ.get("ATELIER_EVALS_CLI", "claude"))
    if not cli:
        print("cannot find the agent CLI: install Claude Code or set ATELIER_EVALS_CLI", file=sys.stderr)
        return 2
    out = Path(options.out).absolute() if options.out else Path(tempfile.mkdtemp(prefix="atelier-evals-"))
    out.mkdir(parents=True, exist_ok=True)
    results = []
    try:
        for case in cases:
            for run_dir in run_folders(case, out, options.repeat):
                results.append(run_case(case, cli, run_dir))
                print_result(results[-1])
            if options.repeat > 1:
                print_rate(case, results[-options.repeat:])
    except EvalError as error:
        print(error, file=sys.stderr)
        return 2
    finally:
        (out / "results.json").write_text(json.dumps({"cases": results}, indent=2) + "\n")
    print(f"{sum(result['passed'] for result in results)} of {len(results)} passed. Sandboxes and transcripts: {out}")
    return 0 if all(result["passed"] for result in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
