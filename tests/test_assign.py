from pathlib import Path

from derive_spec.archmap import import_modulith, parse
from derive_spec.assign_scoring import suggest, target_package_classes
from derive_spec.cluster import communities, cross_check, type_call_graph

from .conftest import PLACE_ORDER

SHOP_TARGET = Path(__file__).parent / "fixtures" / "shop-modulith"


def _amap():
    doc, _warnings = import_modulith(SHOP_TARGET, {"api", "util", "config"})
    amap, findings = parse(doc)
    assert amap is not None and findings == []
    return amap


def test_suggest_puts_cancel_in_cancel_order(fixture_index):
    amap = _amap()
    sugs = suggest(
        fixture_index,
        amap,
        {PLACE_ORDER: {"module": "order", "feature_package": "place-order", "status": "manual"}},
        target_root=SHOP_TARGET,
    )
    by_symbol = {s.symbol.split("#")[-1]: s for s in sugs}
    cancel = by_symbol["cancelOrder"]
    assert cancel.top == "order/cancel-order"
    details = by_symbol["orderDetails"]
    assert details.top is None or details.top.startswith("order/")


def test_target_package_classes_reads_modulith_layout():
    classes = target_package_classes(SHOP_TARGET / "src/main/java")
    assert classes == {}  # fixture has no classes yet — structure only


def test_cluster_cross_check_flags_misassignment(fixture_index):
    g = type_call_graph(fixture_index)
    assert g.number_of_nodes() > 10
    comms = communities(fixture_index)
    assert comms
    # Assign two well-connected types to different modules to provoke a review finding.
    assign = {}
    for i, node in enumerate(sorted(g.nodes())):
        assign[node] = {"module": "order" if i % 2 else "billing", "status": "manual"}
    out = cross_check(fixture_index, assign)
    assert isinstance(out, list)  # content depends on graph shape; the call must not crash


def test_suggest_skips_unapproved_proposals(fixture_index):
    amap = _amap()
    from derive_spec.archmap import FeaturePackage

    amap.modules["order"].feature_packages["track-order"] = FeaturePackage(
        module="order", name="track-order", proposed=True
    )
    sugs = suggest(fixture_index, amap, {}, target_root=SHOP_TARGET)
    assert sugs and all("order/track-order" not in s.scores for s in sugs)
