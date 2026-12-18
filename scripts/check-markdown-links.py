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
CODE_OR_COMMENT = re.compile(r"(`+[^`]*`+)|<!--.*?(-->|$)")
FENCE_START = re.compile(r"^\s*(?:(?:[-*+]|\d+[.)]|>)\s*)*(`{3,}(?=[^`]*$)|~{3,})")
FENCE_END = re.compile(r"^[\s>]*(`{3,}|~{3,})\s*$")
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)")
LINK = re.compile(r"(?<!\\)\]\(\s*(?:<([^>]*)>|((?:[^\s()]|\([^\s()]*\))+))(?:\s+[^)]*)?\)")
LINK_TEXT = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
HEADING = re.compile(r"^ {0,3}#{1,6}\s+(.*?)(?:\s+#+)?\s*$")
CODE_OR_MARKUP = re.compile(r"(`+[^`]*`+)|</?[a-zA-Z][^>]*>|(?<!\w)(_+)(?=[^\s_])(.*?)(?<=[^\s_])\2(?!\w)")
CUSTOM_ANCHOR = re.compile(r"<[a-zA-Z][^>]*\s(?:id|name)=[\"']([^\"']+)[\"']")
EXTERNAL = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)")
PAGE_TOP = "top"


def fail(message):
    print(f"check-markdown-links: {message}", file=sys.stderr)
    sys.exit(2)


def tracked_files(project):
    result = subprocess.run(
        ["git", "-C", project, "ls-files", "-z"], capture_output=True, encoding="utf-8", errors="replace"
    )
    if result.returncode != 0:
        fail(result.stderr.strip() or "git ls-files failed")
    return [path for path in result.stdout.split("\0") if path and os.path.lexists(os.path.join(project, path))]


def with_parent_folders(files):
    paths = {"."}
    for path in files:
        while path:
            paths.add(path)
            path = posixpath.dirname(path)
    return paths


def is_markdown_file(project, path):
    return path.endswith(".md") and not os.path.islink(os.path.join(project, path))


def read(project, path):
    with open(os.path.join(project, path), encoding="utf-8", errors="replace") as file:
        return file.read()


def quote_depth(fence):
    return fence.string[: fence.start(1)].count(">")


def closes(line, fence):
    end = FENCE_END.match(line)
    return bool(end) and end.group(1).startswith(fence.group(1)) and quote_depth(end) == quote_depth(fence)


def without_comments(line):
    comments = [match for match in CODE_OR_COMMENT.finditer(line) if not match.group(1)]
    left_open = any(not comment.group(2) for comment in comments)
    return CODE_OR_COMMENT.sub(lambda match: match.group(1) or "", line), left_open


def visible_lines(text):
    fence = None
    in_comment = False
    for number, line in enumerate(text.splitlines(), start=1):
        if in_comment:
            _, end, line = line.partition("-->")
            in_comment = not end
        if fence:
            if closes(line, fence):
                fence = None
        elif not in_comment:
            fence = FENCE_START.match(line)
            if not fence:
                line, in_comment = without_comments(line)
                yield number, line


def heading_anchor(heading):
    text = LINK_TEXT.sub(r"\1", heading)
    text = CODE_OR_MARKUP.sub(lambda match: match.group(1) or match.group(3) or "", text).lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def anchors(text):
    found = {PAGE_TOP}
    used = set()
    for _, line in visible_lines(text):
        found.update(CUSTOM_ANCHOR.findall(CODE_SPAN.sub("", line)))
        match = HEADING.match(line)
        if match:
            used.add(next_free_anchor(heading_anchor(match.group(1)), used))
    return found | used


def next_free_anchor(base, used):
    name = base
    repeat = 0
    while name in used:
        repeat += 1
        name = f"{base}-{repeat}"
    return name


def relative_links(text):
    for number, line in visible_lines(text):
        for match in LINK.finditer(CODE_SPAN.sub("", line)):
            link = match.group(1) or match.group(2)
            if link and not EXTERNAL.match(link):
                yield number, link


def resolve(source, link):
    path, _, heading = link.partition("#")
    path = unquote(path.partition("?")[0])
    if not path:
        return source, unquote(heading)
    folder = "" if path.startswith("/") else posixpath.dirname(source)
    return posixpath.normpath(posixpath.join(folder, path.lstrip("/"))), unquote(heading)


def find_problems(project, files):
    paths = with_parent_folders(files)
    texts = {path: read(project, path) for path in files if is_markdown_file(project, path)}
    anchors_by_path = {path: anchors(text) for path, text in texts.items()}
    for source, text in texts.items():
        for number, link in relative_links(text):
            target, heading = resolve(source, link)
            if target not in paths:
                yield f"{source}:{number}: missing file: {link}"
            elif heading and target in anchors_by_path and heading not in anchors_by_path[target]:
                yield f"{source}:{number}: missing heading: {link}"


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
