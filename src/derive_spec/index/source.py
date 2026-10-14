"""Light lexical helpers over C-family source text (Java, JS, TS): block and statement extents.

They skip string and char literals and comments, which is enough to find where a declaration ends.
"""

from __future__ import annotations


def _scan(lines: list[str], start_line: int):
    """Yield ``(line_no, char)`` for code characters from ``start_line``, skipping literals and comments."""
    in_block_comment = False
    for no in range(start_line, len(lines) + 1):
        text = lines[no - 1]
        i, quote = 0, None
        while i < len(text):
            ch = text[i]
            nxt = text[i + 1] if i + 1 < len(text) else ""
            if in_block_comment:
                if ch == "*" and nxt == "/":
                    in_block_comment = False
                    i += 1
            elif quote:
                if ch == "\\":
                    i += 1
                elif ch == quote:
                    quote = None
            elif ch == "/" and nxt == "/":
                break
            elif ch == "/" and nxt == "*":
                in_block_comment = True
                i += 1
            elif ch in "\"'`":
                quote = ch
            else:
                yield no, ch
            i += 1


def block_end(lines: list[str], decl_line: int) -> int | None:
    """Line of the ``}`` closing the first ``{`` at or after ``decl_line``; ``None`` if not found.

    Returns ``decl_line`` itself for declarations that end with ``;`` before any ``{`` (abstract methods).
    """
    depth = 0
    opened = False
    for no, ch in _scan(lines, decl_line):
        if ch == ";" and not opened:
            return no
        if ch == "{":
            depth += 1
            opened = True
        elif ch == "}":
            depth -= 1
            if opened and depth == 0:
                return no
    return None


def statement_end(lines: list[str], line: int) -> int | None:
    """Line of the ``;`` ending the statement that starts on ``line`` (ignoring nested braces)."""
    depth = 0
    for no, ch in _scan(lines, line):
        if ch in "({[":
            depth += 1
        elif ch in ")}]":
            depth -= 1
        elif ch == ";" and depth <= 0:
            return no
    return None
