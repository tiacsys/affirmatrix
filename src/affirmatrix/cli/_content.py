"""The current content of a node, as ``node show`` and ``edge show`` render it.

The content of a hash is what the record source of the current stream supplies
for it. JSON carries it in one form (:func:`encoded`), and text shows it in
lines (:func:`plain_lines`). Both verbs use these two, so there is one rule.

``edge show -v`` gives the content of both ends of an edge that is not affirmed:
one that is pending or has no last affirmation. There is no affirmation to
compare with (:class:`CurrentContent`). Its text lays a content that is a JSON object out by
field, and shows the content of one endpoint once.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Hashable, Mapping, Sequence

from affirmatrix.graph import Graph
from affirmatrix.records import ContentSource, RecordSource
from affirmatrix.sources import SourceError

KEY = "currentContent"

#: What a text report says of a content that is not valid UTF-8.
NOT_UTF_8 = "not valid UTF-8; U+FFFD marks the bytes that fail, --json is exact"

_UTF_8 = "utf-8"
_BASE64 = "base64"

#: The fields that the layout of a JSON object shows first, in this order: the
#: title, then the text of a need.
_FIRST_FIELDS = ("title", "content")

_INDENT = "    "


def encoded(data: bytes) -> tuple[str, str]:
    """The content as JSON carries it, and the name of its encoding.

    :implements: SEG-SREQ-328

    Text when the bytes are valid UTF-8. Otherwise their base64 form, so the
    JSON never changes a byte.
    """
    try:
        return data.decode(_UTF_8), _UTF_8
    except UnicodeDecodeError:
        return base64.b64encode(data).decode("ascii"), _BASE64


def plain_lines(data: bytes) -> tuple[list[str], bool]:
    """The lines of the content as it is, and whether the bytes are valid UTF-8.

    Bytes that are not valid UTF-8 show as U+FFFD. The line end of the last line
    adds no empty line.
    """
    text = data.decode(_UTF_8, errors="replace")
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    return lines, text.encode(_UTF_8) == data


class CurrentContent:
    """The current content of the endpoints of the edges of one command.

    The content of a node is read once.
    """

    def __init__(self, built: Graph, current: RecordSource) -> None:
        self._built = built
        self._source = current if isinstance(current, ContentSource) else None
        self._entries: dict[str, list[dict[str, object]]] = {}

    def entry(self, local_id: str) -> list[dict[str, object]]:
        """The entry of one end, as the JSON list: one item for each named content hash.

        :implements: SEG-SREQ-392

        The items are in the order of the hash names. ``content`` and
        ``encoding`` are ``None`` when no content is supplied. When the source
        cannot read it, the item also has ``error``, the reason. The list is
        empty for a node that the current stream does not hold.

        :implements: SEG-SREQ-394
        """
        if local_id not in self._entries:
            self._entries[local_id] = self._read(local_id)
        return self._entries[local_id]

    def _read(self, local_id: str) -> list[dict[str, object]]:
        if local_id not in self._built.node_ids():
            return []
        items = []
        for name in sorted(self._built.node(local_id).content_anchors):
            item: dict[str, object] = {"name": name, "content": None, "encoding": None}
            try:
                data = None if self._source is None else self._source.content(local_id, name)
            except (SourceError, OSError) as error:
                data, item["error"] = None, str(error)
            if data is not None:
                item["content"], item["encoding"] = encoded(data)
            items.append(item)
        return items


def text_lines(
    end: str, local_id: str, items: Sequence[Mapping[str, object]], shown: set[Hashable]
) -> list[str]:
    """The lines that the text report prints for one end of an edge that is not affirmed.

    :implements: SEG-SREQ-392
    :implements: SEG-SREQ-393

    ``shown`` holds the endpoints whose content the report has already printed,
    and this function adds to it. The content of such an endpoint is referred
    to. Two endpoints with equal content are two endpoints.
    """
    header = f"  {end}: {local_id}, not affirmed on this link"
    if not items:
        return [header, f"{_INDENT}not in the current sources"]
    if (KEY, local_id) in shown:
        return [header, f"{_INDENT}same content as above"]
    shown.add((KEY, local_id))
    lines = [header]
    for item in items:
        if len(items) > 1:
            lines.append(f"{_INDENT}[{item['name']}]")
        lines.extend(_INDENT + line for line in _item_lines(item))
    return lines


def _item_lines(item: Mapping[str, object]) -> list[str]:
    """The lines of one content, or the reason there are none to show."""
    content = item["content"]
    if "error" in item:
        return [f"not available: {item['error']}"]
    if content is None:
        return ["none supplied"]
    assert isinstance(content, str)
    data = base64.b64decode(content) if item["encoding"] == _BASE64 else content.encode(_UTF_8)
    if not data:
        return ["empty (0 bytes)"]
    lines, exact = plain_lines(data)
    if not exact:
        return [f"{NOT_UTF_8}:", *lines]
    return _field_lines(content) or lines


def _field_lines(text: str) -> list[str]:
    """The fields of a content that is a JSON object, or an empty list for any other one."""
    try:
        value = json.loads(text)
    except (ValueError, RecursionError):
        return []
    if not isinstance(value, dict):
        return []
    first = [name for name in _FIRST_FIELDS if name in value]
    lines = []
    for name in first + [name for name in value if name not in first]:
        lines.extend(_field(name, value[name]))
    return lines


def _field(name: str, value: object) -> list[str]:
    """One field: a short value on its line, a text of several lines below its name."""
    if isinstance(value, str):
        parts = value.splitlines()
        if len(parts) > 1:
            return [f"{name}:", *(f"  {part}" for part in parts)]
        return [f"{name}: {''.join(parts)}"]
    if isinstance(value, list) and not any(isinstance(one, dict | list) for one in value):
        return [f"{name}: {', '.join(_scalar(one) for one in value)}"]
    return [f"{name}: {_scalar(value)}"]


def _scalar(value: object) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


__all__ = ["KEY", "NOT_UTF_8", "CurrentContent", "encoded", "plain_lines", "text_lines"]
