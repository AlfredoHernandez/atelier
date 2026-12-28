#!/usr/bin/env python3
"""Builds Atelier's website: copies site/ to a folder and writes the changelog of CHANGELOG.md in its pages.
In each .html file it replaces <!-- atelier:changelog -->, <!-- atelier:versions --> and <!-- atelier:version -->.
Exit 0: built. Exit 2: it could not build, with the reason on stderr."""
import html
import re
import shutil
import sys
from pathlib import Path

USAGE = "usage: build-site.py <output-folder>"
ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
CHANGELOG = ROOT / "CHANGELOG.md"
REPOSITORY_FILES = "https://github.com/AlfredoHernandez/atelier/blob/main/"
CHANGELOG_PLACEHOLDER = "<!-- atelier:changelog -->"
UNRELEASED = "Unreleased"
VERSION_HEADING = re.compile(r"(\d+\.\d+\.\d+) - (\d{4}-\d{2}-\d{2})")
INLINE = re.compile(r"`([^`]+)`|\[((?:[^\]`]|`[^`]*`)+)\]\(([^)\s]+)\)|\*\*(.+?)\*\*")


class BuildError(Exception):
    pass


class Release:
    def __init__(self, name, date):
        self.name = name
        self.date = date
        self.lines = []

    @property
    def anchor(self):
        return "unreleased" if self.date is None else "v" + self.name.replace(".", "-")


def release_of(heading):
    if heading == UNRELEASED:
        return Release(UNRELEASED, None)
    match = VERSION_HEADING.fullmatch(heading)
    if not match:
        raise BuildError(f"cannot read the version heading: ## {heading}")
    return Release(match.group(1), match.group(2))


def releases_of(markdown):
    releases = []
    for line in markdown.splitlines():
        if line.startswith("## "):
            releases.append(release_of(line[3:].strip()))
        elif releases:
            releases[-1].lines.append(line)
    shown = [release for release in releases if release.date or any(line.strip() for line in release.lines)]
    if not any(release.date for release in shown):
        raise BuildError(f"{CHANGELOG.name} has no version")
    return shown


def link_target(target):
    if "://" in target or target.startswith(("#", "mailto:")):
        return target
    return REPOSITORY_FILES + target


def inline_html(text):
    parts = []
    position = 0
    for match in INLINE.finditer(text):
        parts.append(html.escape(text[position : match.start()]))
        code, label, target, bold = match.groups()
        if code is not None:
            parts.append(f"<code>{html.escape(code)}</code>")
        elif label is not None:
            parts.append(f'<a href="{html.escape(link_target(target))}">{inline_html(label)}</a>')
        else:
            parts.append(f"<strong>{inline_html(bold)}</strong>")
        position = match.end()
    parts.append(html.escape(text[position:]))
    return "".join(parts)


def blocks_of(lines):
    blocks = []
    for line in lines:
        text = line.strip()
        if not text:
            blocks.append(None)
        elif text.startswith("- "):
            if not blocks or not isinstance(blocks[-1], list):
                blocks.append([])
            blocks[-1].append(text[2:])
        elif blocks and isinstance(blocks[-1], list):
            blocks[-1][-1] += " " + text
        elif blocks and isinstance(blocks[-1], str):
            blocks[-1] += " " + text
        else:
            blocks.append(text)
    return [block for block in blocks if block]


def block_html(block):
    if isinstance(block, str):
        return f"<p>{inline_html(block)}</p>"
    items = "\n".join(f"<li>{inline_html(item)}</li>" for item in block)
    return f"<ul>\n{items}\n</ul>"


def release_html(release):
    date = f'\n<time datetime="{release.date}">{release.date}</time>' if release.date else ""
    body = "\n".join(block_html(block) for block in blocks_of(release.lines))
    return (
        f'<section class="release" id="{release.anchor}">\n'
        f'<header>\n<h2><a href="#{release.anchor}">{release.name}</a></h2>{date}\n</header>\n'
        f"{body}\n</section>"
    )


def replacements(releases):
    return {
        CHANGELOG_PLACEHOLDER: "\n".join(release_html(release) for release in releases),
        "<!-- atelier:versions -->": "\n".join(
            f'<a href="#{release.anchor}">{release.name}</a>' for release in releases
        ),
        "<!-- atelier:version -->": next(release.name for release in releases if release.date),
    }


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        raise BuildError(f"cannot read {path}: {error.strerror}")
    except UnicodeError:
        raise BuildError(f"cannot read {path}: it is not UTF-8")


def build(output):
    if output == SITE or SITE in output.parents:
        raise BuildError(f"the output folder is inside {SITE}")
    if output in SITE.parents:
        raise BuildError(f"the output folder contains {SITE}")
    pages = {page: read(page) for page in SITE.rglob("*.html")}
    if not any(CHANGELOG_PLACEHOLDER in text for text in pages.values()):
        raise BuildError(f"no page of {SITE} has {CHANGELOG_PLACEHOLDER}")
    filled = replacements(releases_of(read(CHANGELOG)))
    try:
        shutil.copytree(SITE, output, dirs_exist_ok=True)
    except OSError as error:
        raise BuildError(f"cannot copy {SITE} to {output}: {error}")
    for page, text in pages.items():
        for placeholder, value in filled.items():
            text = text.replace(placeholder, value)
        (output / page.relative_to(SITE)).write_text(text, encoding="utf-8")


def main(arguments):
    if len(arguments) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        build(Path(arguments[0]).resolve())
    except BuildError as error:
        print(f"build-site.py: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
