from pathlib import Path

import pytest

from derive_spec.archmap import load as load_map
from derive_spec.index import Index

FIXTURE = Path(__file__).parent / "fixtures" / "shop-legacy"


@pytest.fixture(scope="session")
def fixture_index() -> Index:
    return Index.load(FIXTURE.parent / "shop-legacy-index" / "index.json")


@pytest.fixture(scope="session")
def source_root() -> Path:
    return FIXTURE


@pytest.fixture(scope="session")
def fixture_map():
    return load_map(FIXTURE / "architecture-map.yaml")


def evidence(file: str, start: int, end: int, symbol: str, anchors: list[str]) -> dict:
    return {"file": file, "start_line": start, "end_line": end, "symbol": symbol, "anchors": anchors}


def statement(
    *,
    id: str = "ORD-001",
    module: str = "order",
    fp: str = "place-order",
    kind: str = "validation",
    title: str = "Quantity limit",
    requirement: str = 'The system SHALL reject an order with quantity above 100, with the message "too many".',
    scenarios: list[dict] | None = None,
    evidence: list[dict],
) -> dict:
    return {
        "id": id,
        "module": module,
        "feature_package": fp,
        "kind": kind,
        "title": title,
        "requirement": requirement,
        "scenarios": scenarios
        or [
            {
                "name": "Quantity over limit",
                "when": "a customer places an order with a quantity above 100",
                "then": 'the system rejects the order with the message "too many"',
            }
        ],
        "evidence": evidence,
    }


def doc(
    *statements: dict,
    purpose: str = "Defines how an order is accepted or rejected when a customer places it.",
) -> dict:
    fps = {(s["module"], s["feature_package"]) for s in statements}
    return {
        "packages": [{"module": m, "feature_package": f, "purpose": purpose} for m, f in sorted(fps)],
        "statements": list(statements),
    }
