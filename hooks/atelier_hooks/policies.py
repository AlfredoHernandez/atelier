from datetime import datetime

from .admin_merge import check_admin_merge
from .agents_gate import AgentsGate
from .attribution import check_attribution
from .decision import joined, strictest
from .git_safety import check_git_safety
from .local_work import check_local_work
from .own_files import OwnFiles
from .paths import temporary_check, workspace_check
from .project_memory import memory_reminder
from .publishing import check_publishing
from .release import ReleasePermission
from .repository import git_repository_in
from .scheduling import check_scheduled_prompt
from .unattended import UnattendedMode


def _local_now():
    return datetime.now().astimezone()


def _check_command(event, release, root):
    def release_covers(call):
        return release.covers(event.session, event.agent, event.cwd, call)

    repository_in = git_repository_in(event.cwd, temporary_check(root))
    return strictest(
        [
            check_git_safety(event.command, workspace_check(root, event.cwd), repository_in),
            check_local_work(event.command, repository_in),
            check_publishing(event.command, repository_in, release_covers),
            check_attribution(event.command, event.cwd),
            check_admin_merge(event.command),
        ]
    )


def evaluate(event, root):
    release = ReleasePermission(root, _local_now)
    if event.kind == "shell":
        return _check_command(event, release, root)
    if event.kind == "schedule":
        return check_scheduled_prompt(event.text)
    gate, unattended = AgentsGate(root), UnattendedMode(root, _local_now)
    if event.kind == "edit":
        states = [state.check_edit(event.path, event.tool) for state in (unattended, release, OwnFiles(root))]
        return strictest(states + [gate.check_edit(event.path, event.session, event.agent)])
    if event.kind == "read":
        return memory_reminder(root, gate.record_read(event.path, event.session, event.agent))
    elif event.kind == "written":
        return unattended.record_request(event.path, event.session, event.agent)
    elif event.kind == "prompt":
        answered = unattended.answer(event.session, event.text)
        is_unattended = unattended.restore(event.session) is not None
        return joined([answered, release.request(event.session, event.agent, event.text, is_unattended)])
    elif event.kind == "reset":
        gate.reset(event.session)
        if event.source == "compact":
            return unattended.restore(event.session) or release.restore(event.session)
        release.end(event.session)
        unattended.end(event.session)
    elif event.kind == "end":
        release.end(event.session)
        unattended.end(event.session)
    return None
