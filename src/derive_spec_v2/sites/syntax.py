"""The tree-sitter finder (D1, D3, D4, D10): branches, raises and routes from a
syntax tree, plus the line ranges the grammar could not read.

Each language is data: the node types that are a ``branch`` or a ``raise``, the
callee names that raise, and its route matchers. A site's line is the 1-based start
line of the node that decides (for a route call, the line of the callee's name).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

from derive_spec_v2.sites.finders import Found
from derive_spec_v2.sites.grammars import parser_for

ROUTE_VERBS = frozenset({"get", "post", "put", "patch", "delete"})
_PATH_SHAPED = re.compile(r"^(/|[A-Z]+ /)")
_QUOTES = "\"'`"


@dataclass(frozen=True)
class Calls:
    """Route calls in one language: which node is a call, how to read it, which names."""

    node: str
    names: frozenset[str]
    guarded: bool = True  # the first argument must be a path-shaped string
    member: bool = True  # the callee must have a receiver (Ruby: must NOT)


@dataclass(frozen=True)
class Mapping:
    branch: frozenset[str]
    raise_: frozenset[str] = frozenset()
    raise_calls: frozenset[str] = frozenset()  # bare callee names: panic, abort, raise
    skip_if_child: dict[str, str] = field(default_factory=dict)  # Go: a range for is no decision
    annotations: dict[str, frozenset[str]] = field(default_factory=dict)  # node type -> route names
    calls: tuple[Calls, ...] = ()
    strings: frozenset[str] = frozenset()  # string literal node types


def _f(*names: str) -> frozenset[str]:
    return frozenset(names)


_C_FAMILY_STRINGS = _f("string", "string_literal", "template_string")
_JS = Mapping(
    branch=_f(
        "if_statement",
        "while_statement",
        "do_statement",
        "for_statement",
        "switch_case",
        "switch_default",
        "ternary_expression",
        "catch_clause",
    ),
    raise_=_f("throw_statement"),
    annotations={"decorator": _f("Get", "Post", "Put", "Patch", "Delete")},
    calls=(Calls("call_expression", ROUTE_VERBS | {"all", "route"}),),
    strings=_C_FAMILY_STRINGS,
)
_C = Mapping(
    branch=_f(
        "if_statement", "while_statement", "do_statement", "for_statement", "case_statement",
        "conditional_expression",
    ),
    raise_calls=_f("abort", "exit"),
)  # fmt: skip
MAPPINGS: dict[str, Mapping] = {
    "java": Mapping(
        branch=_f(
            "if_statement", "while_statement", "do_statement", "for_statement", "switch_label",
            "ternary_expression", "catch_clause",
        ),
        raise_=_f("throw_statement"),
        annotations={
            "marker_annotation": _f(
                "GetMapping", "PostMapping", "PutMapping", "DeleteMapping", "PatchMapping", "RequestMapping",
                "Path",
            ),
            "annotation": _f(
                "GetMapping", "PostMapping", "PutMapping", "DeleteMapping", "PatchMapping", "RequestMapping",
                "Path",
            ),
        },
    ),
    "csharp": Mapping(
        branch=_f(
            "if_statement", "while_statement", "do_statement", "for_statement", "switch_section",
            "switch_expression_arm", "conditional_expression", "catch_clause",
        ),
        raise_=_f("throw_statement", "throw_expression"),
        annotations={"attribute": _f("HttpGet", "HttpPost", "HttpPut", "HttpDelete", "HttpPatch", "Route")},
        calls=(Calls("invocation_expression", _f("MapGet", "MapPost", "MapPut", "MapDelete", "MapPatch")),),
        strings=_f("string_literal", "verbatim_string_literal", "raw_string_literal"),
    ),
    "go": Mapping(
        branch=_f("if_statement", "for_statement", "expression_case", "default_case", "type_case",
                  "communication_case"),
        raise_calls=_f("panic"),
        skip_if_child={"for_statement": "range_clause"},
        calls=(
            Calls(
                "call_expression",
                _f("HandleFunc", "Handle", "GET", "POST", "PUT", "PATCH", "DELETE", "Get", "Post", "Put",
                   "Patch", "Delete"),
            ),
        ),
        strings=_f("interpreted_string_literal", "raw_string_literal"),
    ),
    "javascript": _JS,
    "typescript": _JS,
    "tsx": _JS,
    "ruby": Mapping(
        branch=_f(
            "if", "unless", "elsif", "if_modifier", "unless_modifier", "while", "until", "while_modifier",
            "until_modifier", "conditional", "when", "in_clause", "rescue", "rescue_modifier",
        ),
        raise_calls=_f("raise", "fail"),
        calls=(
            Calls("call", ROUTE_VERBS | {"match"}, member=False),
            Calls("call", _f("resources", "resource", "root"), guarded=False, member=False),
        ),
        strings=_f("string"),
    ),
    "c": _C,
    "cpp": Mapping(
        branch=_C.branch | {"catch_clause"},
        raise_=_f("throw_statement", "throw_expression"),
        raise_calls=_C.raise_calls,
    ),
    "kotlin": Mapping(
        branch=_f("if_expression", "when_entry", "while_statement", "do_while_statement", "catch_block"),
        raise_=_f("throw_expression"),
    ),
}  # fmt: skip


def is_rails_routes(rel: str) -> bool:
    """``config/routes.rb`` or a ``.rb`` file under ``config/routes/`` (at any depth of
    the legacy tree, so an engine's own routes count)."""
    parts = PurePosixPath(rel).parts
    for index in range(len(parts) - 1):
        if parts[index] != "config":
            continue
        rest = parts[index + 1 :]
        if rest == ("routes.rb",) or (len(rest) >= 2 and rest[0] == "routes" and rest[-1].endswith(".rb")):
            return True
    return False


@dataclass
class Parsed:
    found: Found
    unparsed: list[tuple[int, int]]  # merged 1-based line ranges inside ERROR or missing nodes
    lines: int

    @property
    def unparsed_lines(self) -> int:
        return sum(last - first + 1 for first, last in self.unparsed)

    @property
    def fell_back(self) -> bool:
        """More than half the file's lines could not be read: treat it as not parsing (D4)."""
        return self.unparsed_lines * 2 > self.lines


def syntax_sites(rel: str, text: str, language: str) -> Parsed:
    mapping = MAPPINGS[language]
    tree = parser_for(language).parse(text.encode("utf-8"))
    rails_routes = language == "ruby" and is_rails_routes(rel)
    found: Found = []
    spans: list[tuple[int, int]] = []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        stack.extend(reversed(node.children))
        if node.is_error or node.is_missing:
            spans.append((node.start_point[0] + 1, node.end_point[0] + 1))
        if not node.is_named:
            continue
        kind = node.type
        line = node.start_point[0] + 1
        if kind in mapping.branch and not _skipped(node, mapping):
            found.append((line, "branch"))
        if kind in mapping.raise_:
            found.append((line, "raise"))
        if mapping.raise_calls and _raises(node, language, mapping):
            found.append((line, "raise"))
        if kind in mapping.annotations and _annotation_name(node) in mapping.annotations[kind]:
            found.append((line, "route"))
        for calls in mapping.calls:
            if kind == calls.node and (
                route_line := _route_call(node, language, calls, mapping, rails_routes)
            ):
                found.append((route_line, "route"))
    lines = max(len(text.splitlines()), 1)
    return Parsed(found=sorted(found), unparsed=_merge(spans, lines), lines=lines)


def _skipped(node: Any, mapping: Mapping) -> bool:
    child_type = mapping.skip_if_child.get(node.type)
    return child_type is not None and any(child.type == child_type for child in node.named_children)


def _merge(spans: list[tuple[int, int]], lines: int) -> list[tuple[int, int]]:
    merged: list[tuple[int, int]] = []
    for first, last in sorted((max(a, 1), min(b, lines)) for a, b in spans):
        if merged and first <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], last))
        else:
            merged.append((first, last))
    return merged


def _text(node: Any) -> str:
    return node.text.decode("utf-8", errors="replace") if node is not None else ""


def _last_segment(name: str) -> str:
    return re.split(r"[.:]", name)[-1]


def _annotation_name(node: Any) -> str:
    """The name of a Java annotation, a C# attribute or a JS/TS decorator."""
    if node.type == "decorator":
        target = node.named_children[0] if node.named_children else None
        if target is not None and target.type == "call_expression":
            target = target.child_by_field_name("function")
        name = _last_segment(_text(target))
    else:
        name = _last_segment(_text(node.child_by_field_name("name")))
    return name.removesuffix("Attribute") if node.type == "attribute" else name


def _callee(node: Any, language: str) -> tuple[str, Any, bool]:
    """(name, name node, has receiver) of a call node."""
    if language == "ruby":
        method = node.child_by_field_name("method")
        return _text(method), method, node.child_by_field_name("receiver") is not None
    function = node.child_by_field_name("function")
    if function is None:
        return "", None, False
    if function.type in ("member_expression", "selector_expression", "member_access_expression"):
        name = (
            function.child_by_field_name("property")
            or function.child_by_field_name("field")
            or function.child_by_field_name("name")
        )
        return _text(name), name, True
    if function.type == "identifier":
        return _text(function), function, False
    return "", None, False


def _first_argument(node: Any) -> Any:
    arguments = node.child_by_field_name("arguments")
    if arguments is None:
        return None
    first = arguments.named_children[0] if arguments.named_children else None
    if first is not None and first.type == "argument":  # C#
        first = first.named_children[0] if first.named_children else None
    return first


def _path_shaped(node: Any, mapping: Mapping) -> bool:
    if node is None or node.type not in mapping.strings:
        return False
    literal = _text(node).lstrip("@$").strip(_QUOTES)
    return bool(_PATH_SHAPED.match(literal))


def _route_call(node: Any, language: str, calls: Calls, mapping: Mapping, rails_routes: bool) -> int | None:
    name, name_node, has_receiver = _callee(node, language)
    if name not in calls.names or has_receiver != calls.member:
        return None
    unguarded = not calls.guarded or rails_routes
    if not unguarded and not _path_shaped(_first_argument(node), mapping):
        return None
    if rails_routes and _first_argument(node) is None:
        return None
    return name_node.start_point[0] + 1


_RUBY_NOT_A_CALL = frozenset({"method", "singleton_method", "alias", "method_parameters", "parameters"})


def _raises(node: Any, language: str, mapping: Mapping) -> bool:
    """A bare call to a raising function: Go ``panic``, C ``abort``/``exit``, Ruby
    ``raise``/``fail`` with no receiver (with arguments a ``call``, alone an identifier)."""
    if language == "ruby":
        if node.type != "identifier" or _text(node) not in mapping.raise_calls:
            return False
        parent = node.parent
        if parent is None or parent.type in _RUBY_NOT_A_CALL:
            return False
        if parent.type == "call":
            return (
                parent.child_by_field_name("method") == node
                and parent.child_by_field_name("receiver") is None
            )
        return True
    if node.type != "call_expression":
        return False
    name, _node, has_receiver = _callee(node, language)
    return not has_receiver and name in mapping.raise_calls
