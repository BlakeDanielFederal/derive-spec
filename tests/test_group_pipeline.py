"""Stage B: bootstrap-first grouping, partition verification, fallback."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import StubRunner, sample_card
from typer.testing import CliRunner

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.cli import app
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
from derive_spec_v2.models.state import RunStateDoc, StageStatus
from derive_spec_v2.state import Journal, StateStore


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
    pair = Grouping(name="Pair", slug="pair", capability="misc/pair", ruleIds=["RULE-002", "RULE-003"])
    assert any(
        "fewer than 2" in v
        for v in verify_partition(
            [singleton, pair], ["RULE-001", "RULE-002", "RULE-003"], expect_bootstrap=False
        )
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


def test_each_grouping_repair_asks_again(tmp_path: Path) -> None:
    """The first reply and the first repair leave the same violations, so the
    second repair used to carry the first one's key and replay its bad reply."""
    bad = {"groups": [reply_group("guards", ["RULE-003"]), reply_group("hours", ["RULE-004"])]}
    good = {"groups": [reply_group("guards", ["RULE-003", "RULE-004"])]}
    asked: list[dict] = []

    def grouping(call):  # noqa: ANN001
        asked.append(dict(call.inputs))
        return bad if len(asked) <= 2 else good

    scripts = {
        "bootstrap_rules": lambda call: {"ruleIds": ["RULE-001", "RULE-002"], "rationale": "r"},
        "group_rules": grouping,
    }
    outcome = run_stage(tmp_path, StubRunner(scripts), make_catalog(4))
    assert len(asked) == 3  # the model passes on its second repair, so it is asked three times
    assert outcome.groupings is not None
    verification = outcome.groupings.verification
    assert (verification.ok, verification.attempts, verification.fallbackApplied) == (True, 2, False)
    assert [(g.slug, g.ruleIds) for g in outcome.groupings.groups[1:]] == [
        ("guards", ["RULE-003", "RULE-004"])
    ]
    # the first call and the first repair keep the inputs they always had
    ids = ["RULE-003", "RULE-004"]
    feedback = "- guards: fewer than 2 rules\n- hours: fewer than 2 rules"
    assert asked == [
        {"ids": ids},
        {"ids": ids, "feedback": feedback},
        {"ids": ids, "feedback": feedback, "attempt": 2},
    ]

    # every attempt is journaled under its own key: a rerun replays all three
    replay = StubRunner(scripts)
    run_group(
        source=tmp_path / "src",
        output_dir=tmp_path / "out",
        cfg=Config(),
        runner=replay,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=RunStateDoc(runId="r", created="x", system="shop", source="s", outputDir="o"),
    )
    assert replay.calls == []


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
    # the three leftovers have three categories: their misc groups merge on, never into setup
    assert_valid_partition(outcome, 6)
    assert groups[0].bootstrap and groups[0].ruleIds == ["RULE-001"]


def reply_group(slug: str, ids: list[str], *, bootstrap: bool = False) -> dict:
    return {
        "name": slug.replace("-", " ").title(),
        "slug": slug,
        "rationale": "r",
        "capability": f"shop/{slug}",
        "ruleIds": ids,
        "bootstrap": bootstrap,
    }


def assert_valid_partition(outcome: GroupOutcome, n: int) -> list[Grouping]:
    assert outcome.groupings is not None
    groups = outcome.groupings.groups
    assigned = [rid for g in groups for rid in g.ruleIds]
    assert sorted(assigned) == [f"RULE-{i:03d}" for i in range(1, n + 1)]  # each exactly once
    assert len({g.slug for g in groups}) == len(groups)
    assert [g.bootstrap for g in groups].count(True) <= 1
    assert not any(g.bootstrap for g in groups[1:])
    assert outcome.groupings.verification.ok, outcome.groupings.verification.violations
    return groups


def test_fallback_suffixes_a_duplicate_slug(tmp_path: Path) -> None:
    stub = StubRunner(
        {
            "bootstrap_rules": lambda call: {"ruleIds": [], "rationale": "none"},
            "group_rules": lambda call: {
                "groups": [
                    reply_group("payroll", ["RULE-001", "RULE-002"]),
                    reply_group("payroll", ["RULE-003", "RULE-004"]),
                ]
            },
        }
    )
    outcome = run_stage(tmp_path, stub, make_catalog(4))
    groups = assert_valid_partition(outcome, 4)
    assert [g.slug for g in groups] == ["payroll", "payroll-2"]
    assert [g.ruleIds for g in groups] == [["RULE-001", "RULE-002"], ["RULE-003", "RULE-004"]]
    assert any(f.code == "W_GROUP_FALLBACK" for f in outcome.findings)


def test_fallback_keeps_the_first_of_a_rule_listed_twice(tmp_path: Path) -> None:
    stub = StubRunner(
        {
            "bootstrap_rules": lambda call: {"ruleIds": [], "rationale": "none"},
            "group_rules": lambda call: {
                "groups": [
                    reply_group("pricing", ["RULE-001", "RULE-003"]),
                    reply_group("orders", ["RULE-002", "RULE-003", "RULE-004"]),
                ]
            },
        }
    )
    outcome = run_stage(tmp_path, stub, make_catalog(4))
    groups = assert_valid_partition(outcome, 4)
    assert [rid for g in groups for rid in g.ruleIds].count("RULE-003") == 1
    assert [g.ruleIds for g in groups] == [["RULE-001", "RULE-003"], ["RULE-002", "RULE-004"]]


def test_fallback_keeps_one_bootstrap_group_first(tmp_path: Path) -> None:
    stub = StubRunner(
        {
            "bootstrap_rules": lambda call: {"ruleIds": [], "rationale": "none"},
            "group_rules": lambda call: {
                "groups": [
                    reply_group("pricing", ["RULE-001", "RULE-002"]),
                    reply_group("setup", ["RULE-003", "RULE-004"], bootstrap=True),
                    reply_group("more-setup", ["RULE-005", "RULE-006"], bootstrap=True),
                ]
            },
        }
    )
    outcome = run_stage(tmp_path, stub, make_catalog(6))
    groups = assert_valid_partition(outcome, 6)
    assert [(g.slug, g.bootstrap) for g in groups] == [
        ("setup", True),
        ("pricing", False),
        ("more-setup", False),
    ]


def test_fallback_never_merges_a_capability_singleton_into_bootstrap(tmp_path: Path) -> None:
    # RULE-002 shares a category with RULE-006 in the bootstrap set: the old
    # category-overlap merge put the feature rule into the setup group
    stub = StubRunner(
        {
            "bootstrap_rules": lambda call: {"ruleIds": ["RULE-001", "RULE-006"], "rationale": "r"},
            "group_rules": lambda call: {
                "groups": [
                    reply_group("only", ["RULE-002"]),
                    reply_group("guards", ["RULE-003", "RULE-004", "RULE-005"]),
                ]
            },
        }
    )
    outcome = run_stage(tmp_path, stub, make_catalog(6))
    groups = assert_valid_partition(outcome, 6)
    assert groups[0].bootstrap and groups[0].ruleIds == ["RULE-001", "RULE-006"]
    assert [(g.slug, g.ruleIds) for g in groups[1:]] == [
        ("guards", ["RULE-002", "RULE-003", "RULE-004", "RULE-005"])
    ]


def test_fallback_merges_the_last_singleton_into_the_previous_group(tmp_path: Path) -> None:
    stub = StubRunner(
        {
            "bootstrap_rules": lambda call: {"ruleIds": ["RULE-001", "RULE-002"], "rationale": "r"},
            "group_rules": lambda call: {
                "groups": [
                    reply_group("guards", ["RULE-003", "RULE-004"]),
                    reply_group("only", ["RULE-005"]),
                ]
            },
        }
    )
    outcome = run_stage(tmp_path, stub, make_catalog(5))
    groups = assert_valid_partition(outcome, 5)
    assert groups[0].ruleIds == ["RULE-001", "RULE-002"]
    assert [(g.slug, g.ruleIds) for g in groups[1:]] == [("guards", ["RULE-003", "RULE-004", "RULE-005"])]


def test_one_rule_bootstrap_selection_spends_no_repair(tmp_path: Path) -> None:
    stub = StubRunner(
        {
            "bootstrap_rules": lambda call: {"ruleIds": ["RULE-001"], "rationale": "core"},
            "group_rules": lambda call: {
                "groups": [reply_group("guards", ["RULE-002", "RULE-003", "RULE-004"])]
            },
        }
    )
    outcome = run_stage(tmp_path, stub, make_catalog(4))
    groups = assert_valid_partition(outcome, 4)
    assert groups[0].bootstrap and groups[0].ruleIds == ["RULE-001"]
    assert sum(1 for call in stub.calls if call.template == "group_rules") == 1
    assert outcome.groupings.verification.attempts == 0
    assert outcome.groupings.verification.fallbackApplied is False
    assert not any(f.code == "W_GROUP_FALLBACK" for f in outcome.findings)


def test_partition_check_exempts_bootstrap_and_a_lone_remainder() -> None:
    boot = Grouping(
        name="Setup", slug="setup", capability="platform/foundation", ruleIds=["RULE-001"], bootstrap=True
    )
    rest = Grouping(name="Rest", slug="rest", capability="shop/rest", ruleIds=["RULE-002", "RULE-003"])
    assert verify_partition([boot, rest], ["RULE-001", "RULE-002", "RULE-003"], expect_bootstrap=True) == []
    # one rule left over after the bootstrap set: nothing to pair it with
    lone = Grouping(name="Lone", slug="lone", capability="shop/lone", ruleIds=["RULE-002"])
    assert verify_partition([boot, lone], ["RULE-001", "RULE-002"], expect_bootstrap=True) == []
    assert verify_partition([lone], ["RULE-002"], expect_bootstrap=False) == []
    # two or more capability rules: a singleton is still a violation
    other = Grouping(name="Other", slug="other", capability="shop/other", ruleIds=["RULE-003"])
    assert any(
        "fewer than 2" in v
        for v in verify_partition(
            [boot, lone, other], ["RULE-001", "RULE-002", "RULE-003"], expect_bootstrap=True
        )
    )


def test_a_residual_violation_fails_the_stage_and_propose_refuses(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    source, state = prepare(tmp_path, make_catalog(4))
    run = tmp_path / "out"
    state.runner = "claude"
    state.extract.status = StageStatus.DONE
    StateStore(run).save(state)
    stub = StubRunner(
        {
            "bootstrap_rules": lambda call: {"ruleIds": ["RULE-001", "RULE-002"], "rationale": "r"},
            "group_rules": lambda call: {"groups": [reply_group("guards", ["RULE-003", "RULE-004"])]},
        }
    )
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    monkeypatch.setattr(
        "derive_spec_v2.group.verify_partition",
        lambda groups, all_ids, *, expect_bootstrap: ["guards: a violation no fallback fixes"],
    )
    cli = CliRunner()

    grouped = cli.invoke(app, ["group", str(run), "--resume", "--json"])
    assert grouped.exit_code == 1, grouped.output
    partition = [f for f in json.loads(grouped.output)["findings"] if f["code"] == "E_GROUP_PARTITION"]
    assert [f["level"] for f in partition] == ["error"]
    assert "guards: a violation no fallback fixes" in partition[0]["message"]
    assert StateStore(run).load().group.status is StageStatus.FAILED

    calls = len(stub.calls)
    proposed = cli.invoke(app, ["propose", str(run), "--resume", "--json"])
    assert proposed.exit_code == 2, proposed.output
    assert any(f["code"] == "E_CONFIG" for f in json.loads(proposed.output)["findings"])
    assert len(stub.calls) == calls  # nothing drafted
    assert not (run / "openspec").exists()
    assert StateStore(run).load().propose.changes == []

    # the propose stage inside `ds2 run` refuses the same way
    rerun = cli.invoke(app, ["run", str(source), "--output", str(run), "--resume", "--json"])
    assert rerun.exit_code == 2, rerun.output
    payload = json.loads(rerun.output)
    assert payload["stages"]["group"] == "failed" and payload["changes"] == []
    assert {"E_GROUP_PARTITION", "E_CONFIG"} <= {f["code"] for f in payload["findings"]}
    assert not any(call.template == "proposal" for call in stub.calls)
    assert not (run / "openspec").exists()

    # --redraft refuses before it removes the named change
    drafted = run / "openspec" / "changes" / "derive-guards" / "proposal.md"
    drafted.parent.mkdir(parents=True)
    drafted.write_text("an earlier draft", encoding="utf-8")
    redraft = cli.invoke(app, ["propose", str(run), "--only", "guards", "--redraft", "--json"])
    assert redraft.exit_code == 2, redraft.output
    assert drafted.read_text(encoding="utf-8") == "an earlier draft"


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
    # three chunk calls (150+150+20), then all three repairs over the whole pool:
    # each repair is its own call, even when the violations repeat
    assert seen_batches == [150, 150, 20, 320, 320, 320]
    # every rule landed in a misc group via fallback
    assert outcome.groupings is not None
    assigned = [rid for g in outcome.groupings.groups for rid in g.ruleIds]
    assert len(assigned) == 320


def test_load_catalog_round_trip(tmp_path: Path) -> None:
    catalog = make_catalog()
    source, _state = prepare(tmp_path, catalog)
    loaded = load_catalog(tmp_path / "out")
    assert [r.ruleId for r in loaded.confirmed] == [r.ruleId for r in catalog.confirmed]
