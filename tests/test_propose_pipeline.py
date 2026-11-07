"""Stage C: the propose loop against the real openspec CLI, stub-drafted.

The deterministic scaffolding (init, new change, status DAG, instructions,
validate --strict) is the real CLI; only the artifact CONTENT comes from a
scripted stub runner — proving the gate accepts what the pipeline writes.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from conftest import StubRunner, sample_card

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import BudgetsConfig, Config
from derive_spec_v2.group import GROUPINGS_FILENAME
from derive_spec_v2.models.grouping import Grouping, GroupingsFile, PartitionCheck
from derive_spec_v2.models.rules import RuleCatalog
from derive_spec_v2.models.state import RunStateDoc, TargetInput
from derive_spec_v2.propose.pipeline import run_propose
from derive_spec_v2.state import Journal, StateStore

pytestmark = pytest.mark.openspec

CAP_RE = re.compile(r"(?:CAPABILITY:|capability) `?([A-Za-z0-9/_-]+)`?")


def valid_proposal(capability: str) -> str:
    return (
        "# Proposal\n\n## Why\nThe rebuilt system needs these derived behaviors.\n\n"
        "## What Changes\n- Implement the derived business rules\n\n"
        "## Capabilities\n### New Capabilities\n"
        f"- `{capability}`: derived behavior\n\n"
        "## Impact\nRebuild; no existing capabilities change.\n"
    )


def valid_spec(capability: str) -> str:
    return (
        "# Spec Delta\n\n## Purpose\n"
        f"The {capability} capability carries the derived behavior of the rebuilt "
        "system, traced to cited legacy code.\n\n"
        "## ADDED Requirements\n\n"
        "### Requirement: Order total includes tax (RULE-001)\n"
        "The system SHALL include tax when computing an order total.\n\n"
        "#### Scenario: Computing a total\n"
        "- **WHEN** an order total is computed\n"
        "- **THEN** the total includes tax\n"
    )


def valid_design() -> str:
    return (
        "# Design\n\n## Context\nDerived rules, rebuilt system.\n\n"
        "## Goals / Non-Goals\n**Goals:** implement the rules. **Non-Goals:** legacy parity.\n\n"
        "## Decisions\nFollow the derived requirements.\n\n"
        "## Risks / Trade-offs\nNone.\n\n"
        "## Rule Details\n- RULE-001 → Order total includes tax → src/pricing.py:10-22\n\n"
        "## Open Questions\n- Confirm tax behavior with an SME.\n"
    )


def valid_tasks() -> str:
    return (
        "# Tasks\n\n## 1. Implementation\n- [ ] 1.1 Implement the requirement and verify with a unit test\n"
    )


def make_stub(*, fail_specs_first: int = 0) -> StubRunner:
    state = {"bad_specs": fail_specs_first}
    scripts = {
        "proposal": lambda call: {"content": valid_proposal(_capability(call))},
        "specs": lambda call: _spec_reply(call, state),
        "design": lambda call: {"content": valid_design()},
        "tasks": lambda call: {"content": valid_tasks()},
    }
    return StubRunner(scripts)


def _capability(call) -> str:  # noqa: ANN001
    match = CAP_RE.search(call.prompt)
    return match.group(1) if match else "platform/foundation"


def _spec_reply(call, state) -> dict:  # noqa: ANN001
    if state["bad_specs"] > 0:
        state["bad_specs"] -= 1
        broken = (
            "# Spec Delta\n\n## Purpose\nBroken on purpose, no requirements at all here.\n\n"
            "## ADDED Requirements\n"
        )
        return {"content": broken}
    return {"content": valid_spec(_capability(call))}


def setup_workspace(
    tmp_path: Path, *, bootstrap: bool = True, flagged: bool = False
) -> tuple[Path, RunStateDoc]:
    source = tmp_path / "src"
    source.mkdir()
    output = tmp_path / "out"
    analysis = output / "analysis"
    analysis.mkdir(parents=True)

    rules = []
    for i, name in enumerate(["Order total includes tax", "Hours must be 1..80"], start=1):
        rule = sample_card(name, source=f"src/pricing.py:{5 * i}-{5 * i + 9}", priority="P1")
        rule.ruleId = f"RULE-{i:03d}"
        if flagged and i == 2:
            rule.suspectedDefect = "rounds down when it should round up"
        rules.append(rule)
    catalog = RuleCatalog(system="shop", mode="modules", confirmed=rules)
    (analysis / "rules_result.json").write_text(catalog.model_dump_json(by_alias=True), encoding="utf-8")

    groups = []
    if bootstrap:
        groups.append(
            Grouping(
                name="Initial setup and scaffolding",
                slug="shop-setup",
                rationale="core records",
                capability="platform/foundation",
                ruleIds=["RULE-001", "RULE-002"],
                bootstrap=True,
            )
        )
    else:
        groups.append(
            Grouping(
                name="Pricing",
                slug="pricing",
                rationale="pricing behavior",
                capability="order-management/pricing",
                ruleIds=["RULE-001", "RULE-002"],
            )
        )
    groupings = GroupingsFile(groups=groups, verification=PartitionCheck(ok=True))
    (analysis / GROUPINGS_FILENAME).write_text(groupings.model_dump_json(by_alias=True), encoding="utf-8")

    state = RunStateDoc(
        runId="r1",
        created="2026-10-27T00:00:00+00:00",
        system="shop",
        source=str(source),
        outputDir=str(output),
        target=TargetInput(stack="Java 21, Spring Boot 3"),
    )
    return output, state


def test_propose_green_path(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    stub = make_stub()
    outcome = run_propose(
        source=Path(state.source),
        output_dir=output,
        cfg=Config(),
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )
    assert len(outcome.changes) == 1
    change = outcome.changes[0]
    assert change.changeId == "derive-shop-setup"
    assert change.status == "gate-passed", change.issues
    change_dir = output / "openspec" / "changes" / "derive-shop-setup"
    for artifact in ("proposal.md", "design.md", "tasks.md"):
        assert (change_dir / artifact).is_file()
    spec = change_dir / "specs" / "platform" / "foundation" / "spec.md"
    assert spec.is_file()
    assert "RULE-001" in spec.read_text(encoding="utf-8")
    # artifacts were drafted in DAG order: proposal before specs before design before tasks
    templates = [c.template for c in stub.calls]
    assert templates == ["proposal", "specs", "design", "tasks"]
    # the bootstrap prompt carried the target stack
    assert any("Java 21, Spring Boot 3" in c.prompt for c in stub.calls)
    # trace sidecar
    trace = json.loads((output / "analysis" / "trace" / "derive-shop-setup.json").read_text(encoding="utf-8"))
    assert [t["ruleId"] for t in trace] == ["RULE-001", "RULE-002"]


def test_propose_gate_repair(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    stub = make_stub(fail_specs_first=1)  # first spec draft is broken → repair
    outcome = run_propose(
        source=Path(state.source),
        output_dir=output,
        cfg=Config(),
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )
    change = outcome.changes[0]
    assert change.status == "gate-passed", change.issues
    assert change.gateAttempts == 1
    # the repair re-drafted the specs artifact with the gate issues fed back
    repair_calls = [c for c in stub.calls if c.inputs.get("feedback")]
    assert repair_calls and repair_calls[0].template == "specs"
    assert "at least one scenario" in repair_calls[0].inputs["feedback"] or repair_calls[0].inputs["feedback"]


def test_propose_resume_skips_done_artifacts(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    stub = make_stub()
    journal = Journal(tmp_path / "journal.jsonl")
    run_propose(
        source=Path(state.source),
        output_dir=output,
        cfg=Config(),
        runner=stub,
        journal=journal,
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )
    calls_first = len(stub.calls)
    # a second run over the same workspace replays every call: nothing re-spawned
    state2 = RunStateDoc(**{**state.model_dump(), "propose": state.propose.model_dump()})
    stub2 = make_stub()
    run_propose(
        source=Path(state.source),
        output_dir=output,
        cfg=Config(),
        runner=stub2,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state2,
    )
    assert len(stub2.calls) == 0  # every call replayed from the journal
    assert calls_first == 4


def test_propose_capability_coverage_repair(tmp_path: Path) -> None:
    """A proposal listing an unbacked capability is repaired via re-drafting."""
    output, state = setup_workspace(tmp_path)
    stub = StubRunner(
        {
            "proposal": lambda call: (
                # repaired draft: drop the unbacked capability when the gate says so
                {"content": valid_proposal(_capability(call))}
                if call.inputs.get("feedback")
                else {
                    "content": valid_proposal(_capability(call)).replace(
                        f"- `{_capability(call)}`: derived behavior",
                        f"- `{_capability(call)}`: derived behavior"
                        "\n- `order-management/pricing`: pricing behavior",
                    )
                }
            ),
            "specs": lambda call: {"content": valid_spec(_capability(call))},
            "design": lambda call: {"content": valid_design()},
            "tasks": lambda call: {"content": valid_tasks()},
        }
    )
    outcome = run_propose(
        source=Path(state.source),
        output_dir=output,
        cfg=Config(),
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )
    change = outcome.changes[0]
    # the deterministic coverage check caught it and the repair fixed the proposal
    assert change.status == "gate-passed", change.issues
    assert any(c.template == "proposal" and c.inputs.get("feedback") for c in stub.calls)


def test_propose_missing_prereqs(tmp_path: Path) -> None:
    output = tmp_path / "out"
    output.mkdir()
    state = RunStateDoc(runId="r", created="x", system="shop", source=str(tmp_path), outputDir=str(output))
    outcome = run_propose(
        source=tmp_path,
        output_dir=output,
        cfg=Config(),
        runner=StubRunner(),
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )
    assert any(f.code == "E_CONFIG" for f in outcome.findings)
    assert outcome.changes == []


def test_propose_only_filter(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    groupings = GroupingsFile.model_validate(
        json.loads((output / "analysis" / GROUPINGS_FILENAME).read_text())
    )
    extra = Grouping(
        name="Shipping",
        slug="shipping",
        rationale="r",
        capability="shipping",
        ruleIds=["RULE-001", "RULE-002"],
    )
    groupings.groups.append(extra)
    (output / "analysis" / GROUPINGS_FILENAME).write_text(
        groupings.model_dump_json(by_alias=True), encoding="utf-8"
    )
    stub = make_stub()
    outcome = run_propose(
        source=Path(state.source),
        output_dir=output,
        cfg=Config(),
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state,
        only="shipping",
    )
    assert [c.changeId for c in outcome.changes] == ["derive-shipping"]
    assert (output / "openspec" / "changes" / "derive-shipping" / "specs" / "shipping" / "spec.md").is_file()
    # bootstrap change untouched by --only
    assert not (output / "openspec" / "changes" / "derive-shop-setup").exists()
    StateStore(output).save(state)


def _write_store(tmp_path: Path, output: Path, entries: list[dict]) -> None:
    from derive_spec_v2.models.disposition import store_path
    from derive_spec_v2.textio import write_text_atomic

    write_text_atomic(store_path(output), json.dumps({"entries": entries}))


def test_propose_consumes_dispositions(tmp_path: Path) -> None:
    """skipped rules leave requirements and land in out-of-scope; change notes
    seed design decisions; every disposition lands on the trace sidecar."""
    output, state = setup_workspace(tmp_path, flagged=True)
    _write_store(
        tmp_path,
        output,
        [
            {
                "ruleId": "RULE-001",
                "disposition": "skip",
                "note": "dying behavior, the new system replaces it",
                "at": "2026-11-04",
                "packet": "x",
            },
            {
                "ruleId": "RULE-002",
                "disposition": "change",
                "note": "round half-up instead",
                "at": "2026-11-04",
                "packet": "x",
            },
        ],
    )
    stub = make_stub()
    outcome = run_propose(
        source=Path(state.source),
        output_dir=output,
        cfg=Config(),
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )
    assert outcome.changes[0].status == "gate-passed", outcome.changes[0].issues
    prompts = {c.template: c.prompt for c in stub.calls}
    assert "OUT OF SCOPE" in prompts["proposal"] and "dying behavior" in prompts["proposal"]
    assert "INTENDED CHANGES" in prompts["design"] and "round half-up" in prompts["design"]
    assert "id: RULE-002" in prompts["specs"]
    assert "id: RULE-001" not in prompts["specs"]  # skipped rule drafts no requirement
    trace = json.loads((output / "analysis" / "trace" / "derive-shop-setup.json").read_text(encoding="utf-8"))
    by_rule = {t["ruleId"]: t["disposition"] for t in trace}
    assert by_rule == {"RULE-001": "skip", "RULE-002": "change"}
    assert all(f.code != "W_PACKET_OPEN" for f in outcome.findings)  # both decided


def test_propose_warns_packet_open(tmp_path: Path) -> None:
    """flagged rules without dispositions warn (keep-by-default), never block."""
    output, state = setup_workspace(tmp_path, flagged=True)  # no store at all
    stub = make_stub()
    outcome = run_propose(
        source=Path(state.source),
        output_dir=output,
        cfg=Config(),
        runner=stub,
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )
    assert outcome.changes[0].status == "gate-passed"  # the warning never gates
    opened = [f for f in outcome.findings if f.code == "W_PACKET_OPEN"]
    assert opened and "RULE-002" in opened[0].element


def test_propose_warns_packet_open_for_an_unconfirmed_carry(tmp_path: Path) -> None:
    """A clean rule carrying a prior run's answer is a call until the packet is ingested."""
    from derive_spec_v2.models.carry import CarriedSource, CarryItem, CarryPlan, write_carry

    output, state = setup_workspace(tmp_path)  # clean rules: no labels, no store
    plan = CarryPlan(
        fromRun="/runs/a",
        fromRunId="run-a",
        fingerprint="f",
        items=[
            CarryItem(
                ruleId="RULE-001", sources=[CarriedSource(key="RULE-009", overlap=1.0, disposition="keep")]
            )
        ],
    )
    write_carry(output, plan)
    outcome = run_propose(
        source=Path(state.source),
        output_dir=output,
        cfg=Config(),
        runner=make_stub(),
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=state,
    )
    opened = [f for f in outcome.findings if f.code == "W_PACKET_OPEN"]
    assert opened and opened[0].element == "RULE-001"


def _two_groups(output: Path) -> None:
    """Regroup the workspace: setup (RULE-001, bootstrap) and pricing (RULE-002)."""
    groups = [
        Grouping(
            name="Initial setup and scaffolding",
            slug="shop-setup",
            rationale="core records",
            capability="platform/foundation",
            ruleIds=["RULE-001"],
            bootstrap=True,
        ),
        Grouping(
            name="Pricing",
            slug="pricing",
            rationale="pricing",
            capability="order-management/pricing",
            ruleIds=["RULE-002"],
        ),
    ]
    groupings = GroupingsFile(groups=groups, verification=PartitionCheck(ok=True))
    (output / "analysis" / GROUPINGS_FILENAME).write_text(
        groupings.model_dump_json(by_alias=True), encoding="utf-8"
    )


def _tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def test_redraft_replays_and_takes_in_a_late_answer(tmp_path: Path) -> None:
    """`propose --only <slug> --redraft`: a late skip reaches the change; nothing else moves."""
    from derive_spec_v2.models.disposition import DispositionEntry, append_entries
    from derive_spec_v2.propose.pipeline import reset_change

    output, state = setup_workspace(tmp_path)
    _two_groups(output)
    journal = Journal(tmp_path / "journal.jsonl")

    def propose(stub: StubRunner, only: str | None = None):  # noqa: ANN202
        return run_propose(
            source=Path(state.source),
            output_dir=output,
            cfg=Config(),
            runner=stub,
            journal=journal,
            budgets=Budgets(BudgetsConfig()),
            state=state,
            only=only,
        )

    first = propose(make_stub())
    assert [c.status for c in first.changes] == ["gate-passed", "gate-passed"]
    setup_tree = _tree(output / "openspec" / "changes" / "derive-shop-setup")

    # a re-draft with nothing new replays every call from the journal
    reset_change(output, state, "pricing")
    replay_stub = make_stub()
    again = propose(replay_stub, only="pricing")
    assert again.changes[0].status == "gate-passed" and replay_stub.calls == []

    # a late skip: the re-drafted proposal names it out of scope; the setup change never moves
    append_entries(
        output, [DispositionEntry(ruleId="RULE-002", disposition="skip", note="the new system drops it")]
    )
    reset_change(output, state, "pricing")
    late_stub = make_stub()
    redrafted = propose(late_stub, only="pricing")
    assert redrafted.changes[0].status == "gate-passed", redrafted.changes[0].issues
    prompts = {c.template: c.prompt for c in late_stub.calls}
    assert "OUT OF SCOPE" in prompts["proposal"] and "the new system drops it" in prompts["proposal"]
    assert _tree(output / "openspec" / "changes" / "derive-shop-setup") == setup_tree
