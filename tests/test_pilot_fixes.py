"""Pilot-1 follow-ups: compact bundle text, grounding links, expand-with-code, purpose precedence,
W_EVIDENCE_OVERLAP dedup, and submit --dry-run."""

import json

from derive_spec.context import _is_trivial_accessor, _SourceCache, coverage_contains, expand, render_text
from derive_spec.index import Index
from derive_spec.store import Ledger, load_doc

from .conftest import PLACE_ORDER, QTY_EVIDENCE, build_bundle, submit_sub
from .test_phase4 import GOOD


def _rebuild(fixture_ws, fixture_source_copy, budget):
    """The same entry with a different budget is a different bundle (content hash)."""
    from derive_spec.assign import load as load_assign
    from derive_spec.config import load as load_config
    from derive_spec.context import build, save_bundle

    index = Index.load(fixture_ws.index_dir / "index.json")
    bundle = build(
        index,
        fixture_ws,
        fixture_source_copy,
        PLACE_ORDER,
        load_assign(fixture_ws),
        Ledger.load(fixture_ws),
        load_config(fixture_ws.root),
        budget,
    )
    save_bundle(fixture_ws, bundle)
    return bundle


def test_grounding_links_constants_and_covers_them(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    consts = {c["name"]: c for c in bundle["grounding"]["constants"]}
    assert "Limits.MAX_QTY" in consts
    assert consts["Limits.MAX_QTY"]["value"] == "100"
    decl = consts["Limits.MAX_QTY"]
    assert coverage_contains(bundle, decl["file"], decl["start"], decl["end"])
    lines = dict(consts["Limits.MAX_QTY"]["lines"])
    assert "MAX_QTY = 100" in lines[decl["start"]]
    # ...and the drafter may therefore cite the declaration without E_OUT_OF_CONTEXT
    st = {
        **GOOD,
        "draft_key": "k-const",
        "title": "Quantity ceiling value",
        "evidence": [
            QTY_EVIDENCE,
            {
                "file": decl["file"],
                "start_line": decl["start"],
                "end_line": decl["end"],
                "symbol": "Limits.MAX_QTY",
                "anchors": ["MAX_QTY = 100"],
            },
        ],
    }
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [st])
    assert not result["rejected"], result["rejected"]


def test_render_text_compact(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    text = render_text(bundle)
    assert f"# bundle {bundle['bundle_id']}" in text
    assert "assignment: order/place-order" in text
    assert "purpose: Defines how an order is accepted" in text
    assert "OrderServiceImpl#placeOrder" in text
    assert "   64  " in text and "if (qty > Limits.MAX_QTY)" in text  # numbered code
    assert "grounding" in text and "Limits.MAX_QTY" in text
    assert len(text) < len(json.dumps(bundle))


def test_expand_materializes_source(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    index = Index.load(fixture_ws.index_dir / "index.json")
    from derive_spec.config import ProjectConfig

    expanded = expand(
        index,
        fixture_ws,
        fixture_source_copy,
        bundle["bundle_id"],
        symbol="OrderServiceImpl#placeOrder",
        config=ProjectConfig(),
    )
    exp = [e for e in expanded["expansions"] if e.get("symbol") == "OrderServiceImpl#placeOrder"]
    assert exp and dict(exp[0]["lines"])[64].strip().startswith("if (qty > Limits.MAX_QTY)")
    again = expand(
        index,
        fixture_ws,
        fixture_source_copy,
        bundle["bundle_id"],
        symbol="OrderServiceImpl#placeOrder",
        config=ProjectConfig(expand_budget=5),
    )
    assert [e.get("symbol") for e in again["expansions"]].count("OrderServiceImpl#placeOrder") == 1


def test_setter_detected_as_trivial_accessor(fixture_ws, fixture_source_copy):
    src = _SourceCache(fixture_source_copy)
    setter = next(
        s
        for s in Index.load(fixture_ws.index_dir / "index.json").symbols
        if any(n.endswith("#setQuantity") for n in s.names)
    )
    assert _is_trivial_accessor(setter, src)
    place = next(
        s
        for s in Index.load(fixture_ws.index_dir / "index.json").symbols
        if any(n == "OrderServiceImpl#placeOrder" for n in s.names)
    )
    assert not _is_trivial_accessor(place, src)


def test_purpose_map_wins_over_drafter(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    result = submit_sub(
        fixture_ws,
        fixture_source_copy,
        bundle["bundle_id"],
        [GOOD],
        package_purpose="A drafter-invented purpose that must never override the curated map one.",
    )
    assert not result["rejected"]
    accepted = result["accepted"][0]
    assert any(w["code"] == "W_PURPOSE_OVERRIDDEN" for w in accepted["warnings"])
    pkg = load_doc(fixture_ws, "order", "place-order")["packages"][0]
    assert pkg["purpose"] == "Defines how an order is accepted or rejected when a customer places it."


def test_overlap_warning_deduped_with_ranges(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    first = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    sid = first["accepted"][0]["id"]
    # a different bundle (rebuilt with a small budget) that still covers those lines warns, once
    other = _rebuild(fixture_ws, fixture_source_copy, budget=2000)
    assert other["bundle_id"] != bundle["bundle_id"]
    assert coverage_contains(other, QTY_EVIDENCE["file"], 63, 66)
    st = {
        **GOOD,
        "draft_key": "k-overlap",
        "title": "Overlapping rule",
        "evidence": [dict(QTY_EVIDENCE, start_line=63, end_line=66)],
    }
    result = submit_sub(fixture_ws, fixture_source_copy, other["bundle_id"], [st])
    assert not result["rejected"], result["rejected"]
    warnings = [w for a in result["accepted"] for w in a["warnings"] if w["code"] == "W_EVIDENCE_OVERLAP"]
    assert len(warnings) == 1  # one warning per overlapping statement, not per line pair
    assert sid in warnings[0]["message"] and "63-66" in warnings[0]["message"]


def test_overlap_skipped_within_one_bundle(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    st = {
        **GOOD,
        "draft_key": "k-sibling",
        "title": "Sibling rule",
        "evidence": [dict(QTY_EVIDENCE, start_line=63, end_line=66)],
    }
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [st])
    warnings = [w for a in result["accepted"] for w in a["warnings"] if w["code"] == "W_EVIDENCE_OVERLAP"]
    assert warnings == []


def test_dry_run_writes_nothing(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    from derive_spec.archmap import load as load_map
    from derive_spec.config import load as load_config
    from derive_spec.submit import submit

    index = Index.load(fixture_ws.index_dir / "index.json")
    sub = {"bundle_id": bundle["bundle_id"], "statements": [GOOD]}
    result = submit(
        fixture_ws,
        index,
        fixture_source_copy,
        load_map(fixture_ws.arch_map),
        sub,
        load_config(fixture_ws.root),
        dry_run=True,
    )
    assert result["dry_run"] and result["ok"] and result["accepted"][0]["id"] == "ORD-001"
    assert not fixture_ws.statements_file("order", "place-order").exists()
    ledger = Ledger.load(fixture_ws)
    assert ledger.next_seq == {}  # no id burned
    assert ledger.entries[bundle["bundle_id"]]["attempts"] == 0  # no retry budget burned
    # ...and the real submit still lands afterwards
    real = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    assert real["accepted"][0]["id"] == "ORD-001"
    lines = (fixture_ws.state / "log" / "submissions.jsonl").read_text().splitlines()
    assert json.loads(lines[0])["dry_run"] is True and "dry_run" not in json.loads(lines[1])


def test_expand_refuses_ambiguous_overloads_without_spending_budget(fixture_ws, fixture_source_copy):
    """`Class#<init>` used to resolve to the first constructor and burn an expansion on the wrong body."""
    import dataclasses

    import pytest

    from derive_spec.config import ProjectConfig
    from derive_spec.store import Ledger

    bundle = build_bundle(fixture_ws, fixture_source_copy)
    index = Index.load(fixture_ws.index_dir / "index.json")
    original = next(s for s in index.symbols if "OrderServiceImpl#placeOrder" in s.names)
    overload = dataclasses.replace(
        original, id=original.id + "(overload)", start=original.start + 1, end=original.end
    )
    index.symbols.append(overload)
    with pytest.raises(ValueError, match="matches 2 symbols"):
        expand(
            index,
            fixture_ws,
            fixture_source_copy,
            bundle["bundle_id"],
            symbol="OrderServiceImpl#placeOrder",
            config=ProjectConfig(),
        )
    assert Ledger.load(fixture_ws).entries.get(bundle["bundle_id"], {}).get("expands", 0) == 0
    picked = expand(
        index,
        fixture_ws,
        fixture_source_copy,
        bundle["bundle_id"],
        symbol=overload.id,
        config=ProjectConfig(),
    )
    assert any(e["start"] == overload.start for e in picked["expansions"])
