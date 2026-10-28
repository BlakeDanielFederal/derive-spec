"""Stage B: bootstrap-first grouping, partition verification, fallback."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import StubRunner, sample_card

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import BudgetsConfig, Config
from derive_spec_v2.group import (
    GROUPINGS_FILENAME,
    GroupOutcome,
    load_catalog,
    run_group,
    verify_partition,
)
from derive_spec_v2.models.grouping import Grouping
from derive_spec_v2.models.rules import RuleCatalog
from derive_spec_v2.models.state import RunStateDoc
from derive_spec_v2.state import Journal


def make_catalog(n: int = 6) -> RuleCatalog:
    rules = []
    categories = ["Calculation", "Validation", "Lifecycle", "Policy"]
    for i in range(n):
        rule = sample_card(
            f"Rule {i}",
            source=f"src/mod{i % 3}/file{i}.py:{i + 1}-{i + 5}",
            category=categories[i % 4],
            priority="P1",
        )
        rule.ruleId = f"RULE-{i + 1:03d}"
        rules.append(rule)
    return RuleCatalog(system="shop", mode="modules", confirmed=rules)


def prepare(tmp_path: Path, catalog: RuleCatalog) -> tuple[Path, RunStateDoc]:
    source = tmp_path / "src"
    source.mkdir()
    output = tmp_path / "out"
    analysis = output / "analysis"
    analysis.mkdir(parents=True)
    (analysis / "rules_result.json").write_text(catalog.model_dump_json(by_alias=True), encoding="utf-8")
    state = RunStateDoc(
        runId="r",
        created="2026-10-27T00:00:00+00:00",
        system=catalog.system,
        source=str(source),
        outputDir=str(output),
    )
    return source, state


def run_stage(tmp_path: Path, stub: StubRunner, catalog: RuleCatalog) -> GroupOutcome:
    source, state = prepare(tmp_path, catalog)
    return run_group(
        source=source,
        output_dir=tmp_path / "out",
        cfg=Config(),
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )


def good_groups() -> list[dict]:
    return [
        {
            "name": "Pricing",
            "slug": "pricing",
            "rationale": "r",
            "capability": "pricing",
            "ruleIds": ["RULE-002", "RULE-004"],
        },
        {
            "name": "Orders",
            "slug": "orders",
            "rationale": "r",
            "capability": "order-management/orders",
            "ruleIds": ["RULE-005", "RULE-006"],
        },
    ]


def test_bootstrap_first_then_capability_groups(tmp_path: Path) -> None:
    stub = StubRunner(
        {
            "bootstrap_rules": lambda call: {
                "ruleIds": ["RULE-001", "RULE-003"],
                "rationale": "core scaffolding",
            },
            "group_rules": lambda call: {"groups": good_groups()},
        }
    )
    outcome = run_stage(tmp_path, stub, make_catalog())
    assert outcome.groupings is not None
    groups = outcome.groupings.groups
    assert groups[0].bootstrap and groups[0].slug == "shop-setup"
    assert groups[0].ruleIds == ["RULE-001", "RULE-003"]
    assert [g.slug for g in groups[1:]] == ["pricing", "orders"]
    assert outcome.groupings.verification.ok
    data = json.loads((tmp_path / "out" / "analysis" / GROUPINGS_FILENAME).read_text(encoding="utf-8"))
    assert data["groups"][0]["bootstrap"] is True


def test_bootstrap_empty_selection_skips_bootstrap(tmp_path: Path) -> None:
    stub = StubRunner(
        {
            "bootstrap_rules": lambda call: {"ruleIds": [], "rationale": "nothing scaffolding here"},
            "group_rules": lambda call: {
                "groups": [
                    *good_groups(),
                    {
                        "name": "Core records",
                        "slug": "core-records",
                        "rationale": "r",
                        "capability": "platform/records",
                        "ruleIds": ["RULE-001", "RULE-003"],
                    },
                ]
            },
        }
    )
    outcome = run_stage(tmp_path, stub, make_catalog())
    assert outcome.groupings is not None
    assert outcome.groupings.bootstrap is None
    assert outcome.groupings.verification.ok


def test_partition_violations_detected() -> None:
    ids = ["RULE-001", "RULE-002", "RULE-003", "RULE-004"]
    boot = Grouping(
        name="Setup",
        slug="setup",
        capability="platform/foundation",
        ruleIds=["RULE-001", "RULE-002"],
        bootstrap=True,
    )
    dup = Grouping(name="Bad", slug="bad", capability="bad", ruleIds=["RULE-002", "RULE-003"])
    violations = verify_partition([boot, dup], ids, expect_bootstrap=True)
    assert any("both" in v for v in violations)
    assert any("RULE-004" in v and "unassigned" in v for v in violations)

    singleton = Grouping(name="Alone", slug="alone", capability="misc/alone", ruleIds=["RULE-001"])
    assert any(
        "fewer than 2" in v for v in verify_partition([singleton], ["RULE-001"], expect_bootstrap=False)
    )

    unknown = Grouping(name="X", slug="x", capability="x", ruleIds=["RULE-999", "RULE-001", "RULE-002"])
    assert any(
        "unknown" in v for v in verify_partition([unknown], ["RULE-001", "RULE-002"], expect_bootstrap=False)
    )

    assert verify_partition(
        [], ["RULE-001"], expect_bootstrap=False
    )  # empty is structurally checked upstream

    second = Grouping(name="Two", slug="x", capability="x", ruleIds=["RULE-003", "RULE-004"])
    assert any(
        "duplicate slugs" in v for v in verify_partition([unknown, second], ids, expect_bootstrap=False)
    )


def test_bootstrap_must_be_first() -> None:
    boot = Grouping(
        name="Setup",
        slug="setup",
        capability="platform/foundation",
        ruleIds=["RULE-001", "RULE-002"],
        bootstrap=True,
    )
    other = Grouping(name="Other", slug="other", capability="misc/other", ruleIds=["RULE-003", "RULE-004"])
    assert any(
        "must be first" in v
        for v in verify_partition(
            [other, boot], ["RULE-001", "RULE-002", "RULE-003", "RULE-004"], expect_bootstrap=True
        )
    )


def test_repair_loop_fixes_partition(tmp_path: Path) -> None:
    calls = {"n": 0}

    def grouping(call):  # noqa: ANN001
        calls["n"] += 1
        if calls["n"] == 1:  # a partition with a hole
            return {
                "groups": [
                    {
                        "name": "Pricing",
                        "slug": "pricing",
                        "rationale": "r",
                        "capability": "pricing",
                        "ruleIds": ["RULE-002", "RULE-004"],
                    },
                ]
            }
        return {"groups": good_groups()}

    stub = StubRunner(
        {
            "bootstrap_rules": lambda call: {"ruleIds": ["RULE-001", "RULE-003"], "rationale": "r"},
            "group_rules": grouping,
        }
    )
    outcome = run_stage(tmp_path, stub, make_catalog())
    assert outcome.groupings is not None
    assert outcome.groupings.verification.ok
    assert outcome.groupings.verification.attempts == 1
    assert outcome.groupings.verification.fallbackApplied is False


def test_mechanical_fallback_completes_partition(tmp_path: Path) -> None:
    stub = StubRunner(
        {
            "bootstrap_rules": lambda call: {"ruleIds": ["RULE-001"], "rationale": "r"},
            "group_rules": lambda call: {
                "groups": [
                    # a singleton, a group with an unknown id, and RULE-006 never assigned
                    {
                        "name": "Only",
                        "slug": "only",
                        "rationale": "r",
                        "capability": "misc/only",
                        "ruleIds": ["RULE-002"],
                    },
                    {
                        "name": "Pair",
                        "slug": "pair",
                        "rationale": "r",
                        "capability": "misc/pair",
                        "ruleIds": ["RULE-003", "RULE-999"],
                    },
                ]
            },
        }
    )
    outcome = run_stage(tmp_path, stub, make_catalog())
    assert outcome.groupings is not None
    groups = outcome.groupings.groups
    # every rule assigned exactly once
    assigned = [rid for g in groups for rid in g.ruleIds]
    assert sorted(assigned) == [f"RULE-{i:03d}" for i in range(1, 7)]
    assert "RULE-999" not in assigned  # unknown dropped
    assert outcome.groupings.verification.fallbackApplied is True
    assert any(f.code == "W_GROUP_FALLBACK" for f in outcome.findings)


def test_missing_catalog_is_a_finding(tmp_path: Path) -> None:
    source = tmp_path / "src"
    source.mkdir()
    output = tmp_path / "out"
    output.mkdir()
    state = RunStateDoc(runId="r", created="x", system="shop", source=str(source), outputDir=str(output))
    outcome = run_group(
        source=source,
        output_dir=output,
        cfg=Config(),
        runner=StubRunner(),
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )
    assert outcome.groupings is None
    assert any(f.code == "E_CONFIG" for f in outcome.findings)


def test_grouping_chunks_large_catalogs(tmp_path: Path) -> None:
    seen_batches: list[int] = []

    def grouping(call):  # noqa: ANN001
        seen_batches.append(len(json.loads(json.dumps(call.inputs))["ids"]))
        return {"groups": []}

    stub = StubRunner(
        {
            "bootstrap_rules": lambda call: {"ruleIds": [], "rationale": ""},
            "group_rules": grouping,
        }
    )
    outcome = run_stage(tmp_path, stub, make_catalog(n=320))  # > 150 → chunked calls
    # three chunk calls (150+150+20); identical repair attempts replay from the
    # journal instead of re-spawning, so exactly one repair call is ever made
    assert seen_batches == [150, 150, 20, 320]
    # every rule landed in a misc group via fallback
    assert outcome.groupings is not None
    assigned = [rid for g in outcome.groupings.groups for rid in g.ruleIds]
    assert len(assigned) == 320


def test_load_catalog_round_trip(tmp_path: Path) -> None:
    catalog = make_catalog()
    source, _state = prepare(tmp_path, catalog)
    loaded = load_catalog(tmp_path / "out")
    assert [r.ruleId for r in loaded.confirmed] == [r.ruleId for r in catalog.confirmed]
