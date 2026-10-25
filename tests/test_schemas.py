import copy

from derive_spec import schemas

ORD_001 = {
    "packages": [
        {
            "module": "order",
            "feature_package": "place-order",
            "purpose": "Defines how an order is accepted or rejected when a customer places it.",
        }
    ],
    "statements": [
        {
            "id": "ORD-001",
            "module": "order",
            "feature_package": "place-order",
            "kind": "validation",
            "title": "Quantity limit",
            "requirement": 'The system SHALL reject an order whose quantity exceeds 100, with the message "too many".',
            "scenarios": [
                {
                    "name": "Quantity over limit",
                    "when": "a customer places an order with a quantity above 100",
                    "then": 'the system rejects the order with the message "too many"',
                }
            ],
            "evidence": [
                {
                    "file": "src/Order.java",
                    "start_line": 3,
                    "end_line": 5,
                    "symbol": "place",
                    "anchors": ["if (qty > 100)"],
                }
            ],
        }
    ],
}


def test_schemas_are_valid_draft_2020_12():
    for name in (schemas.SPEC_STATEMENTS, schemas.ARCHITECTURE_MAP):
        schemas.validator(name)  # raises SchemaError when the schema itself is malformed


def test_brief_example_validates():
    assert schemas.errors(schemas.SPEC_STATEMENTS, ORD_001) == []


def test_schema_rejects_bad_id_and_multiline_requirement():
    doc = copy.deepcopy(ORD_001)
    doc["statements"][0]["id"] = "ord-1"
    doc["statements"][0]["requirement"] = "line one\nline two SHALL"
    paths = [p for p, _ in schemas.errors(schemas.SPEC_STATEMENTS, doc)]
    assert "$.statements[0].id" in paths
    assert "$.statements[0].requirement" in paths


def test_architecture_map_accepts_slugs_and_objects():
    amap = {
        "modules": {
            "order": {
                "domain": "Order intake and lifecycle",
                "feature_packages": [
                    "place-order",
                    {"name": "cancel-order", "proposed": True},
                ],
            }
        }
    }
    assert schemas.errors(schemas.ARCHITECTURE_MAP, amap) == []


DRAFT = {
    "draft_key": "k-qty",
    "kind": "validation",
    "title": "Quantity limit",
    "requirement": 'The system SHALL reject an order with quantity above 100, with the message "too many".',
    "scenarios": [{"name": "Over limit", "when": "qty exceeds 100", "then": 'rejected with "too many"'}],
    "evidence": [ORD_001["statements"][0]["evidence"][0]],
}


def _draft(**extra) -> dict:
    return {"bundle_id": "0123abcd", "statements": [{**copy.deepcopy(DRAFT), **extra}]}


def test_schema_accepts_absence_true_and_omitted():
    assert schemas.errors(schemas.DRAFT_SUBMISSION, _draft(absence=True)) == []
    assert schemas.errors(schemas.DRAFT_SUBMISSION, _draft()) == []


def test_schema_rejects_non_boolean_absence():
    paths = [p for p, _ in schemas.errors(schemas.DRAFT_SUBMISSION, _draft(absence="yes"))]
    assert paths == ["$.statements[0].absence"]


CARD = {
    "example": {
        "given": "an order for 150 units",
        "when": "it is placed",
        "then": 'rejected with "too many"',
    },
    "parameters": [{"name": "Quantity limit", "value": "100"}],
    "edge_cases": ["exactly 100 is accepted"],
    "suspected_defect": "Zero passes the check; a positive quantity is probably intended.",
}


def test_schema_accepts_priority_and_rule_card_fields():
    for extra in (
        {"priority": "P1"},
        {"priority": "P2", "priority_reason": "display only"},
        {"priority": "P0", "priority_reason": "an oversized order is costly to reverse"},
        *({key: value} for key, value in CARD.items()),
        {"priority": "P1", **CARD},
    ):
        assert schemas.errors(schemas.DRAFT_SUBMISSION, _draft(**extra)) == [], extra


def test_schema_rejects_unknown_priority():
    paths = [p for p, _ in schemas.errors(schemas.DRAFT_SUBMISSION, _draft(priority="P3"))]
    assert paths == ["$.statements[0].priority"]


def test_schema_requires_a_reason_for_p0():
    errs = schemas.errors(schemas.DRAFT_SUBMISSION, _draft(priority="P0"))
    assert [p for p, _ in errs] == ["$.statements[0]"]
    assert "priority_reason" in errs[0][1]
    blank = schemas.errors(schemas.DRAFT_SUBMISSION, _draft(priority="P0", priority_reason=""))
    assert {p for p, _ in blank} == {"$.statements[0].priority_reason"}


def test_schema_rejects_malformed_card_fields():
    bad = [
        {"example": {"given": "x", "when": "y"}},
        {"parameters": [{"name": "limit"}]},
        {"parameters": [{"name": "limit", "value": "100", "unit": "pcs"}]},
        {"edge_cases": "exactly 100"},
        {"suspected_defect": ""},
    ]
    for extra in bad:
        assert schemas.errors(schemas.DRAFT_SUBMISSION, _draft(**extra)), extra


CHECK = "a" * 64
REFEREE = {
    "kind": "referee",
    "statement_id": "ORD-001",
    "check": CHECK,
    "verdict": "confirmed",
    "reason": "the cited lines refuse quantities above the limit",
    "injection_suspected": False,
    "by": "referee-1",
}
PANEL = {
    "kind": "p0-panel",
    "statement_id": "ORD-001",
    "check": CHECK,
    "slot": 1,
    "p0_justified": True,
    "faithful": True,
    "reason": "an oversized order is costly to reverse",
    "injection_suspected": False,
    "by": "panel-1",
}


def _answers(*items) -> dict:
    return {"answers": [copy.deepcopy(i) for i in items]}


def test_referee_verdict_schema_accepts_each_shape():
    schemas.validator(schemas.REFEREE_VERDICT)
    wrong = {
        **REFEREE,
        "verdict": "wrong-citation",
        "corrected_location": "src/A.java:120-131",
        "corrected_anchors": ["if (qty > Limits.MAX_QTY)"],
    }
    for answer in (REFEREE, {**REFEREE, "verdict": "refuted"}, wrong, PANEL, {**PANEL, "slot": 2}):
        assert schemas.errors(schemas.REFEREE_VERDICT, _answers(answer)) == [], answer


def test_wrong_citation_needs_a_location_and_anchors():
    no_location = {**REFEREE, "verdict": "wrong-citation", "corrected_anchors": ["x"]}
    no_anchors = {**REFEREE, "verdict": "wrong-citation", "corrected_location": "src/A.java:1-2"}
    empty_anchors = {**no_anchors, "corrected_anchors": []}
    for answer in (no_location, no_anchors, empty_anchors):
        assert schemas.errors(schemas.REFEREE_VERDICT, _answers(answer)), answer


def test_referee_verdict_schema_rejects_bad_values():
    for answer in (
        {**REFEREE, "verdict": "maybe"},
        {**REFEREE, "check": "short"},
        {**PANEL, "slot": 3},
        {k: v for k, v in PANEL.items() if k != "faithful"},
        {**REFEREE, "corrected_location": "no-line-range"},
    ):
        assert schemas.errors(schemas.REFEREE_VERDICT, _answers(answer)), answer
