import re

from .decision import deny
from .flags import has_flag, options_before_separator
from .hidden_options import WRITE_IT_LITERALLY, has_a_word_that_could_be_an_option
from .shell import program_calls

# gh never reads the value of one of these as an option, so `--body "$text"` hides nothing.
MERGE_OPTIONS_WITH_VALUE = (
    "-b", "--body", "-F", "--body-file", "-t", "--subject", "-A", "--author-email", "--match-head-commit", "-R", "--repo"
)
UNPARSEABLE_ADMIN_MERGE = re.compile(r"\bgh\b.*\bpr\b.*\bmerge\b.*--admin\b", re.DOTALL)


def _is_pr_merge(arguments):
    options = options_before_separator(arguments, MERGE_OPTIONS_WITH_VALUE)
    return [word for word in options if not word.startswith(("-", "$", "{"))][:2] == ["pr", "merge"]


def _denial():
    return deny("Atelier: 'gh pr merge --admin' bypasses branch protection. Merge only when the PR's checks allow it.")


def _check_merge(call, command):
    if has_flag(call.arguments, None, "--admin", with_value=MERGE_OPTIONS_WITH_VALUE):
        return _denial()
    if call.has_braces or has_a_word_that_could_be_an_option(call.arguments, command, MERGE_OPTIONS_WITH_VALUE):
        return WRITE_IT_LITERALLY
    return None


def check_admin_merge(command):
    try:
        for call in program_calls(command):
            decision = _check_merge(call, command) if call.program == "gh" and _is_pr_merge(call.arguments) else None
            if decision:
                return decision
    except ValueError:
        if UNPARSEABLE_ADMIN_MERGE.search(command):
            return _denial()
    return None
