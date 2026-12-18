#!/usr/bin/env python3
"""Lists the relative links of a project's tracked Markdown files that point to a missing
file or heading. Exit 0: none. Exit 1: some. Exit 2: it could not run."""
import os
import posixpath
import re
import subprocess
import sys
from urllib.parse import unquote

USAGE = "usage: check-markdown-links.py <project-path>"
FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
LINK = re.compile(r"\]\(\s*(?:<([^>]*)>|([^\s)]+))(?:\s+[^)]*)?\)")
LINK_TEXT = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
HEADING = re.compile(r"^#{1,6}\s+(.*?)(?:\s+#+)?\s*$")
EXTERNAL = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)")


def fail(message):
    print(f"check-markdown-links: {message}", file=sys.stderr)
    sys.exit(2)


def tracked_files(project):
    result = subprocess.run(
        ["git", "-C", project, "ls-files", "-z"], capture_output=True, encoding="utf-8", errors="replace"
    )
    if result.returncode != 0:
        fail(result.stderr.strip() or "git ls-files failed")
    return [path for path in result.stdout.split("\0") if path]


def with_parent_folders(files):
    paths = {"."}
    for path in files:
        while path:
            paths.add(path)
            path = posixpath.dirname(path)
    return paths


def lines_outside_fences(text):
    fence = None
    for number, line in enumerate(text.splitlines(), start=1):
        match = FENCE.match(line)
        if fence:
            if match and match.group(1).startswith(fence) and not match.group(2).strip():
                fence = None
        elif match:
            fence = match.group(1)
        else:
            yield number, line


def anchor(heading):
    text = LINK_TEXT.sub(r"\1", heading).lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors(text):
    found = set()
    for _, line in lines_outside_fences(text):
        match = HEADING.match(line)
        if not match:
            continue
        base = name = anchor(match.group(1))
        repeat = 0
        while name in found:
            repeat += 1
            name = f"{base}-{repeat}"
        found.add(name)
    return found


def relative_links(text):
    for number, line in lines_outside_fences(text):
        for match in LINK.finditer(CODE_SPAN.sub("", line)):
            link = match.group(1) or match.group(2)
            if link and not EXTERNAL.match(link):
                yield number, link


def find_problems(project, files):
    paths = with_parent_folders(files)
    texts = {path: read(project, path) for path in files if path.endswith(".md")}
    headings = {path: anchors(text) for path, text in texts.items()}
    for source, text in texts.items():
        for number, link in relative_links(text):
            path, _, heading = unquote(link).partition("#")
            target = posixpath.normpath(posixpath.join(posixpath.dirname(source), path)) if path else source
            if target not in paths:
                yield f"{source}:{number}: missing file: {link}"
            elif heading and target in headings and heading not in headings[target]:
                yield f"{source}:{number}: missing heading: {link}"


def read(project, path):
    with open(os.path.join(project, path), encoding="utf-8", errors="replace") as file:
        return file.read()


def main(arguments):
    if len(arguments) != 1:
        fail(USAGE)
    project = arguments[0]
    problems = list(find_problems(project, tracked_files(project)))
    for problem in problems:
        print(problem)
    if not problems:
        print("check-markdown-links: no broken links")
    return 1 if problems else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except OSError as error:
        fail(error)
