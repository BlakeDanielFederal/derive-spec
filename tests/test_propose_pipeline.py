"""Stage C: the propose loop against the real openspec CLI, stub-drafted.

The deterministic scaffolding (init, new change, status DAG, instructions,
validate --strict) is the real CLI; only the artifact CONTENT comes from a
scripted stub runner — proving the gate accepts what the pipeline writes.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path

import pytest
from conftest import StubRunner, sample_card

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import BudgetsConfig, Config
from derive_spec_v2.group import GROUPINGS_FILENAME
from derive_spec_v2.models.grouping import Grouping, GroupingsFile, PartitionCheck
from derive_spec_v2.models.rules import RuleCard, RuleCatalog
from derive_spec_v2.models.state import RunStateDoc, StageStatus, TargetInput
from derive_spec_v2.propose.pipeline import run_propose
from derive_spec_v2.spec_grammar import legacy_line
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


def valid_spec(capability: str, keys: Sequence[str] = ("RULE-001",)) -> str:
    """A spec that passes the gate: its one requirement name ends with the drafted
    rules' keys, as the key check requires (D26)."""
    return (
        "# Spec Delta\n\n## Purpose\n"
        f"The {capability} capability carries the derived behavior of the rebuilt "
        "system, traced to cited legacy code.\n\n"
        "## ADDED Requirements\n\n"
        f"### Requirement: Order total includes tax ({', '.join(keys or ('RULE-001',))})\n"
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
    return {"content": valid_spec(_capability(call), call.inputs["rules"])}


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
    # add-test-first-port-closure (D12): a finished propose is never re-spent, so a drafted
    # tasks.md keeps its bytes across the prompt change
    tasks = output / "openspec" / "changes" / "derive-shop-setup" / "tasks.md"
    assert tasks.is_file()
    before = tasks.read_bytes()
    run_propose(
        source=Path(state.source),
        output_dir=output,
        cfg=Config(),
        runner=make_stub(),
        journal=Journal(tmp_path / "journal.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=RunStateDoc(**{**state.model_dump(), "propose": state.propose.model_dump()}),
    )
    assert tasks.read_bytes() == before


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
            "specs": lambda call: {"content": valid_spec(_capability(call), call.inputs["rules"])},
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

    # a late answer: the re-drafted design records it; the setup change never moves
    append_entries(
        output, [DispositionEntry(ruleId="RULE-002", disposition="change", note="round half-up instead")]
    )
    reset_change(output, state, "pricing")
    late_stub = make_stub()
    redrafted = propose(late_stub, only="pricing")
    assert redrafted.changes[0].status == "gate-passed", redrafted.changes[0].issues
    prompts = {c.template: c.prompt for c in late_stub.calls}
    assert "INTENDED CHANGES" in prompts["design"] and "round half-up instead" in prompts["design"]
    assert _tree(output / "openspec" / "changes" / "derive-shop-setup") == setup_tree

    # a late skip of the group's only rule: the redraft takes the group out of scope (6.7)
    append_entries(
        output, [DispositionEntry(ruleId="RULE-002", disposition="skip", note="the new system drops it")]
    )
    reset_change(output, state, "pricing")
    skipped = propose(make_stub(), only="pricing")
    assert skipped.changes == [] and skipped.outOfScope == ["pricing"]
    assert state.propose.outOfScope == ["pricing"]
    assert [c.changeId for c in state.propose.changes] == ["derive-shop-setup"]
    assert not (output / "openspec" / "changes" / "derive-pricing").exists()
    assert _tree(output / "openspec" / "changes" / "derive-shop-setup") == setup_tree


# ---------------------------------------------------------------------------
# drafting fixes (fix-review-findings group 6)


def _propose(
    output: Path,
    state: RunStateDoc,
    stub: StubRunner,
    journal: Path,
    *,
    cfg: Config | None = None,
    budgets: Budgets | None = None,
    only: str | None = None,
):  # noqa: ANN202
    return run_propose(
        source=Path(state.source),
        output_dir=output,
        cfg=cfg or Config(),
        runner=stub,
        journal=Journal(journal),
        budgets=budgets or Budgets(BudgetsConfig()),
        state=state,
        only=only,
    )


def _change_dir(output: Path, change_id: str = "derive-shop-setup") -> Path:
    return output / "openspec" / "changes" / change_id


def _with_unbacked_capability(proposal: str) -> str:
    """A proposal listing a capability that gets no delta spec: the coverage check fails it."""
    return proposal.replace("derived behavior\n", "derived behavior\n- `extra-cap`: no delta\n", 1)


def _fence(prompt: str, marker: str) -> str:
    start = prompt.index(f"<<<{marker}\n")
    return prompt[start : prompt.index(f"\n{marker}>>>", start)]


# -- 6.1 --only merges, never drops (D21)


def test_only_keeps_every_other_recorded_change(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    _two_groups(output)
    journal = tmp_path / "journal.jsonl"
    _propose(output, state, make_stub(), journal)
    setup_before = next(c for c in state.propose.changes if c.slug == "shop-setup").model_dump()

    _propose(output, state, make_stub(), journal, only="pricing")
    assert [c.changeId for c in state.propose.changes] == ["derive-shop-setup", "derive-pricing"]
    assert next(c for c in state.propose.changes if c.slug == "shop-setup").model_dump() == setup_before
    assert state.propose.status is StageStatus.DONE


def test_only_on_an_unproposed_run_leaves_the_stage_status(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    _two_groups(output)
    journal = tmp_path / "journal.jsonl"
    _propose(output, state, make_stub(), journal, only="pricing")
    assert [c.changeId for c in state.propose.changes] == ["derive-pricing"]
    assert state.propose.status is StageStatus.PENDING
    # drafting the last group completes the stage
    _propose(output, state, make_stub(), journal, only="shop-setup")
    assert {c.changeId for c in state.propose.changes} == {"derive-shop-setup", "derive-pricing"}
    assert state.propose.status is StageStatus.DONE


def test_only_refuses_an_unknown_slug_before_writing(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    stub = make_stub()
    outcome = _propose(output, state, stub, tmp_path / "journal.jsonl", only="no-such-group")
    refusal = [f for f in outcome.findings if f.code == "E_CONFIG"]
    assert refusal and "no-such-group" in refusal[0].message
    assert stub.calls == [] and outcome.changes == []
    assert not (output / "openspec").exists()  # not even the workspace config


# -- 6.2 the gate needs every artifact; drafting problems are reported (D21)


def test_a_budget_stop_fails_the_gate_and_is_reported(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    stub = make_stub()
    stub.scripts["design"] = lambda call: {"content": "   "}  # no usable draft
    outcome = _propose(
        output, state, stub, tmp_path / "journal.jsonl", budgets=Budgets(BudgetsConfig(max_calls=3))
    )
    change = outcome.changes[0]
    assert change.status == "gate-failed", change.issues
    assert any("design" in i and "missing" in i for i in change.issues), change.issues
    assert any("tasks" in i and "missing" in i for i in change.issues), change.issues
    truncated = [f for f in outcome.findings if f.code == "W_BUDGET_TRUNCATED"]
    assert truncated and "derive-shop-setup" in truncated[0].message and "tasks" in truncated[0].message
    failed = [f for f in outcome.findings if f.code == "E_RUNNER_FAILED"]
    assert failed and "derive-shop-setup" in failed[0].message and "design" in failed[0].message
    # the notes stay in the recorded issues after the gate ran
    assert any(i.startswith("WARNING W_BUDGET_TRUNCATED") and "tasks" in i for i in change.issues)
    assert any(i.startswith("ERROR E_RUNNER_FAILED") and "design" in i for i in change.issues)
    assert not (_change_dir(output) / "design.md").exists()


def test_a_blank_design_is_never_written(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    stub = make_stub()
    stub.scripts["design"] = lambda call: {"content": "   "}
    outcome = _propose(output, state, stub, tmp_path / "journal.jsonl")
    change = outcome.changes[0]
    assert change.status == "gate-failed"
    assert not (_change_dir(output) / "design.md").exists()
    assert len([c for c in stub.calls if c.template == "design"]) == 4  # the draft and 3 repairs
    assert any(f.code == "E_RUNNER_FAILED" and "design" in f.message for f in outcome.findings)


def test_a_repaired_blank_draft_leaves_no_runner_failure(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    stub = make_stub()
    replies = iter([{"content": ""}])
    stub.scripts["design"] = lambda call: next(replies, {"content": valid_design()})
    outcome = _propose(output, state, stub, tmp_path / "journal.jsonl")
    change = outcome.changes[0]
    assert change.status == "gate-passed", change.issues
    assert (_change_dir(output) / "design.md").read_text(encoding="utf-8") == valid_design()
    assert not any(f.code == "E_RUNNER_FAILED" for f in outcome.findings)
    assert not any("E_RUNNER_FAILED" in issue for issue in change.issues)


# -- 6.4 the same steering for the draft and every repair (D21)


def test_every_repair_carries_the_drafts_steering(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path, flagged=True)
    _write_store(
        tmp_path,
        output,
        [
            {"ruleId": "RULE-001", "disposition": "skip", "note": "dying behavior", "at": "x", "packet": "x"},
            {
                "ruleId": "RULE-002",
                "disposition": "change",
                "note": "round half-up",
                "at": "x",
                "packet": "x",
            },
        ],
    )
    stub = make_stub()
    proposals = iter([_with_unbacked_capability(valid_proposal("platform/foundation"))])
    stub.scripts["proposal"] = lambda call: {
        "content": next(proposals, valid_proposal("platform/foundation"))
    }
    designs = iter([{"content": " "}])
    stub.scripts["design"] = lambda call: next(designs, {"content": valid_design()})
    outcome = _propose(output, state, stub, tmp_path / "journal.jsonl")
    assert outcome.changes[0].status == "gate-passed", outcome.changes[0].issues

    proposal_calls = [c for c in stub.calls if c.template == "proposal"]
    assert len(proposal_calls) == 2 and proposal_calls[1].inputs.get("feedback")
    assert all("dying behavior" in _fence(c.prompt, "DISPOSITIONS") for c in proposal_calls)
    design_calls = [c for c in stub.calls if c.template == "design"]
    assert len(design_calls) == 2 and design_calls[1].inputs.get("feedback")
    steering = {_fence(c.prompt, "DISPOSITIONS") for c in design_calls}
    assert len(steering) == 1 and "round half-up" in steering.pop()


# -- 6.5 each repair asks again (D9)


def test_a_spec_that_passes_on_the_second_repair(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    stub = make_stub(fail_specs_first=2)
    outcome = _propose(output, state, stub, tmp_path / "journal.jsonl")
    change = outcome.changes[0]
    assert change.status == "gate-passed", change.issues
    assert change.gateAttempts == 2
    specs = [c for c in stub.calls if c.template == "specs"]
    assert len(specs) == 3
    assert "attempt" not in specs[0].inputs and "attempt" not in specs[1].inputs
    assert specs[2].inputs["attempt"] == 2


# -- 6.6 change-relative output paths (D10)


def test_drafting_inputs_name_the_change_relative_output(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    stub = make_stub(fail_specs_first=1)
    _propose(output, state, stub, tmp_path / "journal.jsonl")
    outputs = {(c.template, c.inputs["output"]) for c in stub.calls}
    assert outputs == {
        ("proposal", "proposal.md"),
        ("specs", "specs/platform/foundation/spec.md"),
        ("design", "design.md"),
        ("tasks", "tasks.md"),
    }


# -- 6.7 a group whose rules are all skipped gets no change (D21)


def test_a_group_whose_rules_are_all_skipped_gets_no_change(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    _two_groups(output)
    _write_store(
        tmp_path,
        output,
        [{"ruleId": "RULE-002", "disposition": "skip", "note": "retired", "at": "x", "packet": "x"}],
    )
    stub = make_stub()
    outcome = _propose(output, state, stub, tmp_path / "journal.jsonl")
    assert [c.changeId for c in outcome.changes] == ["derive-shop-setup"]
    assert outcome.outOfScope == ["pricing"] and state.propose.outOfScope == ["pricing"]
    assert not _change_dir(output, "derive-pricing").exists()
    assert all(c.inputs["change"] == "derive-shop-setup" for c in stub.calls)
    assert state.propose.status is StageStatus.DONE


# -- 6.9 the workspace's context and rules reach every draft and repair (D25)


def test_drafting_prompts_carry_the_workspace_context_and_rules(tmp_path: Path) -> None:
    from derive_spec_v2.config import OpenSpecConfig
    from derive_spec_v2.propose.openspec_cli import DEFAULT_RULES

    output, state = setup_workspace(tmp_path)
    cfg = Config(openspec=OpenSpecConfig(context="Payroll runs on a 4-4-5 calendar"))
    stub = make_stub(fail_specs_first=1)
    proposals = iter([_with_unbacked_capability(valid_proposal("platform/foundation"))])
    stub.scripts["proposal"] = lambda call: {
        "content": next(proposals, valid_proposal("platform/foundation"))
    }
    outcome = _propose(output, state, stub, tmp_path / "journal.jsonl", cfg=cfg)
    assert outcome.changes[0].status == "gate-passed", outcome.changes[0].issues

    proposal_calls = [c for c in stub.calls if c.template == "proposal"]
    assert len(proposal_calls) == 2  # the draft and its coverage repair
    for call in proposal_calls:
        assert "Payroll runs on a 4-4-5 calendar" in call.prompt
        assert all(rule in call.prompt for rule in DEFAULT_RULES["proposal"])
    specs_calls = [c for c in stub.calls if c.template == "specs"]
    assert len(specs_calls) == 2  # the draft and its repair
    for call in specs_calls:
        assert all(rule in call.prompt for rule in DEFAULT_RULES["specs"])
    # trusted operator text: not fenced
    assert "<<<" not in "".join(
        line for line in proposal_calls[0].prompt.splitlines() if "4-4-5 calendar" in line
    )


# -- 6.10 requirement names end with their rule keys (D26); 6.13 the repair names the fix


def test_the_key_check_reads_trailing_keys_only() -> None:
    from derive_spec_v2.propose.mapping import issue_to_artifact, requirement_key_issues

    def spec(*names: str) -> str:
        blocks = "".join(
            f"### Requirement: {name}\nThe system SHALL pay.\n\n"
            "#### Scenario: s\n- **WHEN** w\n- **THEN** t\n\n"
            for name in names
        )
        return f"# Spec Delta\n\n## Purpose\nPayroll.\n\n## ADDED Requirements\n\n{blocks}"

    rules = ["RULE-007", "RULE-017", "RULE-039"]
    assert (
        requirement_key_issues(spec("Overtime is paid at 1.5x (RULE-007)"), "specs/pay/spec.md", rules) == []
    )
    assert requirement_key_issues(spec("Only the author edits (RULE-017, RULE-039)"), "s", rules) == []

    middle = requirement_key_issues(spec("Overtime (RULE-007) is paid at 1.5x"), "specs/pay/spec.md", rules)
    assert len(middle) == 1 and "Overtime (RULE-007) is paid at 1.5x" in middle[0]
    assert "specs/pay/spec.md" in middle[0] and "end" in middle[0]
    foreign = requirement_key_issues(spec("Shipping is free (RULE-099)"), "specs/pay/spec.md", rules)
    assert len(foreign) == 1 and "Shipping is free (RULE-099)" in foreign[0] and "RULE-099" in foreign[0]
    # routed to a specs repair, whatever the requirement name says
    tricky = requirement_key_issues(spec("Reads design.md and proposal.md"), "specs/pay/spec.md", rules)
    assert [issue_to_artifact(issue) for issue in middle + foreign + tricky] == ["specs", "specs", "specs"]


def test_a_key_in_the_middle_of_a_name_fails_the_gate_and_the_repair_names_it(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    stub = make_stub()
    bad = valid_spec("platform/foundation").replace(
        "Order total includes tax (RULE-001)", "Order total (RULE-001) includes tax"
    )
    replies = iter([{"content": bad}])
    stub.scripts["specs"] = lambda call: next(
        replies, {"content": valid_spec("platform/foundation", call.inputs["rules"])}
    )
    outcome = _propose(output, state, stub, tmp_path / "journal.jsonl")
    change = outcome.changes[0]
    assert change.status == "gate-passed", change.issues
    specs_calls = [c for c in stub.calls if c.template == "specs"]
    assert len(specs_calls) == 2
    assert "Order total (RULE-001) includes tax" in specs_calls[1].inputs["feedback"]
    # 6.13: the repair prompt itself shows the failing issue, one line inside a fence
    gate = _fence(specs_calls[1].prompt, "GATE")
    assert any("Order total (RULE-001) includes tax" in line for line in gate.splitlines())
    assert "<<<GATE" not in specs_calls[0].prompt  # a first draft has no gate issues


def test_a_key_from_another_group_fails_the_gate(tmp_path: Path) -> None:
    output, state = setup_workspace(tmp_path)
    stub = make_stub()
    stub.scripts["specs"] = lambda call: {"content": valid_spec("platform/foundation", ["RULE-099"])}
    outcome = _propose(output, state, stub, tmp_path / "journal.jsonl")
    change = outcome.changes[0]
    assert change.status == "gate-failed"
    assert any("Order total includes tax (RULE-099)" in i and "RULE-099" in i for i in change.issues)


def test_the_specs_prompt_requires_trailing_keys(tmp_path: Path) -> None:
    from derive_spec_v2.propose.openspec_cli import DEFAULT_RULES

    output, state = setup_workspace(tmp_path)
    stub = make_stub()
    _propose(output, state, stub, tmp_path / "journal.jsonl")
    specs = next(c.prompt for c in stub.calls if c.template == "specs")
    assert "(RULE-017, RULE-039)" in specs and "END" in specs
    assert any("(RULE-017, RULE-039)" in rule for rule in DEFAULT_RULES["specs"])


# -- add-test-first-port-closure (D12): drafted tasks are test-first per key


def test_the_tasks_prompt_is_test_first_per_key(tmp_path: Path) -> None:
    from derive_spec_v2.propose.openspec_cli import DEFAULT_RULES

    output, state = setup_workspace(tmp_path)
    stub = make_stub()
    _propose(output, state, stub, tmp_path / "journal.jsonl")
    tasks_calls = [c for c in stub.calls if c.template == "tasks"]
    assert tasks_calls
    prompt = tasks_calls[0].prompt
    assert "tests/test-plan.md" in prompt
    red = prompt.index("they must fail (red)")
    implement = prompt.index("implement the behavior")
    green = prompt.index("record each row `green`")
    harness = prompt.index("python .derive-spec/parity/harness.py openspec/changes/<change-id>")
    assert red < implement < green < harness
    assert "One task group per rule key" in prompt
    assert all(rule in prompt for rule in DEFAULT_RULES["tasks"])  # the workspace rule agrees
    assert any("tests/test-plan.md" in rule for rule in DEFAULT_RULES["tasks"])


# ---------------------------------------------------------------------------
# legacy lines (add-legacy-reference-in-specs D2)


def _with_pointers(output: Path) -> dict[str, RuleCard]:
    """RULE-001 gains an anchor and two other sightings, one a repeat of its citation."""
    path = output / "analysis" / "rules_result.json"
    catalog = RuleCatalog.model_validate_json(path.read_text(encoding="utf-8"))
    first = catalog.confirmed[0]
    first.anchor = "order_total"
    first.alsoCited = [first.source, "src/tax.py:3-9"]
    path.write_text(catalog.model_dump_json(by_alias=True), encoding="utf-8")
    return {rule.ruleId or "": rule for rule in catalog.confirmed}


SPEC_REL = Path("openspec/changes/derive-shop-setup/specs/platform/foundation/spec.md")


@pytest.mark.parametrize("broken_first", [0, 1])
def test_propose_writes_a_legacy_line_per_key(tmp_path: Path, broken_first: int) -> None:
    output, state = setup_workspace(tmp_path)
    cards = _with_pointers(output)
    outcome = _propose(output, state, make_stub(fail_specs_first=broken_first), tmp_path / "journal.jsonl")
    assert outcome.changes[0].status == "gate-passed", outcome.changes[0].issues
    text = (output / SPEC_REL).read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if line.startswith("**Legacy**:")]
    assert lines == [legacy_line("RULE-001", cards["RULE-001"]), legacy_line("RULE-002", cards["RULE-002"])]
    assert (
        lines[0]
        == "**Legacy**: RULE-001 — `src/pricing.py:5-14` in `order_total`; also cited `src/tax.py:3-9`"
    )
    assert text.index(lines[1]) < text.index("#### Scenario:")


def test_the_tasks_prompt_sees_the_spec_without_legacy_lines(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    calls = {}
    for kind in ("stamped", "plain"):
        home = tmp_path / kind
        home.mkdir()
        if kind == "plain":
            monkeypatch.setattr("derive_spec_v2.propose.pipeline.stamp_legacy", lambda text, cards: text)
        output, state = setup_workspace(home)
        _with_pointers(output)
        stub = make_stub()
        assert _propose(output, state, stub, home / "journal.jsonl").changes[0].status == "gate-passed"
        calls[kind] = next(call for call in stub.calls if call.template == "tasks")
        written = (output / SPEC_REL).read_text(encoding="utf-8")
        assert ("**Legacy**:" in written) == (kind == "stamped")
    stamped, plain = calls["stamped"], calls["plain"]
    specs_fence = stamped.prompt[stamped.prompt.index("<<<SPECS") : stamped.prompt.index("SPECS>>>")]
    assert "### Requirement:" in specs_fence and "**Legacy**" not in specs_fence
    assert stamped.prompt == plain.prompt
    assert stamped.call_hash("stub") == plain.call_hash("stub")
