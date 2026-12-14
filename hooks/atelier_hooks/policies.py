from datetime import datetime

from .admin_merge import check_admin_merge
from .agents_gate import AgentsGate
from .attribution import check_attribution
from .git_safety import check_git_safety
from .publishing import check_publishing
from .repository import git_repository_in
from .unattended import UnattendedMode


def _strictest(decisions):
    found = [decision for decision in decisions if decision]
    return next((d for d in found if d.action == "deny"), found[0] if found else None)


def _local_now():
    return datetime.now().astimezone()


def evaluate(event, root):
    if event.kind == "shell":
        checks = [check_git_safety(event.command), check_publishing(event.command, git_repository_in(event.cwd))]
        return _strictest(checks + [check_attribution(event.command, event.cwd), check_admin_merge(event.command)])
    gate, unattended = AgentsGate(root), UnattendedMode(root, _local_now)
    if event.kind == "edit":
        return _strictest([unattended.check_edit(event.path, event.tool), gate.check_edit(event.path, event.session, event.agent)])
    if event.kind == "read":
        gate.record_read(event.path, event.session, event.agent)
    elif event.kind == "written":
        return unattended.record_request(event.path, event.session, event.agent)
    elif event.kind == "prompt":
        return unattended.answer(event.session, event.text)
    elif event.kind == "reset":
        gate.reset(event.session)
        if event.source == "compact":
            return unattended.restore(event.session)
        unattended.end(event.session)
    elif event.kind == "end":
        unattended.end(event.session)
    return None
