import json
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from derive_spec.archmap import ArchMapError, import_modulith, is_application_module, load, parse
from derive_spec.cli import app
from derive_spec.config import TECHNICAL_SUBPACKAGES

SHOP_TARGET = Path(__file__).parent / "fixtures" / "shop-modulith"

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


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("@ApplicationModule\npackage a.b;\nimport org.springframework.modulith.ApplicationModule;", True),
        ('@ApplicationModule(displayName = "X")\npackage a.b;', True),
        ("@org.springframework.modulith.ApplicationModule\npackage a.b;", True),
        (
            "@org.springframework.modulith.ApplicationModule(\n"
            "  type = org.springframework.modulith.ApplicationModule.Type.OPEN)\npackage a.b;",
            True,
        ),
        ('@org.springframework.modulith.NamedInterface("api")\npackage a.b.api;', False),
        ("@NamedInterface\npackage a.b;\nimport org.springframework.modulith.NamedInterface;", False),
        ("/** Not an {@code @ApplicationModule}. */\n@NamedInterface\npackage a.b;", False),
        ("// @ApplicationModule was removed\npackage a.b;", False),
        ("import org.springframework.modulith.ApplicationModule;\npackage a.b;", False),
    ],
)
def test_is_application_module(text, expected):
    assert is_application_module(text) is expected


def test_import_modulith_counts_only_application_modules():
    doc, warnings = import_modulith(SHOP_TARGET, set(TECHNICAL_SUBPACKAGES))
    assert doc["base_package"] == "com.acme.shop"
    assert sorted(doc["modules"]) == ["billing", "order", "shipping"]  # no "api"/"util" from @NamedInterface
    fps = {m: [fp["name"] for fp in v["feature_packages"]] for m, v in doc["modules"].items()}
    assert fps == {
        "billing": ["issue-invoice", "refund-payment"],
        "order": ["cancel-order", "place-order"],
        "shipping": [],  # kept, never invented
    }
    assert doc["modules"]["shipping"]["domain"].startswith("Shipments: packing and carrier hand-off.")
    assert [(w.code, w.element) for w in warnings] == [("W_ARCHMAP_NO_FEATURE_PACKAGES", "shipping")]
    assert warnings[0].path == "src/main/java/com/acme/shop/shipping/package-info.java"
    amap, findings = parse(doc)
    assert amap is not None and findings == []


def test_import_single_module_uses_parent_as_base(tmp_path):
    pkg = tmp_path / "src/main/java/org/x/orders"
    (pkg / "place-order").mkdir(parents=True)
    (pkg / "package-info.java").write_text("/** Orders. */\n@ApplicationModule\npackage org.x.orders;\n")
    doc, warnings = import_modulith(tmp_path, set())
    assert doc["base_package"] == "org.x" and list(doc["modules"]) == ["orders"] and warnings == []


def test_archmap_import_cli_dry_run_reports_warnings(tmp_path):
    result = CliRunner().invoke(
        app,
        [
            "archmap",
            "import",
            "--modulith",
            str(SHOP_TARGET),
            "--no-write",
            "--json",
            "--root",
            str(tmp_path),
        ],
    )
    assert result.exit_code == 0, result.output
    out = json.loads(result.stdout)
    assert out["ok"] and out["written"] is None
    assert sorted(out["map"]["modules"]) == ["billing", "order", "shipping"]
    assert [w["code"] for w in out["warnings"]] == ["W_ARCHMAP_NO_FEATURE_PACKAGES"]
    assert not (tmp_path / "architecture-map.yaml").exists()

    text = CliRunner().invoke(
        app, ["archmap", "import", "--modulith", str(SHOP_TARGET), "--root", str(tmp_path)]
    )
    assert text.exit_code == 0 and "W_ARCHMAP_NO_FEATURE_PACKAGES [shipping]" in text.stderr
    written = yaml.safe_load((tmp_path / "architecture-map.yaml").read_text())
    assert sorted(written["modules"]) == ["billing", "order", "shipping"]
    load(tmp_path / "architecture-map.yaml")  # the written seed loads


def test_archmap_import_defaults_to_configured_target(tmp_path):
    (tmp_path / "derive-spec.yaml").write_text(f"target_root: {SHOP_TARGET}\n")
    result = CliRunner().invoke(app, ["archmap", "import", "--no-write", "--json", "--root", str(tmp_path)])
    assert result.exit_code == 0, result.output
    assert sorted(json.loads(result.stdout)["map"]["modules"]) == ["billing", "order", "shipping"]


def test_archmap_import_without_modules_is_usage_error(tmp_path):
    (tmp_path / "src/main/java/a").mkdir(parents=True)
    result = CliRunner().invoke(
        app, ["archmap", "import", "--modulith", str(tmp_path), "--json", "--root", str(tmp_path)]
    )
    assert result.exit_code == 2 and "E_ARCHMAP_IMPORT" in json.loads(result.stdout)["error"]
