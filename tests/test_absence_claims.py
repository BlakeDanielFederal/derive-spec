"""Absence claims: the draft-only ``absence`` flag, W_ABSENCE_UNPROVEN over the bundle's unknowns below the
cited code, and W_ABSENCE_UNDECLARED for prohibition wording without the flag."""

import json

from typer.testing import CliRunner

from derive_spec.cli import app
from derive_spec.store import Ledger, load_doc
from derive_spec.submit import absence_findings
from derive_spec.workspace import atomic_write_json, read_json

from .conftest import build_bundle, submit_sub
from .test_phase4 import GOOD
from .test_statement_basis import CHARGE_EVIDENCE

IMPL = "java:method:com.acme.shop.service.impl.OrderServiceImpl.placeOrder:com.acme.shop.domain.Order(java.lang.String,int)"
CONTROLLER = (
    "java:method:com.acme.shop.controller.OrderController.placeOrder:java.lang.Object(java.lang.String,int)"
)
SET_TOTAL = "java:method:com.acme.shop.domain.Order.setTotal:void(java.math.BigDecimal)"
CHARGE = "java:method:com.acme.shop.service.impl.CardGateway.charge:java.lang.String(java.lang.String,java.math.BigDecimal)"

NEVER = {
    **GOOD,
    "draft_key": "k-never",
    "title": "No oversized orders",
    "requirement": 'The system SHALL NOT accept an order with quantity above 100, and replies "too many".',
    "absence": True,
}


def _omitted(at: str, name: str, target: str) -> dict:
    return {
        "kind": "omitted_edge",
        "at": at,
        "name": name,
        "depth": 1,
        "file": "src/main/java/com/acme/shop/service/impl/OrderServiceImpl.java",
        "line": 80,
        "target": f"java:method:demo.{target}:void()",
        "target_name": target,
        "candidates": 2,
        "confidence": 0.05,
        "reason": "conditional implementation",
    }


def _with_unknowns(ws, bundle_id: str, unknowns: list[dict]) -> dict:
    path = ws.bundles_dir / f"{bundle_id}.json"
    bundle = read_json(path, None)
    bundle["unknowns"] = unknowns
    atomic_write_json(path, bundle)
    return bundle


def _codes(findings) -> list[str]:
    return [f.code for f in findings]


# -- 3.1 schema -----------------------------------------------------------------------------------------


def test_absence_is_not_stored_in_the_statement(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [NEVER])
    assert not result["rejected"], result["rejected"]
    stored = load_doc(fixture_ws, "order", "place-order")["statements"][0]
    assert "absence" not in stored and "draft_key" not in stored


# -- 3.2 W_ABSENCE_UNPROVEN -----------------------------------------------------------------------------


def test_unknown_at_a_descendant_is_named(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    bundle["unknowns"] = [
        _omitted(CHARGE, "CardGateway#charge", "AuditSink#write"),
        _omitted(CHARGE, "CardGateway#charge", "MailSink#write"),
    ]
    findings = absence_findings(bundle, fixture_index, NEVER, "ORD-001")
    assert _codes(findings) == ["W_ABSENCE_UNPROVEN"]
    assert "AuditSink#write" in findings[0].message and "MailSink#write" in findings[0].message


def test_unknown_at_the_cited_method_is_named(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    bundle["unknowns"] = [{"kind": "stubbed_method", "at": IMPL, "name": "OrderServiceImpl#placeOrder",
                           "depth": 1, "file": "x", "start": 1, "end": 2, "reason": "trimmed"}]  # fmt: skip
    findings = absence_findings(bundle, fixture_index, NEVER, "ORD-001")
    assert _codes(findings) == ["W_ABSENCE_UNPROVEN"]
    assert "OrderServiceImpl#placeOrder (trimmed)" in findings[0].message


def test_unknown_at_an_ancestor_or_sibling_is_ignored(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    bundle["unknowns"] = [_omitted(CONTROLLER, "OrderController#placeOrder", "Audit#log")]  # caller of IMPL
    assert absence_findings(bundle, fixture_index, NEVER, "ORD-001") == []

    # cite CardGateway#charge: its caller (IMPL) and a sibling callee of IMPL (Order#setTotal) are not below it
    charge_only = {**NEVER, "evidence": [CHARGE_EVIDENCE]}
    bundle["unknowns"] = [
        _omitted(IMPL, "OrderServiceImpl#placeOrder", "Audit#log"),
        _omitted(SET_TOTAL, "Order#setTotal", "Cache#put"),
    ]
    assert absence_findings(bundle, fixture_index, charge_only, "ORD-001") == []


def test_fully_shown_path_has_no_warning(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    assert bundle["unknowns"] == []
    assert absence_findings(bundle, fixture_index, NEVER, "ORD-001") == []


# -- 3.3 W_ABSENCE_UNDECLARED ---------------------------------------------------------------------------


def test_prohibition_without_the_flag_warns(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    unset = {k: v for k, v in NEVER.items() if k != "absence"}
    findings = absence_findings(bundle, fixture_index, unset, "ORD-001")
    assert _codes(findings) == ["W_ABSENCE_UNDECLARED"]
    assert "absence: true" in findings[0].message
    must = {**unset, "requirement": "The system MUST NOT resend a confirmed notice to the customer."}
    assert _codes(absence_findings(bundle, fixture_index, must, "ORD-001")) == ["W_ABSENCE_UNDECLARED"]


def test_prohibition_with_the_flag_is_quiet(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    assert absence_findings(bundle, fixture_index, NEVER, "ORD-001") == []


def test_ordinary_requirement_is_quiet(fixture_ws, fixture_source_copy, fixture_index):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    assert absence_findings(bundle, fixture_index, GOOD, "ORD-001") == []
    lower = {**GOOD, "requirement": "The system SHALL reject orders that shall not ship, with a message."}
    assert absence_findings(bundle, fixture_index, lower, "ORD-001") == []  # the match is case-sensitive


# -- 3.4 CLI: advisory on dry run and real submit ---------------------------------------------------------


def _submit_cli(ws, src, payload: dict, *flags: str):
    return CliRunner().invoke(
        app,
        ["submit", "--stdin", "--json", *flags, "--root", str(ws.root), "--source-root", str(src)],
        input=json.dumps(payload),
    )


def test_absence_warnings_are_advisory_in_dry_run_and_stored_on_submit(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    _with_unknowns(
        fixture_ws, bundle["bundle_id"], [_omitted(CHARGE, "CardGateway#charge", "MailSink#write")]
    )
    undeclared = {**{k: v for k, v in NEVER.items() if k != "absence"}, "draft_key": "k-undeclared"}
    payload = {"bundle_id": bundle["bundle_id"], "statements": [NEVER, undeclared]}

    dry = _submit_cli(fixture_ws, fixture_source_copy, payload, "--dry-run")
    assert dry.exit_code == 0, dry.output
    out = json.loads(dry.stdout)
    assert not out["rejected"]
    codes = {a["draft_key"]: [w["code"] for w in a["warnings"]] for a in out["accepted"]}
    assert "W_ABSENCE_UNPROVEN" in codes["k-never"]
    assert "W_ABSENCE_UNDECLARED" in codes["k-undeclared"]
    assert not [e for e in Ledger.load(fixture_ws).entries.values() if "id" in e]  # nothing stored

    real = _submit_cli(fixture_ws, fixture_source_copy, payload)
    assert real.exit_code == 0, real.output
    accepted = {a["draft_key"]: a["id"] for a in json.loads(real.stdout)["accepted"]}
    entries = Ledger.load(fixture_ws).entries
    stored = {k: [w["code"] for w in entries[sid]["verifier"]["warnings"]] for k, sid in accepted.items()}
    assert "W_ABSENCE_UNPROVEN" in stored["k-never"]
    assert "W_ABSENCE_UNDECLARED" in stored["k-undeclared"]
