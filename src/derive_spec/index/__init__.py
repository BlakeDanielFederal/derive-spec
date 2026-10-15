"""Unified, multi-layer code index.

Joern exports (Java, JS/TS) and the Python extractors (Spring XML, Thymeleaf, PL/SQL, Kettle, Jasper,
properties) all normalize into this one structure. Symbol ids are readable and stable across re-parses;
Joern node ids only appear inside ``units`` flows and are paired with ``cpg_id``.

Evidence ``symbol`` grammar (see ``Symbol.names``):
- Java/JS: ``method`` (unique in file), ``Class#method``, ``Class#<init>``, ``Class.FIELD``, ``Class``
- Spring XML: ``bean:<id>``, ``job:<id>``, ``step:<id>``, ``intercept-url:<pattern>``, ``scheduled:<ref>.<method>``
- Thymeleaf: ``view:<name>``, ``view:<name>#<element-id>``
- PL/SQL: ``procedure:<NAME>``, ``function:<NAME>``, ``trigger:<NAME>``, ``table:<NAME>``
- Kettle: ``ktr:<name>``, ``ktr:<name>/<step>``, ``kjb:<name>``, ``kjb:<name>/<entry>``
- properties: ``prop:<key>``; Jasper: ``report:<name>``
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

INDEX_VERSION = 1


@dataclass
class Symbol:
    id: str
    file: str
    lang: str  # java | js | xml | view | sql | ktr | kjb | properties | jrxml
    kind: str
    name: str
    start: int
    end: int
    names: list[str] = field(default_factory=list)  # accepted spellings for evidence.symbol
    parent: str | None = None
    attrs: dict[str, Any] = field(default_factory=dict)

    def contains(self, start: int, end: int) -> bool:
        return self.start <= start and end <= self.end


@dataclass
class EntryPoint:
    id: str
    kind: str  # http | scheduled | batch_job | message | event | workflow | etl_job | db_unit | report
    symbol: str
    attrs: dict[str, Any] = field(default_factory=dict)


@dataclass
class Edge:
    src: str
    dst: str
    kind: str
    confidence: float = 1.0
    reason: str = ""
    file: str | None = None
    line: int | None = None


@dataclass
class Index:
    version: int = INDEX_VERSION
    cpg_id: str | None = None
    meta: dict[str, Any] = field(default_factory=dict)
    files: dict[str, dict[str, Any]] = field(default_factory=dict)
    symbols: list[Symbol] = field(default_factory=list)
    entrypoints: list[EntryPoint] = field(default_factory=list)
    edges: list[Edge] = field(default_factory=list)
    units: dict[str, dict[str, Any]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self._reindex()

    # -- lookups ---------------------------------------------------------------------------------
    def _reindex(self) -> None:
        self._by_id = {s.id: s for s in self.symbols}
        self._by_file: dict[str, list[Symbol]] = defaultdict(list)
        for s in self.symbols:
            self._by_file[s.file].append(s)

    def add(self, other: Index) -> None:
        """Merge another partial index (one layer) into this one.

        Rows dedupe: legacy repos repeat the same DDL/units across many files (the pilot index had 6,685
        duplicate symbol rows, e.g. one Spring Batch table defined in 52 .sql DDL dumps), which corrupts
        id lookups and duplicates entry points. Symbols dedupe by (id, file, start, end), entry points by
        id, edges by (kind, src, dst, file, line).
        """
        self.files.update(other.files)
        seen_sym = {(s.id, s.file, s.start, s.end) for s in self.symbols}
        for s in other.symbols:
            key = (s.id, s.file, s.start, s.end)
            if key not in seen_sym:
                seen_sym.add(key)
                self.symbols.append(s)
        seen_ep = {e.id for e in self.entrypoints}
        for e in other.entrypoints:
            if e.id not in seen_ep:
                seen_ep.add(e.id)
                self.entrypoints.append(e)
        seen_edge = {(e.kind, e.src, e.dst, e.file, e.line) for e in self.edges}
        for e in other.edges:
            key = (e.kind, e.src, e.dst, e.file, e.line)
            if key not in seen_edge:
                seen_edge.add(key)
                self.edges.append(e)
        self.units.update(other.units)
        self._reindex()

    def symbol(self, symbol_id: str) -> Symbol | None:
        return self._by_id.get(symbol_id)

    def symbols_in(self, file: str) -> list[Symbol]:
        return self._by_file.get(file, [])

    def resolve(self, file: str, name: str) -> list[Symbol]:
        """Symbols in ``file`` that accept the evidence spelling ``name``."""
        want = name.strip()
        found = [s for s in self.symbols_in(file) if want in s.names]
        if not found and ":" in want:  # SQL names are case-insensitive
            low = want.lower()
            found = [s for s in self.symbols_in(file) if any(n.lower() == low for n in s.names)]
        return found

    def innermost(self, file: str, start: int, end: int, kinds: set[str] | None = None) -> Symbol | None:
        """Smallest symbol in ``file`` containing the range, optionally restricted to ``kinds``."""
        candidates = [
            s for s in self.symbols_in(file) if s.contains(start, end) and (kinds is None or s.kind in kinds)
        ]
        return min(candidates, key=lambda s: (s.end - s.start, s.start), default=None)

    # -- persistence ----------------------------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "cpg_id": self.cpg_id,
            "meta": self.meta,
            "files": dict(sorted(self.files.items())),
            "symbols": [asdict(s) for s in sorted(self.symbols, key=lambda s: (s.file, s.start, s.id))],
            "entrypoints": [asdict(e) for e in sorted(self.entrypoints, key=lambda e: e.id)],
            "edges": [
                asdict(e) for e in sorted(self.edges, key=lambda e: (e.kind, e.src, e.dst, e.line or 0))
            ],
            "units": dict(sorted(self.units.items())),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Index:
        return cls(
            version=data.get("version", INDEX_VERSION),
            cpg_id=data.get("cpg_id"),
            meta=data.get("meta", {}),
            files=data.get("files", {}),
            symbols=[Symbol(**s) for s in data.get("symbols", [])],
            entrypoints=[EntryPoint(**e) for e in data.get("entrypoints", [])],
            edges=[Edge(**e) for e in data.get("edges", [])],
            units=data.get("units", {}),
        )

    def save(self, path: Path) -> None:
        from derive_spec.workspace import atomic_write_json

        atomic_write_json(path, self.to_dict())

    @classmethod
    def load(cls, path: Path) -> Index:
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))
