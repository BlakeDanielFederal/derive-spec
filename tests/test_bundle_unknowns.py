"""Bundle v3: per-method path confidence, the ``unknowns`` list and its text view."""

from itertools import pairwise
from pathlib import Path

from derive_spec.config import ProjectConfig
from derive_spec.context import (
    BUNDLE_VERSION,
    MAX_DEPTH,
    UNKNOWNS_LISTED,
    build,
    expand,
    reachable_methods,
    render_text,
    save_bundle,
)
from derive_spec.index import Edge, EntryPoint, Index, Symbol
from derive_spec.store import Ledger
from derive_spec.workspace import Workspace, read_json

from .conftest import PLACE_ORDER

JAVA = "src/main/java/demo/Flow.java"


def _mid(name: str) -> str:
    return f"java:method:demo.Flow.{name}:void()"


def _index(tmp_path: Path, names: list[str], calls: list[tuple[str, str, float, int]]) -> Index:
    """A one-file Java index: each method spans three source lines; ``calls`` are (src, dst, confidence, line)."""
    lines = ["class Flow {"]
    symbols = []
    for name in names:
        start = len(lines) + 1
        lines += [f"  void {name}() {{", f'    work("{name}");', "  }"]
        symbols.append(
            Symbol(
                id=_mid(name),
                file=JAVA,
                lang="java",
                kind="method",
                name=name,
                start=start,
                end=start + 2,
                names=[name, f"Flow#{name}"],
            )
        )
    lines.append("}")
    src = tmp_path / "src-root" / JAVA
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_text("\n".join(lines) + "\n", encoding="utf-8")
    edges = [
        Edge(src=_mid(a), dst=_mid(b), kind="calls", confidence=c, reason="test", file=JAVA, line=line)
        for a, b, c, line in calls
    ]
    return Index(
        cpg_id="test",
        symbols=symbols,
        entrypoints=[EntryPoint(id="http:Flow#e", kind="http", symbol=_mid("e"))],
        edges=edges,
    )


def _build(tmp_path: Path, idx: Index, budget: int | None = None) -> dict:
    ws = Workspace(tmp_path / "ws")
    ws.bundles_dir.mkdir(parents=True, exist_ok=True)
    return build(idx, ws, tmp_path / "src-root", "http:Flow#e", {}, Ledger.load(ws), ProjectConfig(), budget)


# -- 1.1 path confidence ----------------------------------------------------------------------------


def test_certain_path_has_full_confidence(tmp_path):
    idx = _index(tmp_path, ["e", "a", "b"], [("e", "a", 1.0, 1), ("a", "b", 1.0, 2)])
    reach = reachable_methods(idx, _mid("e"))
    assert reach[_mid("b")].depth == 2
    assert reach[_mid("b")].confidence == 1.0 and reach[_mid("b")].inferred_via == []


def test_only_ambiguous_path_records_the_edge(tmp_path):
    idx = _index(tmp_path, ["e", "a", "x"], [("e", "a", 1.0, 1), ("a", "x", 0.5, 2)])
    reach = reachable_methods(idx, _mid("e"))
    assert reach[_mid("x")].confidence == 0.5
    assert [(e.src, e.dst) for e in reach[_mid("x")].inferred_via] == [(_mid("a"), _mid("x"))]


def test_longer_certain_route_beats_shallow_ambiguous_route(tmp_path):
    calls = [("e", "t", 0.5, 1), ("e", "b", 1.0, 2), ("b", "c", 1.0, 3), ("c", "t", 1.0, 4)]
    reach = reachable_methods(_index(tmp_path, ["e", "b", "c", "t"], calls), _mid("e"))
    assert reach[_mid("t")].depth == 1
    assert reach[_mid("t")].confidence == 1.0 and reach[_mid("t")].inferred_via == []


def test_certain_route_past_the_depth_limit_does_not_count(tmp_path):
    calls = [("e", "t", 0.5, 1), ("e", "b", 1.0, 2), ("b", "c", 1.0, 3), ("c", "t", 1.0, 4)]
    reach = reachable_methods(_index(tmp_path, ["e", "b", "c", "t"], calls), _mid("e"), max_depth=2)
    assert reach[_mid("t")].confidence == 0.5


def test_cycle_terminates_and_keeps_best_confidence(tmp_path):
    calls = [("e", "a", 1.0, 1), ("a", "b", 0.5, 2), ("b", "a", 1.0, 3), ("b", "c", 1.0, 4)]
    reach = reachable_methods(_index(tmp_path, ["e", "a", "b", "c"], calls), _mid("e"))
    assert reach[_mid("a")].confidence == 1.0
    assert (reach[_mid("c")].depth, reach[_mid("c")].confidence) == (3, 0.5)
    assert [e.dst for e in reach[_mid("c")].inferred_via] == [_mid("b")]


def test_wired_dispatch_counts_as_certain(tmp_path):
    calls = [("e", "x", 0.95, 5), ("e", "y", 0.05, 5), ("x", "z", 0.9, 6)]
    reach = reachable_methods(_index(tmp_path, ["e", "x", "y", "z"], calls), _mid("e"))
    assert reach[_mid("x")].confidence == 1.0 and reach[_mid("x")].inferred_via == []
    assert reach[_mid("z")].confidence == 0.9
    assert [e.dst for e in reach[_mid("z")].inferred_via] == [_mid("z")]


def test_fixture_wired_dispatch_is_certain(fixture_ws, fixture_source_copy):
    from .conftest import build_bundle

    bundle = build_bundle(fixture_ws, fixture_source_copy)
    by_name = {m["names"][-1].split(".")[-1]: m for m in bundle["methods"]}
    assert by_name["OrderServiceImpl#placeOrder"]["path_confidence"] == 1.0
    assert "inferred_via" not in by_name["OrderServiceImpl#placeOrder"]
    charge = by_name["CardGateway#charge"]  # reached through the wired paymentGateway bean (0.95)
    assert charge["path_confidence"] == 1.0
    assert "inferred_via" not in charge


# -- 1.2 unknowns -------------------------------------------------------------------------------------


def test_three_candidate_unwired_dispatch_is_listed(tmp_path):
    calls = [("e", "x", 0.333, 5), ("e", "y", 0.333, 5), ("e", "z", 0.333, 5)]
    bundle = _build(tmp_path, _index(tmp_path, ["e", "x", "y", "z"], calls))
    assert bundle["version"] == BUNDLE_VERSION == 3
    assert [m["id"] for m in bundle["methods"]] == [_mid("e")]
    omitted = [u for u in bundle["unknowns"] if u["kind"] == "omitted_edge"]
    assert {u["target"] for u in omitted} == {_mid("x"), _mid("y"), _mid("z")}
    assert all(u["at"] == _mid("e") and u["line"] == 5 and u["candidates"] == 3 for u in omitted)


def test_wired_dispatch_is_not_an_unknown(tmp_path):
    calls = [("e", "x", 0.95, 5), ("e", "y", 0.05, 5), ("e", "z", 0.05, 5)]
    bundle = _build(tmp_path, _index(tmp_path, ["e", "x", "y", "z"], calls))
    assert bundle["unknowns"] == []


def test_fixture_place_order_has_no_unknowns(fixture_ws, fixture_source_copy):
    from .conftest import build_bundle

    assert build_bundle(fixture_ws, fixture_source_copy)["unknowns"] == []


def test_budget_exhaustion_stubs_are_listed(tmp_path):
    calls = [("e", "a", 1.0, 1), ("a", "b", 1.0, 2)]
    bundle = _build(tmp_path, _index(tmp_path, ["e", "a", "b"], calls), budget=40)
    stubbed = {u["at"]: u for u in bundle["unknowns"] if u["kind"] == "stubbed_method"}
    assert stubbed[_mid("b")]["reason"] == "budget" and stubbed[_mid("b")]["depth"] == 2
    assert _mid("e") not in stubbed


def test_method_at_max_depth_with_callees_is_listed(tmp_path):
    names = ["e"] + [f"m{i}" for i in range(1, MAX_DEPTH + 2)]
    calls = [(a, b, 1.0, i) for i, (a, b) in enumerate(pairwise(names))]
    bundle = _build(tmp_path, _index(tmp_path, names, calls))
    limited = [u for u in bundle["unknowns"] if u["kind"] == "depth_limit"]
    assert [(u["at"], u["depth"], u["reason"], u["callees"]) for u in limited] == [
        (_mid(f"m{MAX_DEPTH}"), MAX_DEPTH, "depth limit", 1)
    ]
    assert _mid(f"m{MAX_DEPTH + 1}") not in {m["id"] for m in bundle["methods"]}


def test_max_depth_callee_already_shown_is_not_listed(tmp_path):
    # the depth-6 method calls back into a method the bundle already shows: nothing is hidden
    names = ["e"] + [f"m{i}" for i in range(1, MAX_DEPTH + 1)]
    calls = [(a, b, 1.0, i) for i, (a, b) in enumerate(pairwise(names))]
    calls.append((f"m{MAX_DEPTH}", "m2", 1.0, 99))
    bundle = _build(tmp_path, _index(tmp_path, names, calls))
    assert not [u for u in bundle["unknowns"] if u["kind"] == "depth_limit"]


def test_leaf_at_max_depth_is_not_listed(tmp_path):
    names = ["e"] + [f"m{i}" for i in range(1, MAX_DEPTH + 1)]
    calls = [(a, b, 1.0, i) for i, (a, b) in enumerate(pairwise(names))]
    bundle = _build(tmp_path, _index(tmp_path, names, calls))
    assert not [u for u in bundle["unknowns"] if u["kind"] == "depth_limit"]


# -- 1.3 text view ------------------------------------------------------------------------------------


def _bundle(**extra) -> dict:
    return {
        "bundle_id": "b1",
        "entry": {"id": "http:Flow#e", "kind": "http"},
        "module": "m",
        "feature_package": "f",
        "chars": 0,
        "budget": 100,
        "methods": [],
        **extra,
    }


def _section(text: str) -> str:
    return text[text.index("## unknowns") :]


def _omitted(target: str, line: int = 5) -> dict:
    return {
        "kind": "omitted_edge",
        "at": _mid("e"),
        "name": "Flow#e",
        "depth": 0,
        "file": JAVA,
        "line": line,
        "target": _mid(target),
        "target_name": f"Flow#{target}",
        "candidates": 3,
        "confidence": 0.333,
        "reason": "dispatch to 3 candidates",
    }


def test_text_view_groups_and_counts_unknowns():
    stub = {
        "kind": "stubbed_method",
        "at": _mid("b"),
        "name": "Flow#b",
        "depth": 2,
        "file": JAVA,
        "start": 8,
        "end": 10,
        "reason": "budget",
    }
    text = render_text(_bundle(unknowns=[_omitted("x"), _omitted("y"), stub]))
    assert _section(text) == "\n".join(
        [
            "## unknowns (3) — what this bundle does not show; do not claim absence past these",
            "### omitted call edges (dispatch candidates below confidence 0.5): 2 at 1 call sites",
            f"- d0 Flow#e — {JAVA}:5 → 2 candidates: Flow#x, Flow#y (confidence 0.333)",
            "### stubbed (budget ran out — signature only): 1",
            f"- d2 Flow#b — {JAVA}:8-10",
        ]
    )


def _stub(i: int) -> dict:
    return {"kind": "stubbed_method", "at": _mid(f"s{i}"), "name": f"Flow#s{i}", "depth": 2, "file": JAVA,
            "start": i, "end": i + 2, "reason": "budget"}  # fmt: skip


def test_text_view_lists_first_ten_per_group_with_full_count():
    text = render_text(_bundle(unknowns=[_stub(i) for i in range(UNKNOWNS_LISTED + 3)]))
    section = _section(text)
    assert f"stubbed (budget ran out — signature only): {UNKNOWNS_LISTED + 3}" in section
    assert section.count("\n- d2") == UNKNOWNS_LISTED
    assert "… 3 more (see `unknowns` in the bundle JSON)" in section


def test_text_view_lists_omitted_edges_per_call_site():
    # pilot shape: four call sites, each an unwired dispatch to 16 candidates
    unknowns = [_omitted(f"c{site}_{i}", line=10 + site) for site in range(4) for i in range(16)]
    section = _section(render_text(_bundle(unknowns=unknowns)))
    assert "omitted call edges (dispatch candidates below confidence 0.5): 64 at 4 call sites" in section
    assert [ln for ln in section.splitlines() if ln.startswith("- d0")] == [
        f"- d0 Flow#e — {JAVA}:{10 + site} → 16 candidates: "
        + ", ".join(f"Flow#c{site}_{i}" for i in range(5))
        + ", … 11 more (confidence 0.333)"
        for site in range(4)
    ]


def test_text_view_caps_omitted_call_sites():
    unknowns = [_omitted(f"c{site}", line=site) for site in range(UNKNOWNS_LISTED + 2)]
    section = _section(render_text(_bundle(unknowns=unknowns)))
    assert section.count("\n- d0") == UNKNOWNS_LISTED
    assert "… 2 more call sites (see `unknowns` in the bundle JSON)" in section


def test_text_view_without_unknowns_says_none_found():
    assert _section(render_text(_bundle(unknowns=[]))) == (
        "## unknowns (0) — what this bundle does not show; do not claim absence past these\nnone found"
    )


def test_text_view_of_version_2_bundle_is_not_measured():
    section = _section(render_text(_bundle(version=2)))
    assert section.startswith("## unknowns — not measured\n")
    assert "predates unknown tracking" in section
    assert "derive-spec context build http:Flow#e" in section
    assert "none found" not in section


# -- 1.4 expand ---------------------------------------------------------------------------------------


def test_expanding_a_stub_removes_it_from_unknowns(fixture_ws, fixture_source_copy):
    from derive_spec.assign import load as load_assign
    from derive_spec.config import load as load_config

    index = Index.load(fixture_ws.index_dir / "index.json")
    config = load_config(fixture_ws.root)
    bundle = build(
        index, fixture_ws, fixture_source_copy, PLACE_ORDER, load_assign(fixture_ws), Ledger.load(fixture_ws),
        config, budget=200,
    )  # fmt: skip
    save_bundle(fixture_ws, bundle)
    stub = next(u for u in bundle["unknowns"] if u["kind"] == "stubbed_method" and u["reason"] == "budget")
    others = [u for u in bundle["unknowns"] if u["at"] != stub["at"]]
    assert others, "the fixture budget should leave more than one stub"

    expand(index, fixture_ws, fixture_source_copy, bundle["bundle_id"], symbol=stub["at"], config=config)
    stored = read_json(fixture_ws.bundles_dir / f"{bundle['bundle_id']}.json", None)
    assert stub["at"] not in {u["at"] for u in stored["unknowns"]}
    assert stored["unknowns"] == others


def test_expanding_a_window_inside_a_stub_keeps_it(fixture_ws, fixture_source_copy):
    from derive_spec.assign import load as load_assign
    from derive_spec.config import load as load_config

    index = Index.load(fixture_ws.index_dir / "index.json")
    config = load_config(fixture_ws.root)
    bundle = build(
        index, fixture_ws, fixture_source_copy, PLACE_ORDER, load_assign(fixture_ws), Ledger.load(fixture_ws),
        config, budget=200,
    )  # fmt: skip
    save_bundle(fixture_ws, bundle)
    stub = next(u for u in bundle["unknowns"] if u["kind"] == "stubbed_method" and u["end"] > u["start"])
    expand(
        index, fixture_ws, fixture_source_copy, bundle["bundle_id"],
        file=stub["file"], start=stub["start"], end=stub["end"] - 1, config=config,
    )  # fmt: skip
    stored = read_json(fixture_ws.bundles_dir / f"{bundle['bundle_id']}.json", None)
    assert stub in stored["unknowns"]
