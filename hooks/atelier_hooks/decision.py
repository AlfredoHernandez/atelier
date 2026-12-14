from typing import NamedTuple


class Decision(NamedTuple):
    action: str
    reason: str


class Notice(NamedTuple):
    message: str
    context: str


def ask(reason):
    return Decision("ask", reason)


def deny(reason):
    return Decision("deny", reason)
