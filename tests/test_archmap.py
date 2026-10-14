import pytest

from derive_spec.archmap import ArchMapError, load, parse

MAP = {
    "modules": {
        "order": {
            "domain": "Order intake",
            "feature_packages": [
                {"name": "place-order", "purpose": "x" * 60},
                "cancel-order",
                {"name": "ship-order", "proposed": True},
            ],
        }
    }
}


def test_parse_happy_path():
    amap, findings = parse(MAP)
    assert amap and findings == []
    assert amap.prefix_for("order") == "ORD"
    assert amap.feature_package("order", "ship-order").proposed


def test_custom_prefix_and_duplicates():
    amap, _f = parse(
        {
            "modules": {
                "order": {"domain": "orders domain", "id_prefix": "ORX", "feature_packages": ["place-order"]},
                "ordre": {"domain": "second domain", "feature_packages": ["buy-order"]},
            }
        }
    )
    assert amap is not None
    assert amap.prefix_for("ordre") != "ORX"
    _, f2 = parse(
        {
            "modules": {
                "order": {"domain": "orders domain", "id_prefix": "AB", "feature_packages": []},
                "other": {"domain": "another domain", "id_prefix": "AB", "feature_packages": []},
            }
        }
    )
    assert any(x.code == "E_ARCHMAP_PREFIX" for x in f2)


def test_verb_noun_warning_by_default_not_with_naming_any():
    _, f1 = parse({"modules": {"m": {"domain": "some domain", "feature_packages": ["users"]}}})
    assert any(x.code == "W_FP_NOT_VERB_NOUN" for x in f1)
    _, f2 = parse(
        {"naming": "any", "modules": {"m": {"domain": "some domain", "feature_packages": ["users"]}}}
    )
    assert not any(x.code == "W_FP_NOT_VERB_NOUN" for x in f2)


def test_missing_file_raises(tmp_path):
    with pytest.raises(ArchMapError):
        load(tmp_path / "architecture-map.yaml")
