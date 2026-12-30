import traceback
from datetime import datetime, timedelta
from functools import partial

from .admin_merge import check_admin_merge
from .agents_gate import AgentsGate
from .attribution import check_attribution
from .decision import joined, strictest
from .device_names import check_device_names
from .git_safety import check_git_safety
from .local_work import check_local_work
from .other_sessions import OtherSessions
from .own_files import OwnFiles
from .paths import temporary_check, workspace_check
from .pr_media import check_pr_media
from .project_memory import memory_reminder
from .publishing import check_publishing
from .release import ReleasePermission
from .repository import git_repository_in
from .scheduling import check_scheduled_prompt
from .skipped_hooks import check_skipped_hooks
from .unattended import UnattendedMode


READS_ARE_KEPT = timedelta(days=14)


def _local_now():
    return datetime.now().astimezone()


def _answers(checks):
    """One check that fails says nothing, and the others still answer: the hooks fail open."""
    answers = []
    for check in checks:
        try:
            answers.append(check())
        except Exception:
            traceback.print_exc()
    return answers


def _check_command(event, release, sessions, root):
    def release_covers(call):
        return release.covers(event.session, event.agent, event.cwd, call)

    repository_in = git_repository_in(event.cwd, temporary_check(root))
    decision = strictest(
        _answers(
            [
                lambda: check_git_safety(event.command, workspace_check(root, event.cwd), repository_in),
                lambda: check_local_work(event.command, repository_in),
                lambda: check_publishing(event.command, repository_in, release_covers),
                lambda: check_attribution(event.command, event.cwd),
                lambda: check_pr_media(event.command, event.cwd, root),
                lambda: check_admin_merge(event.command),
                lambda: check_skipped_hooks(event.command),
                lambda: check_device_names(event.command),
            ]
        )
    )
    if decision is None or decision.action != "deny":
        _answers([partial(sessions.record_commit, event.command, event.cwd, event.session)])
    return decision


def _check_edit(event, states, gate, sessions):
    checks = [partial(state.check_edit, event.path, event.tool) for state in states]
    decision = strictest(_answers(checks + [partial(gate.check_edit, event.path, event.session, event.agent)]))
    if decision is not None:
        return decision
    return joined(_answers([partial(sessions.record_edit, event.path, event.session, event.agent)]))


def _after_read(event, gate, sessions, root):
    read = gate.record_read(event.path, event.session, event.agent)
    today = _local_now().date().isoformat()
    return joined(
        _answers(
            [
                partial(memory_reminder, root, read, event.agent, today),
                partial(sessions.notice_on_read, read, event.session, event.agent),
            ]
        )
    )


def _end_session(event, release, unattended, gate, sessions):
    unused_since = (_local_now() - READS_ARE_KEPT).timestamp()
    _answers(
        [
            partial(release.end, event.session),
            partial(unattended.end, event.session),
            partial(gate.forget_sessions_unused_since, unused_since, event.session),
            sessions.forget_stale,
        ]
    )


def evaluate(event, root):
    release, sessions = ReleasePermission(root, _local_now), OtherSessions(root, _local_now)
    if event.kind == "shell":
        return _check_command(event, release, sessions, root)
    if event.kind == "schedule":
        return check_scheduled_prompt(event.text)
    gate, unattended = AgentsGate(root), UnattendedMode(root, _local_now)
    if event.kind == "edit":
        return _check_edit(event, (unattended, release, OwnFiles(root)), gate, sessions)
    if event.kind == "read":
        return _after_read(event, gate, sessions, root)
    elif event.kind == "written":
        return unattended.record_request(event.path, event.session, event.agent)
    elif event.kind == "prompt":
        answered = unattended.answer(event.session, event.text)
        is_unattended = unattended.restore(event.session) is not None
        return joined([answered, release.request(event.session, event.agent, event.text, is_unattended)])
    elif event.kind == "reset":
        gate.reset(event.session)
        _answers([partial(sessions.reset, event.session)])
        if event.source == "compact":
            return unattended.restore(event.session) or release.restore(event.session)
        release.end(event.session)
        unattended.end(event.session)
    elif event.kind == "end":
        _end_session(event, release, unattended, gate, sessions)
    return None
