"""Pilot-1 scorer calibration: dedupe of repeated legacy DDL rows, and the fp-name guard on `auto`."""

from derive_spec.assign_scoring import suggest, tokens
from derive_spec.index import Edge, EntryPoint, Index, Symbol


def _sql_table(name: str, file: str, start: int = 1) -> Symbol:
    return Symbol(
        id=f"sql:table:{name}",
        file=file,
        lang="sql",
        kind="table",
        name=name,
        start=start,
        end=start,
        names=[f"table:{name}", name],
    )


def test_index_add_dedupes_repeated_ddl_rows():
    a = Index(
        symbols=[_sql_table("BATCH_JOB_EXECUTION", "db/schema/hs.sql")],
        entrypoints=[EntryPoint(id="db_unit:GET_YEAR", kind="db_unit", symbol="sql:function:GET_YEAR")],
        edges=[Edge(kind="calls", src="m:a", dst="m:b", file="A.java", line=10)],
    )
    # legacy repos ship the same DDL in many per-environment files: same ids, different files
    b = Index(
        symbols=[
            _sql_table("BATCH_JOB_EXECUTION", "db/schema/hs.sql"),  # exact repeat of a's row
            _sql_table("BATCH_JOB_EXECUTION", "db/schema/hs.sql"),
            _sql_table("BATCH_JOB_EXECUTION", "db/schema/pg.sql"),
        ],
        entrypoints=[
            EntryPoint(id="db_unit:GET_YEAR", kind="db_unit", symbol="sql:function:GET_YEAR"),
            EntryPoint(id="db_unit:GET_YEAR", kind="db_unit", symbol="sql:function:GET_YEAR"),
        ],
        edges=[Edge(kind="calls", src="m:a", dst="m:b", file="A.java", line=10)],
    )
    a.add(b)
    assert sum(s.id == "sql:table:BATCH_JOB_EXECUTION" for s in a.symbols) == 2  # one per file, not three
    assert sum(e.id == "db_unit:GET_YEAR" for e in a.entrypoints) == 1
    assert len([e for e in a.edges if e.kind == "calls"]) == 1


def test_suggest_skips_duplicate_entry_ids(fixture_index):
    from tests.conftest import FIXTURE

    amap = None
    from derive_spec.archmap import load as load_map

    amap = load_map(FIXTURE / "architecture-map.yaml")
    dup = EntryPoint(
        id="http:OrderController#cancelOrder",
        kind="http",
        symbol="java:method:com.acme.shop.controller.OrderController.cancelOrder:void(java.lang.Long)",
    )
    fixture_index.entrypoints.append(dup)
    try:
        sugs = suggest(fixture_index, amap, {})
    finally:
        fixture_index.entrypoints.remove(dup)
    assert sum(s.symbol == "http:OrderController#cancelOrder" for s in sugs) == 1


def test_auto_requires_fp_name_hit(fixture_index):
    """Every `auto` suggestion's feature-package name must literally appear in the entry's own tokens."""
    from derive_spec.archmap import load as load_map
    from tests.conftest import FIXTURE

    amap = load_map(FIXTURE / "architecture-map.yaml")
    sugs = suggest(fixture_index, amap, {})
    by_id = {e.id: e for e in fixture_index.entrypoints}
    for sug in sugs:
        if sug.status != "auto":
            continue
        fp = sug.top.split("/", 1)[1]
        ep = by_id[sug.symbol]
        sym = fixture_index.symbol(ep.symbol)
        owner = fixture_index.symbol(sym.parent) if sym.parent else sym
        query = set(tokens(f"{sym.name} {owner.name if owner else ''} {ep.id}"))
        assert set(tokens(fp.replace("-", " "))) & query, sug.symbol
