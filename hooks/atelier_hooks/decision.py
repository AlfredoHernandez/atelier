from typing import NamedTuple


class Decision(NamedTuple):
    action: str
    reason: str


def ask(reason):
    return Decision("ask", reason)


def deny(reason):
    return Decision("deny", reason)
