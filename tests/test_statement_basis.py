"""Statement basis: computed at submit from the bundle, stored on the ledger entry, and surfaced in the
traceability sidecar, proposal facts, the review queue and metrics."""

import json

from typer.testing import CliRunner

from derive_spec.cli import app
from derive_spec.metrics import compute as compute_metrics
from derive_spec.proposal import facts
from derive_spec.review import review_queue
from derive_spec.store import Ledger
from derive_spec.submit import compute_basis
from derive_spec.workspace import atomic_write_json, read_json

from .conftest import build_bundle, submit_sub
from .test_phase4 import GOOD

CARD = "src/main/java/com/acme/shop/service/impl/CardGateway.java"
CHARGE_ID = "java:method:com.acme.shop.service.impl.CardGateway.charge:java.lang.String(java.lang.String,java.math.BigDecimal)"
PLACE_IMPL = "java:method:com.acme.shop.service.impl.OrderServiceImpl.placeOrder:com.acme.shop.domain.Order(java.lang.String,int)"
CHARGE_EVIDENCE = {
    "file": CARD,
    "start_line": 14,
    "end_line": 14,
    "symbol": "CardGateway#charge",
    "anchors": ['return "card-"'],
}
AMBIGUOUS_EDGE = {
    "src": PLACE_IMPL,
    "dst": CHARGE_ID,
    "file": "src/main/java/com/acme/shop/service/impl/OrderServiceImpl.java",
    "line": 77,
    "confidence": 0.333,
    "candidates": 3,
    "reason": "dispatch to 3 candidates",
}
CHARGE = {
    "draft_key": "k-charge",
    "kind": "integration",
    "title": "Card payment reference",
    "requirement": "The system SHALL record a card payment reference when it places an order.",
    "scenarios": [
        {
            "name": "Order placed",
            "when": "a customer places an order",
            "then": "a card payment reference is kept",
        }
    ],
    "evidence": [CHARGE_EVIDENCE],
}


def _make_charge_ambiguous(ws, bundle_id: str) -> None:
    """Rewrite the stored bundle as if CardGateway#charge were one of three unwired dispatch candidates."""
    path = ws.bundles_dir / f"{bundle_id}.json"
    bundle = read_json(path, None)
    for m in bundle["methods"]:
        if m["id"] == CHARGE_ID:
            m["path_confidence"] = 0.333
            m["inferred_via"] = [AMBIGUOUS_EDGE]
    atomic_write_json(path, bundle)


def _stored(ws, bundle_id: str) -> dict:
    return read_json(ws.bundles_dir / f"{bundle_id}.json", None)


# -- 2.1 compute ----------------------------------------------------------------------------------------


def test_basis_direct_on_certain_path(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    assert compute_basis(bundle, fixture_index, GOOD["evidence"]) == {"value": "direct", "reasons": []}
    # CardGateway#charge is reached through wired dispatch, which counts as certain
    assert compute_basis(bundle, fixture_index, [CHARGE_EVIDENCE])["value"] == "direct"


def test_basis_inferred_lists_the_edge(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    _make_charge_ambiguous(fixture_ws, bundle["bundle_id"])
    basis = compute_basis(_stored(fixture_ws, bundle["bundle_id"]), fixture_index, [CHARGE_EVIDENCE])
    assert basis == {
        "value": "inferred",
        "reasons": [
            {
                "kind": "edge",
                "method": CHARGE_ID,
                "caller": PLACE_IMPL,
                "callee": CHARGE_ID,
                "line": 77,
                "candidates": 3,
                "confidence": 0.333,
            }
        ],
    }


def test_basis_mixed_citations_are_inferred(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    _make_charge_ambiguous(fixture_ws, bundle["bundle_id"])
    evidence = [*GOOD["evidence"], CHARGE_EVIDENCE]
    basis = compute_basis(_stored(fixture_ws, bundle["bundle_id"]), fixture_index, evidence)
    assert basis["value"] == "inferred"
    assert [r["method"] for r in basis["reasons"]] == [CHARGE_ID]  # the 1.0 method adds no reason


def test_basis_unmeasured_for_version_2_bundle(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    old = {k: v for k, v in bundle.items() if k != "unknowns"} | {"version": 2}
    assert compute_basis(old, fixture_index, GOOD["evidence"]) == {"value": "unmeasured", "reasons": []}


def test_basis_inferred_for_expansion_outside_the_call_tree(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    refund = next(
        s for s in fixture_index.symbols if s.id.startswith("java:method:") and "CardGateway.refund" in s.id
    )
    assert refund.id not in {m["id"] for m in bundle["methods"]}
    evidence = [
        {
            "file": refund.file,
            "start_line": refund.start,
            "end_line": refund.end,
            "symbol": "x",
            "anchors": ["x"],
        }
    ]
    assert compute_basis(bundle, fixture_index, evidence) == {
        "value": "inferred",
        "reasons": [{"kind": "expansion", "method": refund.id}],
    }


def test_submit_stores_basis_and_returns_it(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    _make_charge_ambiguous(fixture_ws, bundle["bundle_id"])
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD, CHARGE])
    assert not result["rejected"], result["rejected"]
    assert [(a["id"], a["basis"]) for a in result["accepted"]] == [
        ("ORD-001", "direct"),
        ("ORD-002", "inferred"),
    ]
    entries = Ledger.load(fixture_ws).entries
    assert entries["ORD-001"]["basis"] == {"value": "direct", "reasons": []}
    assert entries["ORD-002"]["basis"]["reasons"][0]["candidates"] == 3


def test_submit_against_version_2_bundle_is_unmeasured(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    path = fixture_ws.bundles_dir / f"{bundle['bundle_id']}.json"
    stored = read_json(path, None)
    del stored["unknowns"]
    stored["version"] = 2
    atomic_write_json(path, stored)
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    assert result["accepted"][0]["basis"] == "unmeasured"
    assert Ledger.load(fixture_ws).entries["ORD-001"]["basis"]["value"] == "unmeasured"


# -- 2.2 revise -----------------------------------------------------------------------------------------


def test_revise_recomputes_basis(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    _make_charge_ambiguous(fixture_ws, bundle["bundle_id"])
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [CHARGE])
    assert Ledger.load(fixture_ws).entries["ORD-001"]["basis"]["value"] == "inferred"

    revised = {**GOOD, "draft_key": "revise:ORD-001"}
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [revised])
    assert not result["rejected"], result["rejected"]
    entry = Ledger.load(fixture_ws).entries["ORD-001"]
    assert entry["basis"] == {"value": "direct", "reasons": []}


# -- 2.3 schema -----------------------------------------------------------------------------------------


def test_drafter_supplied_basis_is_rejected(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [{**GOOD, "basis": "direct"}])
    assert not result["accepted"]
    assert [f["code"] for f in result["findings"]] == ["E_SCHEMA"]
    assert "basis" in result["findings"][0]["message"]
    assert "ORD-001" not in Ledger.load(fixture_ws).entries


# -- 2.4 sidecar and proposal facts ---------------------------------------------------------------------


def _render(ws, src):
    return CliRunner().invoke(app, ["render", "--json", "--source-root", str(src), "--root", str(ws.root)])


def test_sidecar_and_facts_carry_basis(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    _make_charge_ambiguous(fixture_ws, bundle["bundle_id"])
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD, CHARGE])
    rendered = _render(fixture_ws, fixture_source_copy)
    assert rendered.exit_code == 0, rendered.output
    trace = json.loads((fixture_ws.traceability_dir / "order" / "place-order.json").read_text())
    by_id = {r["id"]: r for r in trace["requirements"]}
    assert by_id["ORD-001"]["basis"] == {"value": "direct", "reasons": []}
    assert by_id["ORD-002"]["basis"]["value"] == "inferred"
    assert by_id["ORD-002"]["basis"]["reasons"][0]["line"] == 77

    fct = {s["id"]: s for s in facts(fixture_ws, fixture_index, "order", "place-order")["statements"]}
    assert fct["ORD-001"]["basis"]["value"] == "direct"
    assert fct["ORD-002"]["basis"]["value"] == "inferred"


def _drop_basis(ws) -> None:
    ledger = Ledger.load(ws)
    for entry in ledger.entries.values():
        entry.pop("basis", None)
    ledger.save(ws)


def test_ledger_without_basis_reads_unmeasured(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    _drop_basis(fixture_ws)
    assert _render(fixture_ws, fixture_source_copy).exit_code == 0
    trace = json.loads((fixture_ws.traceability_dir / "order" / "place-order.json").read_text())
    assert trace["requirements"][0]["basis"]["value"] == "unmeasured"
    fct = facts(fixture_ws, fixture_index, "order", "place-order")
    assert fct["statements"][0]["basis"]["value"] == "unmeasured"
    assert review_queue(fixture_ws)[0]["basis"] == "unmeasured"
    assert compute_metrics(fixture_ws)["store"]["statements"]["by_basis"]["unmeasured"] == 1


# -- 2.5 review queue -----------------------------------------------------------------------------------


def test_review_queue_ranks_inferred_ahead_within_a_rank(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    _make_charge_ambiguous(fixture_ws, bundle["bundle_id"])
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD, CHARGE])
    queue = review_queue(fixture_ws)
    assert [(i["id"], i["rank"], i["basis"]) for i in queue] == [
        ("ORD-002", 3, "inferred"),
        ("ORD-001", 3, "direct"),
    ]

    out = CliRunner().invoke(app, ["review", "list", "--root", str(fixture_ws.root)])
    assert out.exit_code == 0, out.output
    lines = out.stdout.splitlines()
    assert lines[0].startswith("ORD-002") and "[inferred]" in lines[0]
    assert "[direct]" in lines[1]


def test_review_queue_keeps_unmeasured_and_direct_in_id_order(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    _make_charge_ambiguous(fixture_ws, bundle["bundle_id"])
    third = {**GOOD, "draft_key": "k-third", "title": "Quantity limit again"}
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD, CHARGE, third])
    ledger = Ledger.load(fixture_ws)
    ledger.entries["ORD-001"].pop("basis")  # written before basis existed: unmeasured
    ledger.save(fixture_ws)
    queue = [(i["id"], i["basis"]) for i in review_queue(fixture_ws)]
    # a re-drafted (direct) ORD-003 does not sink below the older unmeasured ORD-001
    assert queue == [("ORD-002", "inferred"), ("ORD-001", "unmeasured"), ("ORD-003", "direct")]
    ledger.entries["ORD-003"].pop("basis")
    ledger.entries["ORD-001"]["basis"] = {"value": "direct", "reasons": []}
    ledger.save(fixture_ws)
    assert [i["id"] for i in review_queue(fixture_ws)] == ["ORD-002", "ORD-001", "ORD-003"]


# -- 2.6 metrics ----------------------------------------------------------------------------------------


def test_metrics_count_statements_per_basis(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    _make_charge_ambiguous(fixture_ws, bundle["bundle_id"])
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD, CHARGE])
    ledger = Ledger.load(fixture_ws)
    ledger.entries["ORD-003"] = {**ledger.entries["ORD-001"], "id": "ORD-003"}
    ledger.entries["ORD-003"].pop("basis")  # an entry written before basis existed
    ledger.save(fixture_ws)
    out = compute_metrics(fixture_ws)["store"]["statements"]["by_basis"]
    assert out == {"direct": 1, "inferred": 1, "unmeasured": 1}

    text = CliRunner().invoke(app, ["metrics", "--root", str(fixture_ws.root)])
    assert "basis (live statements): direct: 1, inferred: 1, unmeasured: 1" in text.stdout
