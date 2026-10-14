import json

from typer.testing import CliRunner

from derive_spec.cli import app
from derive_spec.entrypoints import EntryFilter, list_entrypoints
from derive_spec.index import Index

from .conftest import PLACE_ORDER


def _index(ws):
    return Index.load(ws.index_dir / "index.json")


def _assign(ws):
    from derive_spec.assign import load

    return load(ws)


def test_lists_every_entry_point_with_assignment(fixture_ws):
    rows = list_entrypoints(_index(fixture_ws), _assign(fixture_ws), EntryFilter())
    assert len(rows) == len(_index(fixture_ws).entrypoints)
    place = next(r for r in rows if r["id"] == PLACE_ORDER)
    assert place["assignment"] == {"module": "order", "feature_package": "place-order", "status": "manual"}
    assert place["paths"] == ["/placeOrder.do"] and place["methods"] == ["POST"]
    assert place["file"].endswith("OrderController.java") and place["line"] > 0


def test_filters_by_kind_pattern_module_and_unassigned(fixture_ws):
    idx, assign = _index(fixture_ws), _assign(fixture_ws)
    http = list_entrypoints(idx, assign, EntryFilter(kinds=frozenset({"http"})))
    assert http and {r["kind"] for r in http} == {"http"}
    cancel = list_entrypoints(idx, assign, EntryFilter(pattern="cancel"))
    assert [r["id"] for r in cancel] == ["http:OrderController#cancelOrder"]
    by_path = list_entrypoints(idx, assign, EntryFilter(pattern=r"^/admin/"))
    assert [r["id"] for r in by_path] == ["http:AdminController#purgeInvoices"]
    assert [r["id"] for r in list_entrypoints(idx, assign, EntryFilter(module="order/place-order"))] == [
        PLACE_ORDER
    ]
    assert list_entrypoints(idx, assign, EntryFilter(module="billing")) == []
    unassigned = list_entrypoints(idx, assign, EntryFilter(unassigned=True))
    assert PLACE_ORDER not in {r["id"] for r in unassigned}
    assert len(unassigned) == len(idx.entrypoints) - 1


def test_cli_json_counts_and_limit(fixture_ws):
    result = CliRunner().invoke(
        app,
        ["entrypoints", "list", "--kind", "http", "--limit", "2", "--json", "--root", str(fixture_ws.root)],
    )
    assert result.exit_code == 0, result.output
    out = json.loads(result.stdout)
    assert out["total"] == out["by_kind"]["http"] and out["total"] > 2
    assert len(out["entrypoints"]) == 2


def test_cli_text_and_errors(fixture_ws, tmp_path):
    text = CliRunner().invoke(
        app, ["entrypoints", "list", "--grep", "placeOrder", "--root", str(fixture_ws.root)]
    )
    assert text.exit_code == 0 and "[order/place-order]" in text.stdout
    bad = CliRunner().invoke(app, ["entrypoints", "list", "--grep", "(", "--root", str(fixture_ws.root)])
    assert bad.exit_code == 2
    missing = CliRunner().invoke(app, ["entrypoints", "list", "--json", "--root", str(tmp_path / "empty")])
    assert missing.exit_code == 2 and "derive-spec graph" in json.loads(missing.stdout)["error"]
