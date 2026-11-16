"""The tree-sitter grammars ds2 can parse decision sites with (D1, D2, D5).

Core grammars are package dependencies; on-demand grammars have a node mapping in
ds2 and one pinned package that ``ds2 sites parsers install`` adds to the
interpreter ds2 runs in. Loading never raises: a grammar that is not installed is
``missing``, one that will not load (an import error, a language ABI the bindings
do not accept) is ``unusable`` (D8), and the caller falls back.
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass
from functools import cache
from importlib import metadata
from pathlib import PurePosixPath
from typing import Any

CORE = "core"
ON_DEMAND = "on-demand"
MISSING = "missing"
UNUSABLE = "unusable"


@dataclass(frozen=True)
class Grammar:
    language: str  # the name sites.json and the payloads use
    suffixes: tuple[str, ...]
    source: str  # core | on-demand
    package: str  # the distribution name on PyPI; the import name is it with underscores
    entry: str = "language"  # the module function returning the language pointer
    pin: str | None = None  # on-demand only: the one version ds2 installs

    @property
    def module(self) -> str:
        return self.package.replace("-", "_")


_TS = "tree-sitter-typescript"
GRAMMARS: tuple[Grammar, ...] = (
    Grammar("java", (".java",), CORE, "tree-sitter-java"),
    Grammar("csharp", (".cs",), CORE, "tree-sitter-c-sharp"),
    Grammar("go", (".go",), CORE, "tree-sitter-go"),
    Grammar("javascript", (".js", ".jsx", ".mjs", ".cjs"), CORE, "tree-sitter-javascript"),
    Grammar("typescript", (".ts", ".mts", ".cts"), CORE, _TS, "language_typescript"),
    Grammar("tsx", (".tsx",), CORE, _TS, "language_tsx"),
    Grammar("ruby", (".rb", ".rake"), CORE, "tree-sitter-ruby"),
    Grammar("c", (".c", ".h"), ON_DEMAND, "tree-sitter-c", pin="0.24.2"),
    Grammar(
        "cpp", (".cc", ".cpp", ".cxx", ".hpp", ".hh", ".hxx"), ON_DEMAND, "tree-sitter-cpp", pin="0.23.4"
    ),
    Grammar("kotlin", (".kt", ".kts"), ON_DEMAND, "tree-sitter-kotlin", pin="1.1.0"),
)
BY_LANGUAGE: dict[str, Grammar] = {grammar.language: grammar for grammar in GRAMMARS}
_BY_SUFFIX: dict[str, Grammar] = {suffix: grammar for grammar in GRAMMARS for suffix in grammar.suffixes}


def grammar_of(rel: str) -> Grammar | None:
    return _BY_SUFFIX.get(PurePosixPath(rel).suffix.lower())


@dataclass(frozen=True)
class Unavailable:
    reason: str  # missing | unusable
    detail: str = ""


def load(language: str) -> Any:
    """The tree-sitter ``Language`` for a grammar, or :class:`Unavailable`. Cached per
    process; :func:`forget` clears it after an install."""
    return _load(language)


@cache
def _load(language: str) -> Any:
    grammar = BY_LANGUAGE[language]
    try:
        import tree_sitter
    except ImportError as exc:
        return Unavailable(UNUSABLE, f"the tree-sitter bindings are not importable: {exc}")
    try:
        module = importlib.import_module(grammar.module)
    except ImportError as exc:
        return Unavailable(MISSING, str(exc))
    except Exception as exc:  # noqa: BLE001 - a broken wheel must not stop the inventory
        return Unavailable(UNUSABLE, f"{type(exc).__name__}: {exc}")
    try:
        built = tree_sitter.Language(getattr(module, grammar.entry)())
        tree_sitter.Parser(built)
    except Exception as exc:  # noqa: BLE001 - ABI mismatch, missing entry point
        return Unavailable(UNUSABLE, f"{type(exc).__name__}: {exc}")
    return built


def forget() -> None:
    _load.cache_clear()
    importlib.invalidate_caches()


def version(grammar: Grammar) -> str | None:
    try:
        return metadata.version(grammar.package)
    except metadata.PackageNotFoundError:
        return None


def parser_for(language: str) -> Any:
    """A fresh parser for a loadable grammar (callers check :func:`load` first)."""
    import tree_sitter

    return tree_sitter.Parser(load(language))
