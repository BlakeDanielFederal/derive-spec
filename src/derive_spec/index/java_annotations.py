"""Parse Java annotation source text (as exported by Joern) into arguments.

Handles the forms seen in Spring 4/5 code: positional values, ``key = value`` pairs, string literals,
``{a, b}`` arrays, constants such as ``RequestMethod.POST``, and string concatenation of literals.
"""

from __future__ import annotations

import re

_STRING = re.compile(r'"((?:[^"\\]|\\.)*)"')
_ROLE_CALL = re.compile(r"\b(hasRole|hasAnyRole|hasAuthority|hasAnyAuthority)\s*\(([^)]*)\)")
_QUOTED = re.compile(r"'([^']*)'|\"([^\"]*)\"")


def _split_top(text: str, sep: str = ",") -> list[str]:
    """Split on ``sep`` outside quotes, parentheses and braces."""
    parts, depth, buf, quote = [], 0, [], None
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and i + 1 < len(text):
                buf.append(text[i + 1])
                i += 1
            elif ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch in "({[":
            depth += 1
            buf.append(ch)
        elif ch in ")}]":
            depth -= 1
            buf.append(ch)
        elif ch == sep and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
        i += 1
    if "".join(buf).strip():
        parts.append("".join(buf).strip())
    return parts


def _values(expr: str) -> list[str]:
    """Expand one argument expression into string values."""
    expr = expr.strip()
    if expr.startswith("{") and expr.endswith("}"):
        return [v for item in _split_top(expr[1:-1]) for v in _values(item)]
    strings = _STRING.findall(expr)
    if strings and all(p.strip().startswith('"') for p in _split_top(expr, "+")):
        return ["".join(bytes(s, "utf-8").decode("unicode_escape") for s in strings)]
    return [expr]


def parse(code: str) -> tuple[str, dict[str, list[str]]]:
    """``@RequestMapping(value = "/x.do", method = RequestMethod.POST)`` -> ``("RequestMapping", {...})``."""
    code = code.strip()
    m = re.match(r"@\s*([\w.]+)\s*(?:\((.*)\))?\s*$", code, re.S)
    if not m:
        return "", {}
    name = m.group(1).rsplit(".", 1)[-1]
    body = (m.group(2) or "").strip()
    args: dict[str, list[str]] = {}
    if not body:
        return name, args
    for part in _split_top(body):
        kv = re.match(r"^(\w+)\s*=\s*(.*)$", part, re.S)
        if kv and not part.lstrip().startswith(('"', "{")):
            args.setdefault(kv.group(1), []).extend(_values(kv.group(2)))
        else:
            args.setdefault("value", []).extend(_values(part))
    return name, args


def mapping_paths(args: dict[str, list[str]]) -> list[str]:
    return args.get("value") or args.get("path") or []


def http_methods(name: str, args: dict[str, list[str]]) -> list[str]:
    fixed = {"GetMapping": "GET", "PostMapping": "POST", "PutMapping": "PUT", "DeleteMapping": "DELETE"}
    if name in fixed:
        return [fixed[name]]
    if name == "PatchMapping":
        return ["PATCH"]
    return sorted({m.rsplit(".", 1)[-1].upper() for m in args.get("method", [])})


def roles(expression: str) -> list[str]:
    """Roles and authorities named in a Spring Security SpEL expression."""
    found: list[str] = []
    for _, inner in _ROLE_CALL.findall(expression):
        for q1, q2 in _QUOTED.findall(inner):
            found.append(q1 or q2)
    return found


def property_key(value_expr: str) -> str | None:
    """``${shop.discount.threshold}`` or ``${key:default}`` -> ``shop.discount.threshold``."""
    m = re.search(r"\$\{([^}:]+)(?::[^}]*)?\}", value_expr)
    return m.group(1) if m else None
