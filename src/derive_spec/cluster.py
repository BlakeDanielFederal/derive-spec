"""Louvain clustering over the type-level call graph, as a cross-check on assignment.

Code that clusters apart from its assigned module is a signal to review (the brief's risk list). Hubs —
framework types that talk to everything — are pruned before clustering so the partition is meaningful.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

import networkx as nx

from derive_spec.index import Index

SEED = 42


def type_call_graph(idx: Index) -> nx.Graph:
    type_by_method = {s.id: s.parent for s in idx.symbols if s.id.startswith(("java:method:", "js:method:"))}
    weight: Counter = Counter()
    for e in idx.edges:
        if e.kind != "calls" or e.confidence < 0.5:
            continue
        src_t, dst_t = type_by_method.get(e.src), type_by_method.get(e.dst)
        if src_t and dst_t and src_t != dst_t:
            weight[
                (*sorted((src_t, dst_t), key=lambda x: str(x)),)[0:2]
                if False
                else tuple(sorted((src_t, dst_t)))
            ] += 1
    g = nx.Graph()
    for (a, b), w in weight.items():
        g.add_edge(a, b, weight=w)
    return g


def prune_hubs(g: nx.Graph, top_percent: float = 0.02) -> nx.Graph:
    if not g.nodes:
        return g
    degrees = sorted((d for _, d in g.degree()), reverse=True)
    cutoff = degrees[max(0, int(len(degrees) * top_percent) - 1)] or 1
    out = g.copy()
    for node, deg in list(out.degree()):
        if deg > cutoff:
            out.remove_node(node)
    return out


def communities(idx: Index) -> list[set[str]]:
    g = prune_hubs(type_call_graph(idx))
    if not g.nodes:
        return []
    return [set(c) for c in nx.community.louvain_communities(g, weight="weight", seed=SEED)]


def cross_check(idx: Index, assignment: dict[str, Any]) -> list[dict[str, Any]]:
    """Assignments whose type's community is dominated by another module → flagged for review."""
    comms = communities(idx)
    member_of: dict[str, int] = {}
    for i, comm in enumerate(comms):
        for node in comm:
            member_of[node] = i

    def owner_type(sym_id: str) -> Any:
        sym = idx.symbol(sym_id)
        if sym is None:
            return None
        if sym.id.startswith("java:type:") or sym.kind == "module":
            return sym
        return idx.symbol(sym.parent) if sym.parent else None

    votes: dict[int, Counter] = defaultdict(Counter)
    owners: dict[str, Any] = {}
    for sym_id, a in assignment.items():
        if not a.get("module"):
            continue
        owner = owner_type(sym_id)
        owners[sym_id] = owner
        if owner is not None and owner.id in member_of:
            votes[member_of[owner.id]][a["module"]] += 1

    out: list[dict[str, Any]] = []
    for sym_id, a in sorted(assignment.items()):
        owner = owners.get(sym_id)
        if owner is None or owner.id not in member_of or not a.get("module"):
            continue
        dominant = votes[member_of[owner.id]].most_common(1)
        if dominant and dominant[0][0] != a["module"]:
            out.append(
                {
                    "symbol": sym_id,
                    "module": a["module"],
                    "community_prefers": dominant[0][0],
                    "votes": dict(votes[member_of[owner.id]]),
                }
            )
    return out
