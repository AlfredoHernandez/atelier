from .admin_merge import check_admin_merge
from .agents_gate import AgentsGate
from .attribution import check_attribution
from .git_safety import check_git_safety
from .publishing import check_publishing
from .repository import git_repository_in


def _strictest(decisions):
    found = [decision for decision in decisions if decision]
    return next((d for d in found if d.action == "deny"), found[0] if found else None)


def evaluate(event, root):
    if event.kind == "shell":
        checks = [check_git_safety(event.command), check_publishing(event.command, git_repository_in(event.cwd))]
        return _strictest(checks + [check_attribution(event.command, event.cwd), check_admin_merge(event.command)])
    gate = AgentsGate(root)
    if event.kind == "edit":
        return gate.check_edit(event.path, event.session, event.agent)
    if event.kind == "read":
        gate.record_read(event.path, event.session, event.agent)
    elif event.kind == "reset":
        gate.reset(event.session)
    return None
