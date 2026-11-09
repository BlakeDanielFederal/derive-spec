"""Integration against the real openspec CLI (marker: openspec)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from derive_spec_v2.propose import openspec_cli as osc

pytestmark = pytest.mark.openspec

CONTEXT = "Specifications derived from legacy code by derive-spec; every requirement traces to a citation."


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    out = tmp_path / "ws"
    osc.init_workspace(out, CONTEXT)
    return out


def test_openspec_is_installed() -> None:
    assert osc.available() is not None


def test_init_is_non_interactive_and_writes_config(workspace: Path) -> None:
    config = workspace / "openspec" / "config.yaml"
    assert config.is_file()
    text = config.read_text(encoding="utf-8")
    assert "spec-driven" in text
    assert "derive-spec" in text
    # idempotent: a second init does not fail or duplicate
    osc.init_workspace(workspace, CONTEXT)
    assert config.read_text(encoding="utf-8") == text


def test_new_change_scaffolds(workspace: Path) -> None:
    payload = osc.new_change(workspace, "derive-demo-setup")
    change_dir = Path(payload["change"]["path"])
    assert (change_dir / ".openspec.yaml").is_file()


def test_status_dag_shapes(workspace: Path) -> None:
    osc.new_change(workspace, "derive-demo-setup")
    payload = osc.status(workspace, "derive-demo-setup")
    assert payload["applyRequires"] == ["tasks"]
    dag = osc.artifact_dag(payload)
    assert [a["id"] for a in dag] == ["proposal", "specs", "design", "tasks"]
    assert dag[0]["status"] == "ready"


def test_instructions_payload(workspace: Path) -> None:
    osc.new_change(workspace, "derive-demo-setup")
    payload = osc.instructions(workspace, "derive-demo-setup", "proposal")
    for key in ("instruction", "template", "resolvedOutputPath", "dependencies"):
        assert key in payload
    specs = osc.instructions(workspace, "derive-demo-setup", "specs")
    assert specs["resolvedOutputPath"].endswith("specs/**/*.md")  # a glob we resolve ourselves


def write_valid_package(workspace: Path, change: str = "derive-demo-setup") -> None:
    osc.new_change(workspace, change)
    change_dir = workspace / "openspec" / "changes" / change
    (change_dir / "proposal.md").write_text(
        "# Proposal\n\n## Why\nThe rebuilt system needs a foundation before features.\n\n"
        "## What Changes\n- Stand up the platform skeleton\n\n## Capabilities\n"
        "### New Capabilities\n- `platform/foundation`: core records and startup behavior\n\n"
        "## Impact\nGreenfield scaffold.\n",
        encoding="utf-8",
    )
    spec_dir = change_dir / "specs" / "platform" / "foundation"
    spec_dir.mkdir(parents=True)
    (spec_dir / "spec.md").write_text(
        "# Spec Delta\n\n## Purpose\nThe foundation capability defines the core records and "
        "identity behavior every other capability depends on.\n\n## ADDED Requirements\n\n"
        "### Requirement: Unique record identity\n"
        "The system SHALL assign a unique identifier to every record at creation.\n\n"
        "#### Scenario: Creating a record\n"
        "- **WHEN** a new record is created\n"
        "- **THEN** the record receives an identifier not used by any other record\n",
        encoding="utf-8",
    )
    (change_dir / "design.md").write_text(
        "# Design\n\n## Context\nDerived from extracted business rules.\n\n"
        "## Goals / Non-Goals\n**Goals:** scaffold. **Non-Goals:** features.\n\n"
        "## Decisions\nMinimal skeleton.\n\n## Risks / Trade-offs\nNone.\n",
        encoding="utf-8",
    )
    (change_dir / "tasks.md").write_text(
        "# Tasks\n\n## 1. Skeleton\n- [ ] 1.1 Create the skeleton and verify it builds\n",
        encoding="utf-8",
    )


def test_validate_strict_passes_a_good_package(workspace: Path) -> None:
    write_valid_package(workspace)
    payload = osc.validate(workspace, "derive-demo-setup")
    ok, issues, findings = osc.validate_result(payload)
    assert ok, f"expected green, got: {issues}"
    assert not findings


def test_validate_strict_bites_on_broken_scenarios(workspace: Path) -> None:
    write_valid_package(workspace)
    spec = (
        workspace
        / "openspec"
        / "changes"
        / "derive-demo-setup"
        / "specs"
        / "platform"
        / "foundation"
        / "spec.md"
    )
    spec.write_text(
        spec.read_text(encoding="utf-8").replace("#### Scenario:", "### Scenario:"),
        encoding="utf-8",
    )
    ok, issues, findings = osc.validate_result(osc.validate(workspace, "derive-demo-setup"))
    assert not ok
    assert any("at least one scenario" in issue for issue in issues)
    assert findings and findings[0].code == "E_GATE_FAILED"


def test_capability_coverage_catches_what_validate_misses(workspace: Path) -> None:
    """openspec 1.14 strict validate does NOT check per-capability deltas
    (verified), so Stage C's gate adds this deterministic check."""
    write_valid_package(workspace)
    change_dir = workspace / "openspec" / "changes" / "derive-demo-setup"
    assert osc.capability_coverage(change_dir) == []
    # validate itself stays green even with an unbacked capability...
    proposal = change_dir / "proposal.md"
    proposal.write_text(
        proposal.read_text(encoding="utf-8").replace(
            "- `platform/foundation`: core records and startup behavior",
            "- `platform/foundation`: core records and startup behavior\n"
            "- `order-management/pricing`: pricing behavior",
        ),
        encoding="utf-8",
    )
    ok, _issues, _findings = osc.validate_result(osc.validate(workspace, "derive-demo-setup"))
    assert ok  # the CLI gate misses it…
    assert osc.capability_coverage(change_dir) == ["order-management/pricing"]  # …our check does not


def test_no_vacuous_pass() -> None:
    ok, issues, findings = osc.validate_result({"items": []})
    assert not ok and issues and findings


def test_status_flips_to_done(workspace: Path) -> None:
    write_valid_package(workspace)
    payload = osc.status(workspace, "derive-demo-setup")
    assert payload["isPlanningComplete"] is True
    assert all(a["status"] == "done" for a in payload["artifacts"])


def test_missing_binary_raises(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(osc.OpenSpecError, match="not on PATH"):
        osc.new_change(tmp_path, "x")


# ---------------------------------------------------------------------------
# the legacy line is metadata to openspec (add-legacy-reference-in-specs D3)

DESCRIPTION_480 = (
    "The system SHALL keep every profile field a request leaves out exactly as it was stored. " * 6
)[:479].rstrip() + "."


@pytest.mark.parametrize(
    ("extra", "passes"),
    [
        (
            "**Legacy**: RULE-012 — `conduit/user/views.py:63-64` in `update_user`; "
            "also cited `conduit/user/views.py:57-66`",
            True,
        ),
        ("Twenty-five more chars x.", False),
    ],
)
def test_a_legacy_line_is_outside_the_500_character_requirement_text(
    workspace: Path, extra: str, passes: bool
) -> None:
    assert len(DESCRIPTION_480) == 480 and len("Twenty-five more chars x.") == 25
    write_valid_package(workspace)
    spec = workspace / "openspec/changes/derive-demo-setup/specs/platform/foundation/spec.md"
    spec.write_text(
        spec.read_text(encoding="utf-8").replace(
            "### Requirement: Unique record identity\n"
            "The system SHALL assign a unique identifier to every record at creation.\n",
            f"### Requirement: Unique record identity (RULE-012)\n\n{DESCRIPTION_480}\n\n{extra}\n",
        ),
        encoding="utf-8",
    )
    assert DESCRIPTION_480 in spec.read_text(encoding="utf-8")
    ok, issues, _findings = osc.validate_result(osc.validate(workspace, "derive-demo-setup"))
    assert ok is passes, issues
    if not passes:
        assert any("500" in issue for issue in issues), issues
