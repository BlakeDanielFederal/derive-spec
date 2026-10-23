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
