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


def test_every_emitted_code_is_registered() -> None:
    # scan the package for code literals: anything the package can emit has a description
    import re
    from pathlib import Path

    import derive_spec_v2

    package = Path(derive_spec_v2.__file__).parent
    pattern = re.compile(r'"([EW]_[A-Z0-9_]+)"')
    emitted = {m.group(1) for path in package.rglob("*.py") for m in pattern.finditer(path.read_text())}
    assert emitted, "the scan found no codes at all"
    assert sorted(emitted - set(CODES)) == []


def test_handoff_codes_are_registered() -> None:
    for code in (
        "E_HANDOFF_TARGET",
        "E_HANDOFF_UNPREPARED",
        "E_HANDOFF_FROZEN",
        "E_OPENSPEC_VERSION",
        "W_HANDOFF_UNEXPORTED",
        "W_HANDOFF_KEPT",
        "E_HANDOFF_KEY",
        "W_HANDOFF_DEVIATION_UNBACKED",
        "W_HANDOFF_SPEC_STALE",
        "W_CITATION_UNRESOLVED",
        "W_SPEC_CITATION_DRIFT",
        "W_PARITY_STALE",
        "E_CARRY_SOURCE_CHANGED",
        "W_CARRY_UNMATCHED",
        "W_CARRY_TARGET_UNREAD",
        "W_CARRY_AFTER_PROPOSE",
        "W_TRACKER_STALE_RETIRED",
    ):
        assert CODES.get(code), code


def test_codes_for_the_review_fixes_are_registered() -> None:
    # fix-review-findings: a timeout halt and the flag for catalogs that kept merged duplicates
    assert "timeout_s" in CODES["E_RUNNER_TIMEOUT"]
    assert "folded" in CODES["W_CATALOG_FOLDED_CONFIRMED"]
