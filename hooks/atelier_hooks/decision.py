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


def strictest(decisions):
    found = [decision for decision in decisions if decision]
    return next((d for d in found if d.action == "deny"), found[0] if found else None)


def joined(notices):
    found = [notice for notice in notices if notice]
    if not found:
        return None
    return Notice(*("\n".join(filter(None, texts)) for texts in zip(*found)))
