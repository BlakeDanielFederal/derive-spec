"""Finders for decision sites (D18): Python by syntax tree, other languages by line
patterns, projects by configured patterns.

Deterministic and stdlib-only. A finder returns ``(line, kind)`` pairs; the
caller turns them into sites. Parsed Python is exact; line patterns are an
approximation and say so (``finder: pattern``).
"""

from __future__ import annotations

import ast
import fnmatch
import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import PurePosixPath

ROUTE_NAMES = frozenset({"route", "get", "post", "put", "patch", "delete"})

Found = list[tuple[int, str]]  # (line, kind), in line order


def python_sites(text: str) -> Found | None:
    """Sites from a Python file's syntax tree, or None when it does not parse
    (Python 2, a template with Python-like suffix): the caller falls back to patterns."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return None
    found: Found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.While, ast.IfExp, ast.Assert)):
            found.append((node.lineno, "branch"))
        elif isinstance(node, ast.Match):
            found.extend((case.pattern.lineno, "branch") for case in node.cases)
        elif isinstance(node, ast.Raise):
            found.append((node.lineno, "raise"))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found.extend((line, "route") for line in _route_lines(node.decorator_list))
    return sorted(found)


def _route_lines(decorators: list[ast.expr]) -> Iterable[int]:
    for decorator in decorators:
        if not isinstance(decorator, ast.Call) or not decorator.args:
            continue
        func = decorator.func
        name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
        first = decorator.args[0]
        if name in ROUTE_NAMES and isinstance(first, ast.Constant) and isinstance(first.value, str):
            yield decorator.lineno


@dataclass(frozen=True)
class Language:
    name: str
    branch: re.Pattern[str]
    raise_: re.Pattern[str]
    comment: re.Pattern[str]


def _language(name: str, branch: str, raise_: str, comment: str, flags: int = 0) -> Language:
    return Language(name, re.compile(branch, flags), re.compile(raise_, flags), re.compile(comment))


_C_COMMENT = r"^\s*(//|/\*|\*)"
_C_BRANCH = r"^\s*(\}\s*)?(else\s+)?if\s*\(|^\s*(case\b[^:]*:|switch\s*\(|while\s*\()"
_PYTHON = _language("python", r"^\s*(if|elif|while|assert)\b", r"^\s*raise\b", r"^\s*#")
# fixed-format COBOL: columns 1-6 are a sequence area, column 7 `*` or `/` is a comment
_COBOL = _language(
    "cobol",
    r"^(.{6}[ -])?\s*(ELSE\s+)?(IF|EVALUATE|WHEN)\b",
    r"\b(STOP\s+RUN|ABEND)\b",
    r"^(.{6}[*/]|\s*\*>)",
    re.IGNORECASE,
)
_JAVA = _language("java", _C_BRANCH, r"\bthrow\b", _C_COMMENT)
_GO = _language(
    "go",
    r"^\s*(\}\s*else\s+)?if\s|^\s*(case\b[^:]*:|switch\b)",
    r"\bpanic\(|\berrors\.New\(|\bfmt\.Errorf\(",
    _C_COMMENT,
)

LANGUAGES: dict[str, Language] = {
    ".py": _PYTHON,
    ".cbl": _COBOL,
    ".cob": _COBOL,
    ".cpy": _COBOL,
    ".java": _JAVA,
    ".cs": _language("csharp", _C_BRANCH, r"\bthrow\b", _C_COMMENT),
    ".js": _language("javascript", _C_BRANCH, r"\bthrow\b", _C_COMMENT),
    ".jsx": _language("javascript", _C_BRANCH, r"\bthrow\b", _C_COMMENT),
    ".ts": _language("typescript", _C_BRANCH, r"\bthrow\b", _C_COMMENT),
    ".tsx": _language("typescript", _C_BRANCH, r"\bthrow\b", _C_COMMENT),
    ".go": _GO,
}


def language_of(rel: str) -> Language | None:
    return LANGUAGES.get(PurePosixPath(rel).suffix.lower())


def pattern_sites(text: str, language: Language) -> Found:
    """Sites by matching each line against the language's branch and raise patterns."""
    found: Found = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip() or language.comment.search(line):
            continue
        if language.branch.search(line):
            found.append((number, "branch"))
        if language.raise_.search(line):
            found.append((number, "raise"))
    return found


@dataclass(frozen=True)
class ConfigPattern:
    kind: str
    glob: str
    regex: re.Pattern[str]

    def covers(self, rel: str) -> bool:
        """``**/*.py`` also covers a file at the root; a glob also matches the file name."""
        globs = [self.glob] + ([self.glob[3:]] if self.glob.startswith("**/") else [])
        return any(fnmatch.fnmatch(rel, glob) for glob in globs) or fnmatch.fnmatch(
            PurePosixPath(rel).name, self.glob
        )


def config_sites(rel: str, text: str, patterns: list[ConfigPattern]) -> Found:
    """Sites the project declared: every line of a covered file matching a pattern."""
    mine = [pattern for pattern in patterns if pattern.covers(rel)]
    if not mine:
        return []
    found: Found = []
    for number, line in enumerate(text.splitlines(), start=1):
        found.extend((number, pattern.kind) for pattern in mine if pattern.regex.search(line))
    return found
