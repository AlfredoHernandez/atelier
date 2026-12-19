#!/usr/bin/env python3
"""Shows what stopped the agent, from the session logs of Claude Code.
Exit 0: it printed the report, with friction or not. Exit 2: it could not read the logs."""
import argparse
import json
import os
import re
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import NamedTuple, Optional

ATELIER_ROOT = Path(__file__).resolve().parent.parent
HOOK_REJECTION = re.compile(r"^PreToolUse:\S+ hook error: ")
USER_REJECTION = "user-rejected"
REASON_LIMIT = 160


class Question(NamedTuple):
    reason: str
    seconds: Optional[float]


class SessionLogs:
    def __init__(self):
        self.tools = {}
        self.asked = {}
        self.results = {}

    def add(self, row):
        timestamp = row.get("timestamp")
        if parse_time(timestamp) is None:
            return
        self._add_hook_question(timestamp, row.get("attachment"))
        for block in content_blocks(row):
            if block.get("type") == "tool_use":
                self.tools.setdefault(str(block.get("id")), (timestamp, str(block.get("name"))))
            elif block.get("type") == "tool_result":
                result = (timestamp, row.get("toolDenialKind"), str(block.get("content")))
                self.results.setdefault(str(block.get("tool_use_id")), result)

    def _add_hook_question(self, timestamp, attachment):
        if isinstance(attachment, dict) and attachment.get("type") == "hook_success":
            reason = question_reason(attachment.get("stdout"))
            if reason is not None:
                self.asked.setdefault(str(attachment.get("toolUseID")),(timestamp, reason))

    def hook_questions(self, since):
        return [
            Question(general_reason(reason), self._wait(identifier, timestamp))
            for identifier, (timestamp, reason) in self.asked.items()
            if timestamp >= since
        ]

    def agent_questions(self, since):
        return [
            Question(name, self._wait(identifier, timestamp))
            for identifier, (timestamp, name) in self.tools.items()
            if name == "AskUserQuestion" and timestamp >= since
        ]

    def hook_rejections(self, since):
        return [
            general_reason(HOOK_REJECTION.sub("", content))
            for _, _, content in self._denied(since)
            if HOOK_REJECTION.match(content)
        ]

    def tools_rejected_by_user(self, since):
        return [self._tool_name(identifier) for identifier, kind, _ in self._denied(since) if kind == USER_REJECTION]

    def tools_blocked_by_claude_code(self, since):
        return [
            self._tool_name(identifier)
            for identifier, kind, content in self._denied(since)
            if kind != USER_REJECTION and not HOOK_REJECTION.match(content)
        ]

    def _denied(self, since):
        return [
            (identifier, kind, content)
            for identifier, (timestamp, kind, content) in self.results.items()
            if kind and identifier not in self.asked and timestamp >= since
        ]

    def _tool_name(self, identifier):
        return self.tools.get(identifier, (None, "unknown tool"))[1]

    def _wait(self, identifier, asked):
        if identifier not in self.results:
            return None
        return (parse_time(self.results[identifier][0]) - parse_time(asked)).total_seconds()


def parse_time(timestamp):
    try:
        time = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return None
    return time if time.tzinfo else None


def content_blocks(row):
    message = row.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []


def question_reason(stdout):
    try:
        answer = json.loads(stdout)["hookSpecificOutput"]
        return str(answer.get("permissionDecisionReason")) if answer["permissionDecision"] == "ask" else None
    except (AttributeError, KeyError, TypeError, ValueError):
        return None


def general_reason(reason):
    """Other hooks may quote the command in their reason, so it does not return theirs."""
    if not reason.startswith("Atelier: "):
        return "a hook that is not Atelier's"
    without_commands = re.sub(r"`[^`]*/[^`]*`", "`...`", reason)
    without_project = re.sub(r"repositories/[^/\s]+", "repositories/<name>", without_commands)
    line = " ".join(without_project.split())
    return line if len(line) <= REASON_LIMIT else line[: REASON_LIMIT - 3] + "..."


def read_logs(folder):
    logs = SessionLogs()
    for path in sorted(folder.rglob("*.jsonl")):
        with path.open(encoding="utf-8", errors="replace") as lines:
            for line in lines:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if isinstance(row, dict):
                    logs.add(row)
    return logs


def duration(seconds):
    minutes, seconds = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m {seconds}s" if minutes else f"{seconds}s"


def total_wait(questions):
    return sum(question.seconds or 0 for question in questions)


def unanswered_note(questions):
    count = sum(question.seconds is None for question in questions)
    return f", {count} with no answer" if count else ""


def grouped(items, key):
    groups = defaultdict(list)
    for item in items:
        groups[key(item)].append(item)
    return groups


def question_lines(title, questions):
    if not questions:
        return []
    groups = grouped(questions, lambda question: question.reason)
    by_wait = sorted(groups.items(), key=lambda group: (-total_wait(group[1]), group[0]))
    return [f"{title}: {len(questions)}, waited {duration(total_wait(questions))}{unanswered_note(questions)}"] + [
        f"  {len(group)}x  waited {duration(total_wait(group))}, "
        f"longest {duration(max(question.seconds or 0 for question in group))}{unanswered_note(group)}  {reason}"
        for reason, group in by_wait
    ]


def count_lines(title, reasons):
    if not reasons:
        return []
    groups = grouped(reasons, lambda reason: reason)
    by_count = sorted(groups.items(), key=lambda group: (-len(group[1]), group[0]))
    return [f"{title}: {len(reasons)}"] + [f"  {len(group)}x  {reason}" for reason, group in by_count]


def report(logs, since):
    lines = [
        *question_lines("Questions from hooks", logs.hook_questions(since)),
        *question_lines("Questions from the agent", logs.agent_questions(since)),
        *count_lines("Rejected by hooks", logs.hook_rejections(since)),
        *count_lines("Blocked by Claude Code", logs.tools_blocked_by_claude_code(since)),
        *count_lines("Rejected by you", logs.tools_rejected_by_user(since)),
    ]
    return lines or ["No friction found"]


def default_folder():
    """Claude Code names the folder after the path where the session started."""
    configuration = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return configuration / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(ATELIER_ROOT))


def parse_arguments():
    parser = argparse.ArgumentParser(description="Shows what stopped the agent, from the session logs of Claude Code.")
    parser.add_argument("folder", nargs="?", type=Path, help="folder with the logs (default: those of this Atelier)")
    parser.add_argument("--since", type=date.fromisoformat, metavar="YYYY-MM-DD", help="first day to read, in UTC")
    return parser.parse_args()


def main():
    arguments = parse_arguments()
    folder = arguments.folder or default_folder()
    if not folder.is_dir():
        print(f"friction-report: no session logs in {folder}", file=sys.stderr)
        return 2
    since = arguments.since.isoformat() if arguments.since else ""
    try:
        logs = read_logs(folder)
    except OSError as error:
        print(f"friction-report: {error}", file=sys.stderr)
        return 2
    print("\n".join(report(logs, since)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
