"""Edge builders shared by the Joern normalizers."""

from __future__ import annotations

from derive_spec.index import Edge, Index, Symbol


def add_call_edges(idx: Index, methods: list[Symbol], prefix: str) -> None:
    """``calls`` edges from each method's call sites to the internal methods Joern resolved.

    Dynamic dispatch to several implementations yields one edge per candidate with confidence 1/n;
    Spring wiring (XML beans, qualifiers) later raises the wired candidate and lowers the rest.
    """
    known = {s.id for s in methods}
    abstract = {s.id for s in methods if "ABSTRACT" in s.attrs.get("modifiers", [])}
    for m in methods:
        unit = idx.units.get(m.id, {})
        for call in unit.get("calls", []):
            targets = [f"{prefix}{c}" for c in call.get("callees", [])]
            internal = [t for t in targets if t in known]
            # An interface method plus its implementations: the abstract declaration is not a real target.
            concrete = [t for t in internal if t not in abstract] or internal
            if not concrete:
                continue
            ambiguous = len(concrete) > 1
            for t in concrete:
                idx.edges.append(
                    Edge(
                        src=m.id,
                        dst=t,
                        kind="calls",
                        confidence=round(1.0 / len(concrete), 3),
                        reason=f"dispatch to {len(concrete)} candidates"
                        if ambiguous
                        else call.get("dispatch", ""),
                        file=m.file,
                        line=call.get("line"),
                    )
                )
