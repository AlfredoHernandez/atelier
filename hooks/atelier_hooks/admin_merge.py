import re

from .decision import deny
from .flags import has_flag
from .hidden_options import WRITE_IT_LITERALLY, has_a_word_that_could_be_an_option
from .shell import program_calls

MERGE_OPTIONS_WITH_VALUE = {
    "-b", "--body", "-F", "--body-file", "-t", "--subject", "-A", "--author-email", "--match-head-commit", "-R", "--repo"
}
UNPARSEABLE_ADMIN_MERGE = re.compile(r"\bgh\b.*\bpr\b.*\bmerge\b.*--admin\b", re.DOTALL)


def _is_pr_merge(arguments):
    return "pr" in arguments and "merge" in arguments[arguments.index("pr") + 1 :]


def _merge_words(arguments):
    """The words after `merge`, without the value of an option: gh never reads that one as an option."""
    words = arguments[arguments.index("merge", arguments.index("pr")) + 1 :]
    return [word for previous, word in zip([""] + words, words) if previous not in MERGE_OPTIONS_WITH_VALUE]


def _denial():
    return deny("Atelier: 'gh pr merge --admin' bypasses branch protection. Merge only when the PR's checks allow it.")


def _check_merge(call):
    if has_flag(call.arguments, None, "--admin"):
        return _denial()
    if call.has_braces or has_a_word_that_could_be_an_option(_merge_words(call.arguments)):
        return WRITE_IT_LITERALLY
    return None


def check_admin_merge(command):
    try:
        for call in program_calls(command):
            decision = _check_merge(call) if call.program == "gh" and _is_pr_merge(call.arguments) else None
            if decision:
                return decision
    except ValueError:
        if UNPARSEABLE_ADMIN_MERGE.search(command):
            return _denial()
    return None
