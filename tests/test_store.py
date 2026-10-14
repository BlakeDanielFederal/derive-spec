from derive_spec.store import Ledger, retire_statement, upsert_statement, validate_doc
from derive_spec.workspace import Workspace


def make_ws(tmp_path):
    ws = Workspace(tmp_path)
    ws.state.mkdir(parents=True)
    return ws


PURPOSE = "A real purpose for this feature package, long enough to pass."
EV = {"file": "a.java", "start_line": 1, "end_line": 2, "symbol": "m", "anchors": ["x"]}


def stmt(evidence=EV):
    return {
        "id": "TBD",
        "module": "order",
        "feature_package": "place-order",
        "kind": "rule",
        "title": "Rule one",
        "requirement": "The system SHALL do the thing.",
        "scenarios": [{"name": "n", "when": "w", "then": "t"}],
        "evidence": [evidence],
    }


def upsert(ws, ledger, s, key):
    return upsert_statement(ws, ledger, s, key, purpose=PURPOSE)


def test_upsert_allocates_incrementing_ids(tmp_path):
    ws = make_ws(tmp_path)
    ledger = Ledger()
    id1 = upsert(ws, ledger, stmt(), "k1")
    id2 = upsert(ws, ledger, stmt(), "k2")
    assert (id1, id2) == ("ORD-001", "ORD-002")
    doc = Ledger.load(ws)
    assert doc.known("k1") == "ORD-001" and doc.known("k2") == "ORD-002"


def test_upsert_same_draft_key_replaces(tmp_path):
    ws = make_ws(tmp_path)
    ledger = Ledger()
    id1 = upsert(ws, ledger, stmt(), "k1")
    revised = stmt()
    revised["title"] = "Rule one, revised"
    id2 = upsert(ws, ledger, revised, "k1")
    assert id2 == id1
    from derive_spec.store import load_doc

    titles = [s["title"] for s in load_doc(ws, "order", "place-order")["statements"]]
    assert titles == ["Rule one, revised"]


def test_retire_tombstones_but_keeps_id(tmp_path):
    ws = make_ws(tmp_path)
    ledger = Ledger()
    id1 = upsert(ws, ledger, stmt(), "k1")
    assert retire_statement(ws, ledger, id1, "wrong") is True
    id2 = upsert(ws, ledger, stmt(), "k3")
    assert id2 == "ORD-002"  # no reuse
    book = Ledger.load(ws)
    assert book.entries["ORD-001"]["status"] == "retired"


def test_validate_doc_gate(tmp_path):
    bad = stmt()
    bad["id"] = "ok"
    doc = {
        "packages": [{"module": "order", "feature_package": "place-order", "purpose": "x" * 60}],
        "statements": [bad],
    }
    assert validate_doc(doc)  # "ok" is not a legal statement id
