"""Sharding: tree mode, topology mode, caps, tiny estate, patterns."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from derive_spec_v2.extract.shards import (
    MAX_FILES,
    SOURCE_EXT,
    TINY_ESTATE,
    build_shards,
    from_topology,
    from_tree,
)

SHOP = Path(__file__).parent / "fixtures" / "shop-legacy"
COBOL = Path(__file__).parent / "fixtures" / "tiny-cobol"


def write_source(root: Path, rel: str, lines: int = 10) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x = 1\n" * lines, encoding="utf-8")


def test_shop_legacy_tree_shards() -> None:
    result = build_shards(str(SHOP))
    assert result.shards, "shop-legacy must produce shards"
    assert result.tiny_estate is False or result.total_files < TINY_ESTATE
    for shard in result.shards:
        assert len(shard.files) <= MAX_FILES
        for f in shard.files:
            assert not f.startswith("/") and ".." not in f
            assert os.path.splitext(f)[1].lower() in SOURCE_EXT
            assert (SHOP / f).is_file()
    # maven build output is never mined
    assert not any("target/" in f for s in result.shards for f in s.files)
    # java sources are all covered
    java = {f for s in result.shards for f in s.files if f.endswith(".java")}
    all_java = {
        os.path.relpath(p, SHOP).replace(os.sep, "/") for p in SHOP.rglob("*.java") if "target" not in p.parts
    }
    assert java == all_java


def test_cobol_fixture_is_tiny_estate() -> None:
    result = build_shards(str(COBOL))
    names = [f for s in result.shards for f in s.files]
    assert "PAYROLL.cbl" in names and "PAYRUN.jcl" in names
    assert "EMPMAST.cpy" in names  # copybooks count as source
    assert not any(f.startswith("tests/") for f in names)  # tests excluded by default
    assert result.tiny_estate
    assert any("tiny estate" in note for note in result.notes)


def test_include_all_picks_up_tests() -> None:
    result = build_shards(str(COBOL), include_all=True)
    names = [f for s in result.shards for f in s.files]
    assert "tests/TESTPAY.cbl" in names


def test_pattern_filters_shards() -> None:
    result = build_shards(str(COBOL), pattern="TAXCALC*")
    names = [f for s in result.shards for f in s.files]
    assert names == ["TAXCALC.cbl"]


def test_zero_shards_for_no_source(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("nothing to mine", encoding="utf-8")
    result = build_shards(str(tmp_path))
    assert result.shards == []


def test_missing_source_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="does not exist"):
        build_shards(str(tmp_path / "gone"))


def test_too_broad_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="too broad"):
        build_shards(os.path.expanduser("~"))


def test_file_and_loc_caps(tmp_path: Path) -> None:
    for i in range(60):
        write_source(tmp_path / "big", f"m{i}.py", lines=1)
    shards, total, _ = from_tree(str(tmp_path), "", include_all=False)
    assert total == 60
    assert all(len(s.files) <= MAX_FILES for s in shards)
    assert any(s.name.endswith("#2") or "#" in s.name for s in shards)  # chunked into parts

    # LOC chunking: 3 files of 4000 lines cannot share one shard
    big = tmp_path / "deep"
    for i in range(3):
        write_source(big, f"big{i}.py", lines=4000)
    shards2, _, _ = from_tree(str(big), "", include_all=False)
    assert len(shards2) == 3


def test_topology_module_shards(tmp_path: Path) -> None:
    write_source(tmp_path / "billing", "inv.cbl")
    write_source(tmp_path / "shipping", "ship.cbl")
    topology = {
        "root": {
            "id": "sys",
            "kind": "system",
            "children": [
                {
                    "id": "dom:orders",
                    "name": "Orders",
                    "kind": "domain",
                    "children": [
                        {
                            "id": "BILLING",
                            "name": "Billing",
                            "kind": "module",
                            "file": "billing/inv.cbl",
                            "loc": 900,
                        },
                        {
                            "id": "SHIPPING",
                            "name": "Shipping",
                            "kind": "module",
                            "file": "shipping/ship.cbl",
                            "loc": 900,
                        },
                    ],
                }
            ],
        }
    }
    result = build_shards(str(tmp_path), topology=topology)
    assert [s.name for s in result.shards] == ["Billing", "Shipping"]
    assert result.shards[0].files == ["billing/inv.cbl"]
    assert "map modules" in result.origin


def test_topology_small_modules_merge_by_domain(tmp_path: Path) -> None:
    for i in range(3):
        write_source(tmp_path, f"m{i}.cbl", lines=5)
    topology = {
        "root": {
            "kind": "system",
            "children": [
                {
                    "name": "Ops",
                    "kind": "domain",
                    "children": [
                        {"name": f"m{i}", "kind": "module", "file": f"m{i}.cbl", "loc": 100} for i in range(3)
                    ],
                }
            ],
        }
    }
    shards, _, _ = from_topology(topology, str(tmp_path), "")
    assert len(shards) == 1
    assert shards[0].name == "Ops:small-1"
    assert len(shards[0].files) == 3


def test_shared_location_topology_falls_back_to_tree(tmp_path: Path) -> None:
    write_source(tmp_path / "mod", "shared.cbl")
    topology = {
        "root": {
            "kind": "system",
            "children": [
                {"name": "A", "kind": "module", "file": "mod/shared.cbl", "loc": 100},
                {"name": "B", "kind": "module", "file": "mod/shared.cbl", "loc": 100},
            ],
        }
    }
    result = build_shards(str(tmp_path), topology=topology)
    assert result.shards  # tree fallback still shards
    assert any("cannot be sharded" in note for note in result.notes)


def test_tree_skips_vendored_and_generated(tmp_path: Path) -> None:
    write_source(tmp_path / "src", "app.py")
    write_source(tmp_path / "node_modules" / "dep", "dep.js")
    write_source(tmp_path / "vendor", "v.php")
    write_source(tmp_path / "generated", "g.cs")
    shards, total, skipped = from_tree(str(tmp_path), "", include_all=False)
    assert total == 1
    assert [f for s in shards for f in s.files] == ["src/app.py"]
    assert skipped["vendored or generated"] >= 3
