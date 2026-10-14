"""Minimal XML tree with source line spans, built on the stdlib expat parser.

ElementTree drops line numbers; evidence citations need them, so every node keeps ``line`` (start tag) and
``end`` (end tag). Namespaces are split into ``ns`` and ``tag`` (local name) so ``beans:bean`` and ``bean``
compare equal.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from xml.parsers import expat

from derive_spec import textio


@dataclass
class Node:
    tag: str
    ns: str
    attrs: dict[str, str]
    line: int
    end: int = 0
    children: list[Node] = field(default_factory=list)
    text: str = ""
    parent: Node | None = field(default=None, repr=False)

    def iter(self, tag: str | None = None) -> Iterator[Node]:
        if tag is None or self.tag == tag:
            yield self
        for c in self.children:
            yield from c.iter(tag)

    def find(self, tag: str) -> Node | None:
        return next((c for c in self.children if c.tag == tag), None)

    def findtext(self, tag: str, default: str = "") -> str:
        node = self.find(tag)
        return node.text.strip() if node is not None else default

    def get(self, key: str, default: str | None = None) -> str | None:
        """Attribute by local name, ignoring any namespace prefix."""
        if key in self.attrs:
            return self.attrs[key]
        for k, v in self.attrs.items():
            if k.rsplit(" ", 1)[-1] == key:
                return v
        return default


def parse_text(text: str) -> Node:
    parser = expat.ParserCreate(namespace_separator=" ")
    root = Node("#document", "", {}, 1)
    stack = [root]
    texts: list[list[str]] = [[]]

    def start(name: str, attrs: dict[str, str]) -> None:
        ns, _, local = name.rpartition(" ")
        node = Node(local, ns, dict(attrs), parser.CurrentLineNumber, parent=stack[-1])
        stack[-1].children.append(node)
        stack.append(node)
        texts.append([])

    def end(name: str) -> None:
        node = stack.pop()
        node.end = parser.CurrentLineNumber
        node.text = "".join(texts.pop())

    def chars(data: str) -> None:
        texts[-1].append(data)

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = chars
    parser.buffer_text = True
    # Text is already decoded; a declared encoding (often wrong in legacy files) must not re-decode it.
    text = re.sub(r"^(<\?xml[^>]*?)\s+encoding=[\"'][^\"']*[\"']", r"\1", text, count=1)
    parser.Parse(text, True)
    root.end = root.children[0].end if root.children else 1
    return root.children[0] if root.children else root


def parse_file(path: Path) -> Node:
    return parse_text(textio.read_text(path))
