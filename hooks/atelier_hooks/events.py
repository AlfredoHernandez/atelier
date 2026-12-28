"""Translates each tool's payload into a common event, and the decision back."""

import json
import os
from typing import NamedTuple

from .decision import Decision, Notice, deny


class Event(NamedTuple):
    kind: str
    session: str = ""
    agent: str = ""
    cwd: str = ""
    command: str = ""
    path: str = ""
    tool: str = ""
    text: str = ""
    source: str = ""
    hook: str = ""


def _file_event(kind, tool_input, cwd, **context):
    for key in ("file_path", "notebook_path", "path"):
        if tool_input.get(key):
            return Event(kind, cwd=cwd, path=os.path.join(cwd, tool_input[key]), **context)
    return None


class ClaudeAdapter:
    EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
    SHELL_TOOLS = {"Bash", "Monitor"}
    SCHEDULING_TOOLS = {"ScheduleWakeup", "CronCreate"}

    def parse(self, payload):
        name, tool = payload.get("hook_event_name"), payload.get("tool_name")
        tool_input, cwd = payload.get("tool_input") or {}, payload.get("cwd") or ""
        context = {"session": payload.get("session_id", ""), "agent": payload.get("agent_id", ""), "hook": name or ""}
        if name == "PreToolUse" and tool in self.SHELL_TOOLS:
            return Event("shell", cwd=cwd, command=tool_input.get("command") or "", **context)
        if name == "PreToolUse" and tool in self.SCHEDULING_TOOLS:
            return Event("schedule", text=tool_input.get("prompt") or "", **context)
        if name == "PreToolUse" and tool in self.EDIT_TOOLS:
            return _file_event("edit", tool_input, cwd, tool=tool, **context)
        if name == "PostToolUse" and tool == "Read":
            return _file_event("read", tool_input, cwd, **context)
        if name == "PostToolUse" and tool == "Write":
            return _file_event("written", tool_input, cwd, **context)
        if name == "UserPromptSubmit":
            return Event("prompt", text=payload.get("prompt") or "", **context)
        if name == "SessionStart" and payload.get("source") in ("compact", "clear"):
            return Event("reset", source=payload["source"], **context)
        if name == "SessionEnd":
            return Event("end", **context)
        return None

    def render(self, result, event):
        if result is None:
            return ""
        if isinstance(result, Notice):
            output = {"hookSpecificOutput": {"hookEventName": event.hook, "additionalContext": result.context}}
            if result.message:
                output["systemMessage"] = result.message
            return json.dumps(output)
        return json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": result.action,
                    "permissionDecisionReason": result.reason,
                }
            }
        )


class CursorAdapter:
    EDIT_TOOLS = {"Write", "Delete"}

    def parse(self, payload):
        name, tool = payload.get("hook_event_name"), payload.get("tool_name")
        tool_input = payload.get("tool_input") or {}
        roots = payload.get("workspace_roots") or [""]
        cwd = payload.get("cwd") or roots[0]
        context = {"session": payload.get("session_id") or payload.get("conversation_id", "")}
        # Commands also arrive as preToolUse, where Cursor does not apply "ask".
        if name == "beforeShellExecution":
            return Event("shell", cwd=cwd, command=payload.get("command", ""), **context)
        if name == "preToolUse" and tool in self.EDIT_TOOLS:
            return _file_event("edit", tool_input, cwd, tool=tool, **context)
        if name == "postToolUse" and tool == "Read":
            return _file_event("read", tool_input, cwd, **context)
        if name == "preCompact":
            return Event("reset", source="compact", **context)
        return None

    def render(self, decision, event):
        if not isinstance(decision, Decision):
            return "{}"
        if event.kind == "edit" and decision.action == "ask":
            decision = deny(decision.reason + " Cursor does not stop an edit to ask, so the user makes this change.")
        # The CLI shows `user_message` to the agent, so the reason goes in both.
        return json.dumps(
            {
                "permission": decision.action,
                "user_message": decision.reason,
                "agent_message": decision.reason,
            }
        )


def adapter_for(payload):
    return CursorAdapter() if "cursor_version" in payload else ClaudeAdapter()
