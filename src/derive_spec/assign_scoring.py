"""Automatic assignment scoring: where an entry point, class or bundle of code belongs.

Per candidate (module, feature package), four signals combine into a score in [0, 1]:
- **name/domain** (BM25-lite over tokenized class/file names + entry path vs module domain + fp name)
- **call-graph affinity** (share of an internal class's called/caller classes already assigned to that module)
- **entities/tables** (JPA tables the code touches vs. fp name/domain keywords)
- **target similarity** (class-name overlap with classes already living in that feature package in the
  target repo — the strongest signal when the target already implements the feature)

Status: ``auto`` when the top score leads by a margin and clears the floor; ``propose-new`` when some module
fits but no feature package does; ``needs-review`` otherwise. Nothing is assigned without `assign apply`.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from derive_spec.archmap import ArchMap
from derive_spec.index import Index

NAME_WEIGHT = 0.45
AFFINITY_WEIGHT = 0.30
TABLES_WEIGHT = 0.15
TARGET_WEIGHT = 0.10
# Calibrated on the ncr-dev pilot (830 unassigned entries): top scores median 0.14, p90 0.28; margins
# median 0.009, p90 0.10. `auto` additionally requires the feature-package name to literally hit the query
# (a domain-text-only match like db_unit:GET_YEAR → reportmanagement/exposure must stay human-reviewed).
AUTO_MARGIN = 0.10
AUTO_FLOOR = 0.30

_TOKEN = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z][a-z0-9]*|[a-z0-9]+")


def tokens(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN.findall(text)]


def _doc_terms(text: str) -> list[str]:
    return tokens(text)


class CorpusIndex:
    """Tiny BM25 over domain texts (module/fp documents)."""

    def __init__(self, docs: dict[str, list[str]]):
        self.docs = docs
        self.counts = {k: Counter(v) for k, v in docs.items()}
        avg = sum(len(v) for v in docs.values()) / max(1, len(docs))
        self.avgdl = avg or 1
        # idf over corpus terms
        df: dict[str, int] = defaultdict(int)
        for _k, c in self.counts.items():
            for term in c:
                df[term] += 1
        self.idf = {t: math.log((len(docs) - df[t] + 0.5) / (df[t] + 0.5) + 1.0) for t in df}

    def score(self, key: str, query: list[str]) -> float:
        k1, b = 1.2, 0.75
        c = self.counts[key]
        dl = sum(c.values())
        total = 0.0
        for term in set(query):
            tf = c.get(term, 0)
            if tf:
                total += self.idf.get(term, 0.1) * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * dl / self.avgdl))
        return total


@dataclass
class Suggestion:
    symbol: str
    display: str
    scores: dict[str, float] = field(default_factory=dict)
    status: str = "needs-review"
    top: str | None = None
    rationale: dict[str, float] = field(default_factory=dict)

    def as_json(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "display": self.display,
            "status": self.status,
            "top": self.top,
            "scores": dict(sorted(self.scores.items(), key=lambda kv: -kv[1])),
            "rationale": self.rationale,
        }


def target_package_classes(target_java: Path) -> dict[str, set[str]]:
    """feature package path (module/fp) → class names under it (from the target repo)."""
    out: dict[str, set[str]] = defaultdict(set)
    if not target_java.is_dir():
        return out
    for java in target_java.rglob("*.java"):
        if java.stem == "package-info":
            continue
        rel = java.relative_to(target_java)
        dirs = rel.parts[:-1]
        if len(dirs) < 2:
            continue
        fp = "/".join(dirs[-2:])
        out[fp].add(java.stem)
    return out


def suggest(
    idx: Index,
    archmap: ArchMap,
    assignment: dict[str, Any],
    target_root: Path | None = None,
    only: list[str] | None = None,
) -> list[Suggestion]:
    """Suggest placements for every unassigned entry point."""
    candidates: list[str] = []
    docs: dict[str, list[str]] = {}
    for module in archmap.modules.values():
        for fp in module.feature_packages.values():
            if fp.proposed and not fp.approved_by:
                continue  # unapproved proposals cannot receive placements (E_PLACEMENT)
            key = fp.key
            candidates.append(key)
            docs[key] = _doc_terms(f"{module.domain} {fp.name.replace('-', ' ')} " + (fp.purpose or ""))
    corpus = CorpusIndex(docs)
    target_classes = (
        target_package_classes((target_root or Path(".")) / "src/main/java") if target_root else {}
    )

    assigned_by_module: dict[str, set[str]] = defaultdict(set)
    for sym_id, a in assignment.items():
        if a.get("status") in {"manual", "auto"} and a.get("feature_package"):
            assigned_by_module[f"{a['module']}/{a['feature_package']}"].add(sym_id)

    type_calls: dict[str, set[str]] = defaultdict(set)  # type -> called types (internal)
    type_by_method = {s.id: s.parent for s in idx.symbols if s.id.startswith("java:method:")}
    for e in idx.edges:
        if e.kind != "calls" or e.confidence < 0.5:
            continue
        s_t, d_t = type_by_method.get(e.src), type_by_method.get(e.dst)
        if s_t and d_t and s_t != d_t:
            type_calls[s_t].add(d_t)
            type_calls[d_t].add(s_t)

    # Precomputed once: per-file tables touched and per-type member names (both used per entry point).
    tables_by_file: dict[str, set[str]] = defaultdict(set)
    children: dict[str, set[str]] = defaultdict(set)
    for s in idx.symbols:
        if s.lang == "java" and s.attrs.get("table"):
            tables_by_file[s.file].add(str(s.attrs["table"]).lower())
        elif s.lang == "sql" and s.kind == "table":
            tables_by_file[s.file].add(s.name.lower())
        if s.parent:
            children[s.parent].add(s.name)
    fp_tokens = {key: set(tokens(key.partition("/")[2].replace("-", " "))) for key in candidates}

    out: list[Suggestion] = []
    seen_eps: set[str] = set()  # legacy repos repeat one unit across files (older indexes pre-date dedupe)
    for ep in idx.entrypoints:
        if ep.id in assignment or ep.id in seen_eps:
            continue
        seen_eps.add(ep.id)
        sym = idx.symbol(ep.symbol)
        if sym is None:
            continue
        owner_type = idx.symbol(sym.parent) if sym.parent else sym
        text = f"{sym.name} {owner_type.name if owner_type else ''} {' '.join(ep.attrs.get('paths', []))} {' '.join(ep.attrs.get('events', []))}"
        query = (
            tokens(text)
            + tokens(str(ep.attrs.get("event_type") or ""))
            + tokens(" ".join(ep.attrs.get("trigger", {}).get("cron", [])))
        )
        if ep.kind == "batch_job":
            query += tokens(ep.id.replace("batch_job:", ""))
        sug = Suggestion(symbol=ep.id, display=f"{ep.kind}:{sym.name}")
        neighbors = type_calls.get(owner_type.id if owner_type else sym.id, set())
        files = {sym.file, *([owner_type.file] if owner_type else [])}
        tables = set().union(*(tables_by_file.get(f, set()) for f in files))
        member_names = children.get(owner_type.id, set()) if owner_type else set()

        scores: dict[str, float] = {}
        why: dict[str, float] = {}
        for key in candidates:
            name_score = corpus.score(key, query) / 8.0  # rough normalization
            affinity = 0.0
            if neighbors:
                hits = sum(1 for n in neighbors if n in assigned_by_module.get(key, set()))
                affinity = hits / len(neighbors)
            table_score = _table_score(tables, fp_tokens[key])
            tgt = _target_score(target_classes, key, member_names)
            total = (
                NAME_WEIGHT * min(name_score, 1.0)
                + AFFINITY_WEIGHT * affinity
                + TABLES_WEIGHT * table_score
                + TARGET_WEIGHT * tgt
            )
            scores[key] = round(total, 4)
            why[key] = round(min(name_score, 1.0), 3)
        ranked = sorted(scores.items(), key=lambda kv: -kv[1])
        top, second = ranked[0], ranked[1] if len(ranked) > 1 else ("", 0.0)
        fp_name_hit = bool(fp_tokens.get(top[0], set()) & set(query))
        if top[1] >= AUTO_FLOOR and top[1] - second[1] >= AUTO_MARGIN and fp_name_hit:
            sug.status = "auto"
            sug.top = top[0]
        elif top[1] < AUTO_FLOOR and second[1] < AUTO_FLOOR:
            # module fits but no fp? look at module-level docs
            sug.status = "needs-review"
            sug.top = top[0] if top[1] > 0 else None
        else:
            sug.status = "needs-review"
            sug.top = top[0]
        sug.scores = scores
        sug.rationale = why
        out.append(sug)
    if only:
        out = [s for s in out if s.symbol in only]
    return out


def _table_score(tables: set[str], fp_tokens: set[str]) -> float:
    """Do the tables the code's files touch share tokens with the feature package name?"""
    if not fp_tokens:
        return 0.0
    hits = sum(1 for t in tables if any(tok in t for tok in fp_tokens))
    return hits / max(1, len(fp_tokens))


def _target_score(target_classes: dict[str, set[str]], key: str, names: set[str]) -> float:
    if not names or key not in target_classes:
        return 0.0
    theirs = {n.lower() for n in target_classes[key]}
    ours = {n.lower() for n in names}
    return len(theirs & ours) / max(1, len(ours | theirs))
