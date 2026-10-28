"""Finding rendering and the code vocabulary."""

from __future__ import annotations

from derive_spec_v2.findings import CODES, error, render_findings, warning


def test_render_without_optional_parts() -> None:
    assert error("E_NO_SHARDS", "nothing matched").render() == "ERROR E_NO_SHARDS: nothing matched"


def test_render_with_element_and_where() -> None:
    f = warning("W_P0_UNJUDGED", "panel did not finish", element="RULE-004", where="analysis/")
    assert f.render() == "analysis/: WARNING W_P0_UNJUDGED [RULE-004]: panel did not finish"


def test_codes_registry_has_all_used_codes() -> None:
    # every code the helpers can emit must have a description for the report
    assert "E_NO_SHARDS" in CODES and CODES["E_NO_SHARDS"]
    assert "W_BUDGET_TRUNCATED" in CODES
    assert "E_GATE_FAILED" in CODES


def test_render_findings_joins_lines() -> None:
    out = render_findings([error("E_CONFIG", "bad"), warning("W_GROUP_FALLBACK", "merged")])
    assert out.count("\n") == 1
    assert out.startswith("ERROR E_CONFIG: bad")
