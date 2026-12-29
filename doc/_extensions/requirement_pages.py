"""The pages and the sections of the requirement specification, read from its source.

The test specification has the same structure, so it is not written down a second time:
:func:`read_pages` follows the toctrees from ``index.rst``, and :func:`read_page` takes the
title, the sections and the requirements of one page in their order. A new page or section
is found by itself.

The source is read line by line. It uses few forms: a title with a line below it, a
toctree, and a requirement as a directive with an ``:id:``. A form that would hide a
requirement from this reader is an error, with the file and the line: a title with a line
above it, a page that does not exist or that is in no toctree, a toctree with ``:glob:``,
an ``include``, and a line that looks like a requirement but gives no identifier.
Comments and code blocks do not count.

The build also compares the identifiers with those that Sphinx found (:func:`compare`), so
a form that nobody thought of stops the build too.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from sphinx.errors import ExtensionError

#: A line of one repeated mark. ``..`` and ``::`` have their own meaning.
_MARKS = re.compile(r"^(?!(?:\.\.|::)$)([^\w\s])\1+$")
_DIRECTIVE = re.compile(r"^( *)\.\. ([\w-]+):: *(.*)$")
_ANY_DIRECTIVE = re.compile(r"^ *\.\. +([\w:-]+?) ?::(?: |$)")
#: The directives whose text is no markup.
_LITERAL = {"code", "code-block", "sourcecode", "parsed-literal", "literalinclude"}
_LITERAL |= {"math", "mermaid", "raw"}
#: ``..`` with text that is no directive, target, footnote or substitution.
_COMMENT = re.compile(r"^ *\.\.(?: +(?![_\[|])|$)")
#: A line that a person means as a requirement or a toctree, in any spelling.
_LOOKS_LIKE = re.compile(
    r"^\s*(?:[-*+]\s+)*\.\.\s*(?:us|un|sys|sreq|toctree|include)\s*:", re.IGNORECASE
)
_FORM = "'.. sreq:: Title', with one space after the two dots"
_OPTION = re.compile(r"^ +:([\w-]+): *(.*)$")
_TITLED_ENTRY = re.compile(r"^.*<([^<>]+)>$")


@dataclass(frozen=True, slots=True)
class Requirement:
    """One need of the requirement specification: ``kind`` is its directive, such as ``sreq``."""

    need_id: str
    title: str
    kind: str


@dataclass(slots=True)
class Section:
    """A title, and what stands below it before the next title of the same level."""

    title: str
    requirements: list[Requirement] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)

    def every_requirement(self) -> Iterator[Requirement]:
        """The requirements here and in all sections below, in the order of the page."""
        yield from self.requirements
        for section in self.sections:
            yield from section.every_requirement()


@dataclass(frozen=True, slots=True)
class Toctree:
    """The pages of one toctree, with the caption above them (empty if it has none)."""

    caption: str
    pages: tuple[Page, ...]


@dataclass(frozen=True, slots=True)
class Page:
    """One page: ``name`` is its path below the specification, without the suffix."""

    name: str
    content: Section
    toctrees: tuple[Toctree, ...]

    def walk(self) -> Iterator[Page]:
        """This page and all pages below it, in the order of the navigation."""
        yield self
        for toctree in self.toctrees:
            for page in toctree.pages:
                yield from page.walk()


def read_pages(root: Path) -> Page:
    """The start page of the specification in the folder ``root``, with every page below it."""
    seen: dict[str, str] = {}
    start = _read(root, "index", "the start page", seen)
    for path in sorted(root.rglob("*.rst")):
        name = path.relative_to(root).with_suffix("").as_posix()
        if name not in seen:
            raise ExtensionError(f"{path} is in no toctree")
    return start


def compare(start: Page, exported: set[str]) -> None:
    """Stop the build if Sphinx found other requirements than this reader."""
    found = {one.need_id for page in start.walk() for one in page.content.every_requirement()}
    problems = [
        f"{text}: {', '.join(sorted(names))}"
        for text, names in (
            ("only Sphinx found", exported - found),
            ("only the test specification found", found - exported),
        )
        if names
    ]
    if problems:
        raise ExtensionError(
            "The test specification reads other requirements than Sphinx. "
            f"{'; '.join(problems)}. If the requirement specification changed since its last "
            "build, build without --no-index. Otherwise the source has a form that "
            "doc/_extensions/requirement_pages.py does not know."
        )


def _read(root: Path, name: str, origin: str, seen: dict[str, str]) -> Page:
    if name in seen:
        raise ExtensionError(f"{name}.rst is in the toctree of both {seen[name]} and {origin}")
    seen[name] = origin
    path = root / f"{name}.rst"
    if not path.is_file():
        raise ExtensionError(f"{origin} names the page {name}, but {path} does not exist")
    content, toctrees = read_page(path.read_text(encoding="utf-8"), f"{name}.rst")
    folder = name.rpartition("/")[0]
    return Page(
        name,
        content,
        tuple(
            Toctree(caption, tuple(_read(root, _join(folder, e), name, seen) for e in entries))
            for caption, entries in toctrees
        ),
    )


def _join(folder: str, entry: str) -> str:
    if entry.startswith("/"):
        return entry[1:]
    return f"{folder}/{entry}" if folder else entry


def read_page(text: str, where: str) -> tuple[Section, list[tuple[str, list[str]]]]:
    """The title with everything below it, and each toctree as its caption and its entries."""
    lines = _without_literal_text(text.splitlines())
    open_sections: list[Section] = []
    underlines: list[str] = []
    toctrees: list[tuple[str, list[str]]] = []
    for number, line in enumerate(lines):
        if _is_title(lines, number):
            mark = lines[number + 1][0]
            if mark not in underlines:
                underlines.append(mark)
            level = underlines.index(mark)
            if level > len(open_sections):
                raise ExtensionError(f"{where}:{number + 1}: a title skips a level: {line}")
            if level == 0 and open_sections:
                raise ExtensionError(f"{where}:{number + 1}: a second title of the page: {line}")
            section = Section(line.strip())
            del open_sections[level:]
            if open_sections:
                open_sections[-1].sections.append(section)
            open_sections.append(section)
            if level == 0:
                page = section
            continue
        if _MARKS.match(line) and not _is_title(lines, number - 1):
            raise ExtensionError(f"{where}:{number + 1}: a line of marks that is below no title")
        looks_like = _LOOKS_LIKE.match(line)
        found = _DIRECTIVE.match(line)
        if not found:
            if looks_like:
                raise ExtensionError(f"{where}:{number + 1}: write it as {_FORM}: {line.strip()}")
            continue
        indent, kind, argument = found[1], found[2].lower(), found[3]
        options, body = _block(lines, number + 1, len(indent))
        if kind == "include":
            raise ExtensionError(f"{where}:{number + 1}: an include is not supported here")
        if kind == "toctree":
            if "glob" in options:
                raise ExtensionError(f"{where}:{number + 1}: a :glob: is not supported here")
            toctrees.append((options.get("caption", ""), [_entry(e) for e in body]))
        elif looks_like and not (options.get("id") and argument.strip()):
            raise ExtensionError(
                f"{where}:{number + 1}: a requirement needs its title on this line and its "
                f":id: directly below: {line.strip()}"
            )
        elif "id" in options:
            if not open_sections:
                raise ExtensionError(f"{where}:{number + 1}: {options['id']} is above the title")
            requirement = Requirement(options["id"], argument.strip(), kind)
            open_sections[-1].requirements.append(requirement)
    if not open_sections:
        raise ExtensionError(f"{where} has no title")
    return page, toctrees


def _without_literal_text(lines: list[str]) -> list[str]:
    """The same lines, with an empty line for each line of a comment or a code block."""
    out: list[str] = []
    skipped_below: int | None = None
    for line in lines:
        indent = len(line) - len(line.lstrip())
        if skipped_below is not None and (not line.strip() or indent > skipped_below):
            out.append("")
            continue
        skipped_below = None
        directive = _ANY_DIRECTIVE.match(line)
        if directive:
            if directive[1].lower() in _LITERAL:
                skipped_below = indent
        elif _COMMENT.match(line) and not _LOOKS_LIKE.match(line):
            skipped_below = indent
            line = ""
        elif line.rstrip().endswith("::"):
            skipped_below = indent
        out.append(line)
    return out


def _is_title(lines: list[str], number: int) -> bool:
    """Whether a line is a title: not indented, after an empty line, with a line of marks below."""
    line = lines[number]
    if not line.strip() or line[0].isspace() or _MARKS.match(line):
        return False
    if number and lines[number - 1].strip():
        return False
    return number + 1 < len(lines) and bool(_MARKS.match(lines[number + 1].rstrip()))


def _block(lines: list[str], start: int, indent: int) -> tuple[dict[str, str], list[str]]:
    """The options of a directive, and the lines of its body without the empty ones."""
    options: dict[str, str] = {}
    body: list[str] = []
    in_options = True
    for line in lines[start:]:
        if not line.strip():
            in_options = False
            continue
        if len(line) - len(line.lstrip()) <= indent:
            break
        option = _OPTION.match(line) if in_options else None
        if option:
            options[option.group(1)] = option.group(2).strip()
        else:
            in_options = False
            body.append(line.strip())
    return options, body


def _entry(entry: str) -> str:
    titled = _TITLED_ENTRY.match(entry)
    return titled.group(1).strip() if titled else entry
