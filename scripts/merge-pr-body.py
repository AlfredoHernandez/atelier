#!/usr/bin/env python3
"""Puts a new generated PR text between Atelier's markers and keeps the rest of the current body.
Prints the merged body. Exit 0: merged. Exit 2: it could not merge, and it prints nothing."""
import re
import sys

USAGE = "usage: merge-pr-body.py <current-body-file> <generated-body-file>"
START = "<!-- atelier:start -->"
END = "<!-- atelier:end -->"


class MergeError(Exception):
    pass


def read(path):
    try:
        with open(path, encoding="utf-8", newline="") as file:
            return file.read().replace("\r\n", "\n")
    except OSError as error:
        raise MergeError(f"cannot read {path}: {error.strerror}")
    except UnicodeError:
        raise MergeError(f"cannot read {path}: it is not UTF-8")


def ending_with_newline(text):
    return text if text.endswith("\n") else text + "\n"


def marker_lines(text, marker):
    return [match.start() for match in re.finditer(rf"^{re.escape(marker)}[ \t]*$", text, re.MULTILINE)]


def wrapped(generated):
    if not generated.strip():
        raise MergeError("the generated text is empty")
    if marker_lines(generated, START) or marker_lines(generated, END):
        raise MergeError("the generated text already has Atelier markers")
    return f"{START}\n{ending_with_newline(generated)}{END}\n"


def merge(current, generated):
    block = wrapped(generated)
    starts, ends = marker_lines(current, START), marker_lines(current, END)
    if not starts and not ends:
        return block, current.strip() != ""
    if len(starts) != 1 or len(ends) != 1 or starts[0] > ends[0]:
        raise MergeError("the current body has broken Atelier markers: fix them by hand")
    before = current[: starts[0]]
    after = current[ends[0] + len(END) :].rstrip()
    return before + block.rstrip("\n") + after + "\n", False


def main(args):
    if len(args) != 2:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        body, replaced_text = merge(read(args[0]), read(args[1]))
    except MergeError as error:
        print(error, file=sys.stderr)
        return 2
    if replaced_text:
        print("the current body has no Atelier markers: edits by others in it are not kept", file=sys.stderr)
    sys.stdout.buffer.write(body.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
