import re

from .decision import deny
from .flags import has_flag
from .shell import program_calls

UNPARSEABLE_ADMIN_MERGE = re.compile(r"\bgh\b.*\bpr\b.*\bmerge\b.*--admin\b", re.DOTALL)


def _is_pr_merge(arguments):
    return "pr" in arguments and "merge" in arguments[arguments.index("pr") + 1 :]


def _denial():
    return deny("Atelier: 'gh pr merge --admin' bypasses branch protection. Merge only when the PR's checks allow it.")


def check_admin_merge(command):
    try:
        for call in program_calls(command):
            if call.program == "gh" and _is_pr_merge(call.arguments) and has_flag(call.arguments, None, "--admin"):
                return _denial()
    except ValueError:
        if UNPARSEABLE_ADMIN_MERGE.search(command):
            return _denial()
    return None
