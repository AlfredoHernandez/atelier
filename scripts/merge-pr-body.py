#!/usr/bin/env python3
"""Puts a new generated PR text between Atelier's markers and keeps the rest of the current body.
Prints the merged body. Exit 0: merged. Exit 2: it could not merge, and it prints nothing."""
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


def ending_with_newline(text):
    return text if text.endswith("\n") else text + "\n"


def wrapped(generated):
    if START in generated or END in generated:
        raise MergeError("the generated text already has Atelier markers")
    return f"{START}\n{ending_with_newline(generated)}{END}\n"


def merge(current, generated):
    block = wrapped(generated)
    starts, ends = current.count(START), current.count(END)
    if starts == 0 and ends == 0:
        return block, current.strip() != ""
    if starts != 1 or ends != 1 or current.index(START) > current.index(END):
        raise MergeError("the current body has broken Atelier markers: fix them by hand")
    before = current[: current.index(START)]
    after = current[current.index(END) + len(END) :]
    return before + block.rstrip("\n") + (after if after else "\n"), False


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
    sys.stdout.write(body)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
