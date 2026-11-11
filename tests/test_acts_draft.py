"""`ds2 acts draft`: the drafting call, the mechanical checks per act, the store,
the run-level check set, and the CLI (group 2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import StubRunner
from typer.testing import CliRunner

from derive_spec_v2.acts import acts_path, load_acts
from derive_spec_v2.acts.pipeline import TEMPLATE, check_set_dir, draft_call, run_draft
from derive_spec_v2.budgets import Budgets
from derive_spec_v2.cli import app
from derive_spec_v2.config import BudgetsConfig, Config
from derive_spec_v2.extract.catalog import rule_ref
from derive_spec_v2.models.rules import RuleCatalog
from derive_spec_v2.reconcile import catalog_scenario
from derive_spec_v2.runner.base import RunnerResult
from derive_spec_v2.state import Journal, StateStore
from derive_spec_v2.textio import write_text_atomic

RESET = "draft_reset"
MODELS = 'class User(Model):\n    __tablename__ = "users"\n\nfollows = db.Table("user_follows")\n'


def reset_reply(call) -> dict:  # noqa: ANN001
    return {"tables": ["users", "user_follows"], "notes": ""}


def with_reset(scripts: dict) -> StubRunner:
    """A stub that also answers the reset call (add-database-reset-and-act-checks)."""
    return StubRunner({RESET: reset_reply, **scripts})


RATE_LIMITED = RunnerResult(1, "", "API Error: Request rejected (429) · session usage limit", 0.0)


def rule_dict(n: int) -> dict:
    return {
        "name": f"Rule number {n}",
        "category": "Validation",
        "priority": "P1",
        "source": f"app/views.py:{n * 3 - 2}-{n * 3}",
        "plainEnglish": "p",
        "given": "a registered user",
        "when": f"request {n} arrives",
        "then": f"answer {n} is returned",
        "confidence": "High",
        "ruleId": f"RULE-{n:03d}",
        "edgeCases": ["empty body"],
    }


def make_acts_run(parent: Path, rules: int = 3, *, partial: bool = False, declared: bool = True) -> Path:
    """A run with a finished extraction over a small legacy tree: rule N cites
    ``app/views.py`` lines 3N-2..3N, whose middle line is ``if value == N:``."""
    legacy = parent / "legacy"
    (legacy / "app").mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for n in range(1, rules + 1):
        lines += [f"def handler_{n}(value):", f"    if value == {n}:", f"        return {n}"]
    (legacy / "app" / "views.py").write_text("\n".join(lines) + "\n")
    (legacy / "app" / "models.py").write_text(MODELS)
    run = parent / "run"
    (run / "analysis").mkdir(parents=True)
    (run / ".derive-spec").mkdir(parents=True)
    catalog = {
        "system": "legacy",
        "mode": "modules",
        "confirmed": [rule_dict(n) for n in range(1, rules + 1)],
        "dataObjects": [
            {
                "name": "User",
                "source": "app/models.py:1-9",
                "fields": [{"name": "id", "type": "int"}],
                "consumedBy": ["Rule number 1"],
            }
        ],
        "partial": partial,
    }
    if partial:
        for card in catalog["confirmed"]:
            card.pop("ruleId")
    write_text_atomic(run / "analysis" / "rules_result.json", json.dumps(catalog))
    if declared:  # a workspace that declares its legacy database (add-database-reset-and-act-checks D4)
        (run / "openspec").mkdir()
        (run / "openspec" / "config.yaml").write_text("parity:\n  legacyDatabase: legacy_db\n")
    shards = [{"name": "app", "files": ["app/views.py", "app/models.py"]}]
    write_text_atomic(run / "analysis" / "extract-rules.modules.json", json.dumps(shards))
    state = {
        "runId": "run-acts",
        "created": "2026-11-09T10:00:00+00:00",
        "system": "legacy",
        "source": str(legacy),
        "outputDir": str(run),
        "runner": "claude",
        "extract": {"status": "done"},
    }
    write_text_atomic(run / ".derive-spec" / "state.json", json.dumps(state))
    return run


def drafted(ref: str, n: int, **over: object) -> dict:
    act = {
        "ruleRef": ref,
        "steps": [
            {"id": "setup", "method": "POST", "path": "/api/users", "json": {"n": n}},
            {"id": "ask", "method": "GET", "path": f"/api/things/{n}", "compare": True},
        ],
        "expect": [{"at": "ask.status", "op": "equals", "value": 200}],
        "mutation": {"file": "app/views.py", "line": n * 3 - 1, "before": "==", "after": "!="},
    }
    act.update(over)
    return act


def number_of(ref: str) -> int:
    return int(ref.rsplit(" ", 1)[1])


def good_reply(call) -> dict:  # noqa: ANN001
    return {"acts": [drafted(ref, number_of(ref)) for ref in call.inputs["rules"]]}


def draft(run: Path, stub: StubRunner, cfg: Config | None = None, budgets: Budgets | None = None):  # noqa: ANN201
    cfg = cfg or Config()
    state = StateStore(run).load()
    assert state is not None
    catalog = RuleCatalog.model_validate_json((run / "analysis" / "rules_result.json").read_text())
    journal = Journal(run / ".derive-spec" / "journal.jsonl")
    outcome = run_draft(
        source=Path(state.source),
        output_dir=run,
        cfg=cfg,
        runner=stub,
        journal=journal,
        budgets=budgets or Budgets(BudgetsConfig()),
        state=state,
        catalog=catalog,
    )
    return outcome, state


def codes(outcome) -> list[tuple[str, str | None]]:  # noqa: ANN001
    return [(f.code, f.element) for f in outcome.findings]


# -- the call ------------------------------------------------------------------------------


def test_the_call_is_read_only_keyed_on_refs_and_fences_every_card(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 2)
    catalog = RuleCatalog.model_validate_json((run / "analysis" / "rules_result.json").read_text())
    call = draft_call(catalog.confirmed, tmp_path / "legacy", Config())
    assert call.template == TEMPLATE and call.phase == "acts" and call.read_only
    assert call.label == "acts:RULE-001"
    assert call.inputs == {"rules": [rule_ref(r) for r in catalog.confirmed], "interface": "http"}
    fence_lines = [line for line in call.prompt.splitlines() if line.strip() in ("<<<RULE", "RULE>>>")]
    assert fence_lines == ["<<<RULE", "RULE>>>"] * 2
    cards = call.prompt.split("The rules:", 1)[1]
    inside = cards.split("<<<RULE", 1)[1].split("RULE>>>", 1)[0]
    assert "cited lines:" in inside and "if value == 1:" in inside and "edgeCases: empty body" in inside
    assert "{{name}}" in call.prompt  # the reference syntax reaches the model literally


# -- batching, checks, gaps ----------------------------------------------------------------


def test_thirteen_rules_take_three_calls_and_a_second_draft_replays(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 13)
    stub = with_reset({TEMPLATE: good_reply})
    outcome, state = draft(run, stub)
    acts_calls = [c for c in stub.calls if c.template == TEMPLATE]
    assert len(acts_calls) == 3 and [len(c.inputs["rules"]) for c in acts_calls] == [6, 6, 1]
    assert [c.template for c in stub.calls].count(RESET) == 1  # one reset call, after the acts
    assert outcome.counts == {
        "rules": 13,
        "drafted": 13,
        "hand": 0,
        "missing": 0,
        "rejected": 0,
        "mutations": 13,
        "cases": 0,
        "tables": 2,
        "tablesDropped": 0,
    }
    assert outcome.findings == [] and state.acts.status == "done" and state.acts.counts["drafted"] == 13
    stored = load_acts(run)
    assert stored is not None and list(stored.acts) == [f"RULE-{n:03d}" for n in range(1, 14)]
    assert stored.runId == "run-acts" and stored.interface == "http"

    before = acts_path(run).read_bytes()
    acts_path(run).write_text('{"acts": {"RULE-001": {"key": "RULE-001", "hand": "edited"}}}')
    again = with_reset({TEMPLATE: good_reply})
    budgets = Budgets(BudgetsConfig())
    draft(run, again, budgets=budgets)
    assert again.calls == [] and budgets.calls == 0
    assert acts_path(run).read_bytes() == before  # regenerated from the journal: the hand edit is gone


def test_a_rejected_path_drops_one_act_of_six(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 6)

    def reply(call) -> dict:  # noqa: ANN001
        acts = good_reply(call)["acts"]
        acts[3]["steps"][0]["path"] = "https://example.test/api/users"
        return {"acts": acts}

    outcome, state = draft(run, with_reset({TEMPLATE: reply}))
    stored = load_acts(run)
    assert stored is not None and sorted(stored.acts) == [f"RULE-00{n}" for n in (1, 2, 3, 5, 6)]
    assert codes(outcome) == [("W_ACT_REJECTED", "RULE-004")]
    assert "does not start with '/'" in outcome.findings[0].message
    assert (
        outcome.counts["rejected"] == 1 and outcome.counts["missing"] == 1 and state.acts.status == "partial"
    )


def test_a_mutation_outside_the_citation_is_dropped_and_the_act_kept(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 2)

    def reply(call) -> dict:  # noqa: ANN001
        acts = good_reply(call)["acts"]
        acts[0]["mutation"]["line"] = 5  # RULE-001 cites lines 1-3
        return {"acts": acts}

    outcome, _ = draft(run, with_reset({TEMPLATE: reply}))
    stored = load_acts(run)
    assert stored is not None
    first = stored.acts["RULE-001"]
    assert "mutation" not in first and first["steps"] and first["noMutationReason"].startswith("dropped:")
    assert "mutation" in stored.acts["RULE-002"]
    assert codes(outcome) == [("W_ACT_MUTANT_DROPPED", "RULE-001")]


def test_a_hand_answer_is_stored_without_steps(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 2)

    def reply(call) -> dict:  # noqa: ANN001
        refs = call.inputs["rules"]
        return {
            "acts": [
                {"ruleRef": refs[0], "hand": "needs a token signed with the server's secret"},
                drafted(refs[1], 2),
            ]
        }

    outcome, _ = draft(run, with_reset({TEMPLATE: reply}))
    stored = load_acts(run)
    assert stored is not None
    assert stored.acts["RULE-001"] == {
        "key": "RULE-001",
        "hand": "needs a token signed with the server's secret",
    }
    assert codes(outcome) == [("W_ACT_HAND", "RULE-001")] and outcome.counts["hand"] == 1


def test_an_omitted_rule_and_an_exhausted_call_are_missing(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 13)

    def reply(call):  # noqa: ANN001, ANN202
        refs = call.inputs["rules"]
        if number_of(refs[0]) == 7:
            return "no json here"  # every attempt of the second batch fails the schema
        return {"acts": [drafted(ref, number_of(ref)) for ref in refs if number_of(ref) != 2]}

    outcome, state = draft(run, with_reset({TEMPLATE: reply}))
    missing = sorted(element for code, element in codes(outcome) if code == "W_ACT_MISSING")
    assert missing == ["RULE-002"] + [f"RULE-{n:03d}" for n in range(7, 13)]
    stored = load_acts(run)
    assert stored is not None and len(stored.acts) == 6 and "RULE-013" in stored.acts
    assert state.acts.status == "partial" and outcome.counts["missing"] == 7


def test_a_budget_stop_stores_what_it_has(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 13)
    outcome, _ = draft(run, with_reset({TEMPLATE: good_reply}), budgets=Budgets(BudgetsConfig(max_calls=1)))
    stored = load_acts(run)
    assert stored is not None and len(stored.acts) == 6
    found = [code for code, _ in codes(outcome)]
    assert found.count("W_BUDGET_TRUNCATED") == 1 and found.count("W_ACT_MISSING") == 7


def test_an_act_for_a_rule_that_was_not_asked_about_is_ignored(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 1)

    def reply(call) -> dict:  # noqa: ANN001
        return {"acts": [drafted("app/other.py:1-2 | Rule number 9", 9), *good_reply(call)["acts"]]}

    outcome, _ = draft(run, with_reset({TEMPLATE: reply}))
    stored = load_acts(run)
    assert stored is not None and list(stored.acts) == ["RULE-001"] and outcome.findings == []


def test_cases_and_parameters_are_stored(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 1)

    def reply(call) -> dict:  # noqa: ANN001
        act = drafted(call.inputs["rules"][0], 1)
        act["params"] = {"title": "x" * 10}
        act["steps"][1]["json"] = {"title": "{{title}}"}
        act["cases"] = [
            {"id": "at_limit", "why": "100 is allowed", "params": {"title": "x" * 100}},
            {
                "id": "over_limit",
                "why": "101 is rejected",
                "params": {"title": "x" * 101},
                "expect": [{"at": "ask.status", "op": "equals", "value": 422}],
            },
        ]
        return {"acts": [act]}

    outcome, _ = draft(run, with_reset({TEMPLATE: reply}))
    stored = load_acts(run)
    assert stored is not None and [c["id"] for c in stored.acts["RULE-001"]["cases"]] == [
        "at_limit",
        "over_limit",
    ]
    assert outcome.counts["cases"] == 2


# -- outputs -------------------------------------------------------------------------------


def test_the_check_set_exists_before_propose_with_prepares_hashes(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 3)
    outcome, _ = draft(run, with_reset({TEMPLATE: good_reply}))
    parity = check_set_dir(run) / "parity"
    scenarios = json.loads((parity / "scenarios.json").read_text())
    catalog = RuleCatalog.model_validate_json((run / "analysis" / "rules_result.json").read_text())
    assert scenarios["change"] == "legacy-check" and scenarios["system"] == "legacy"
    assert scenarios["scenarios"] == [catalog_scenario(rule) for rule in catalog.confirmed]
    assert (parity / "acts.json").read_bytes() == acts_path(run).read_bytes()
    seed = (parity / "seed.sql").read_text()
    assert "object: User" in seed
    harness = run / ".derive-spec" / "parity" / "harness.py"
    assert 'INTERFACE = "http"' in harness.read_text()
    assert harness in outcome.written and acts_path(run) in outcome.written


def test_a_declared_state_interface_keeps_its_harness_set(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 1, declared=False)
    (run / "openspec").mkdir()
    (run / "openspec" / "config.yaml").write_text("schema: spec-driven\nparity:\n  interface: state\n")
    outcome, _ = draft(run, with_reset({TEMPLATE: good_reply}))
    assert ("W_ACTS_IGNORED", None) in codes(outcome)
    assert not (run / ".derive-spec" / "parity" / "harness.py").exists()
    assert acts_path(run).is_file()


# -- the CLI -------------------------------------------------------------------------------


def invoke(monkeypatch, stub: StubRunner, *args: str):  # noqa: ANN001, ANN201
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    return CliRunner().invoke(app, ["acts", "draft", *args, "--json"])


def test_cli_drafts_and_records_its_invocation(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = make_acts_run(tmp_path, 12)
    result = invoke(monkeypatch, with_reset({TEMPLATE: good_reply}), str(run))
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["drafted"] == 12 and payload["findings"] == []
    stored = load_acts(run)
    assert stored is not None and list(stored.acts) == [f"RULE-{n:03d}" for n in range(1, 13)]
    state = StateStore(run).load()
    assert state is not None and state.runner == "claude"
    assert [(i.command, i.calls) for i in state.invocations] == [("acts draft", 3)]  # 2 act calls + reset
    assert state.acts.status == "done" and state.calls == 3


def test_cli_refuses_a_checkpoint_before_any_call(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = make_acts_run(tmp_path, 2, partial=True)
    stub = with_reset({TEMPLATE: good_reply})
    result = invoke(monkeypatch, stub, str(run))
    assert result.exit_code == 2, result.output
    assert [f["code"] for f in json.loads(result.output)["findings"]] == ["E_EXTRACT_PARTIAL"]
    assert stub.calls == [] and not acts_path(run).exists() and not check_set_dir(run).exists()
    assert not (run / ".derive-spec" / "journal.jsonl").exists()


def test_cli_refuses_a_directory_with_no_run(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    result = invoke(monkeypatch, StubRunner(), str(tmp_path))
    assert result.exit_code == 2 and "E_CONFIG" in result.output


def test_cli_exits_1_on_a_hand_act(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = make_acts_run(tmp_path, 1)
    stub = with_reset(
        {TEMPLATE: lambda call: {"acts": [{"ruleRef": call.inputs["rules"][0], "hand": "a clock"}]}}
    )
    result = invoke(monkeypatch, stub, str(run))
    assert result.exit_code == 1, result.output
    assert [(f["code"], f["element"]) for f in json.loads(result.output)["findings"]] == [
        ("W_ACT_HAND", "RULE-001")
    ]


def test_an_outage_after_the_first_batch_stops_resumable(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = make_acts_run(tmp_path, 13)

    def flaky(call):  # noqa: ANN001, ANN202
        return good_reply(call) if number_of(call.inputs["rules"][0]) == 1 else RATE_LIMITED

    stopped = invoke(monkeypatch, with_reset({TEMPLATE: flaky}), str(run))
    assert stopped.exit_code == 2, stopped.output
    payload = json.loads(stopped.output)
    assert payload["stopped"] == "runner unavailable"
    unavailable = [f for f in payload["findings"] if f["code"] == "E_RUNNER_UNAVAILABLE"]
    assert unavailable and f"ds2 acts draft {run}" in unavailable[0]["message"]
    stored = load_acts(run)
    assert stored is not None and len(stored.acts) == 6  # the answered batch was written
    journal = Journal(run / ".derive-spec" / "journal.jsonl")
    assert journal.stats()["results"] == 1  # nothing journaled for the unanswered call

    healthy = with_reset({TEMPLATE: good_reply})
    done = invoke(monkeypatch, healthy, str(run))
    assert done.exit_code == 0, done.output
    assert len(healthy.calls) == 3 and json.loads(done.output)["drafted"] == 13  # 2 act calls + reset
    state = StateStore(run).load()
    assert state is not None and [i.calls for i in state.invocations][-1] == 3  # 2 act calls + reset


@pytest.mark.parametrize("flag", ["-m"])
def test_an_asked_for_model_wins_and_warns(tmp_path: Path, monkeypatch, flag: str) -> None:  # type: ignore[no-untyped-def]
    run = make_acts_run(tmp_path, 1)
    result = invoke(monkeypatch, with_reset({TEMPLATE: good_reply}), str(run), flag, "other-model")
    assert result.exit_code == 1, result.output
    assert [f["code"] for f in json.loads(result.output)["findings"]] == ["W_CONFIG_CHANGED"]


def test_a_bad_batch_size_is_a_config_error() -> None:
    from pydantic import ValidationError

    from derive_spec_v2.config import ActsConfig

    assert ActsConfig().batch_size == 6
    for bad in (0, 17):
        with pytest.raises(ValidationError):
            ActsConfig(batch_size=bad)


# -- found by verification ---------------------------------------------------------------------


def test_a_mistyped_expectation_location_rejects_that_act_at_draft_time(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 2)

    def reply(call) -> dict:  # noqa: ANN001
        acts = good_reply(call)["acts"]
        acts[1]["expect"] = [{"at": "aks.status", "op": "equals", "value": 200}]
        return {"acts": acts}

    outcome, _ = draft(run, with_reset({TEMPLATE: reply}))
    stored = load_acts(run)
    assert stored is not None and list(stored.acts) == ["RULE-001"]
    assert (
        codes(outcome) == [("W_ACT_REJECTED", "RULE-002")] and "names no step" in outcome.findings[0].message
    )


def test_the_check_sets_seed_names_every_data_object(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 1)
    catalog_path = run / "analysis" / "rules_result.json"
    catalog = json.loads(catalog_path.read_text())
    catalog["dataObjects"].append(
        {
            "name": "Audit",
            "source": "app/audit.py:1-5",
            "fields": [{"name": "id", "type": "int"}],
            "consumedBy": [],
        }
    )
    catalog_path.write_text(json.dumps(catalog))
    draft(run, with_reset({TEMPLATE: good_reply}))
    seed = (check_set_dir(run) / "parity" / "seed.sql").read_text()
    assert "object: User" in seed and "object: Audit" in seed and "seed for legacy-check" in seed


def test_cli_refuses_a_run_with_state_and_no_catalog(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = make_acts_run(tmp_path, 1)
    (run / "analysis" / "rules_result.json").unlink()
    stub = with_reset({TEMPLATE: good_reply})
    result = invoke(monkeypatch, stub, str(run))
    assert result.exit_code == 2 and "E_CONFIG" in result.output and stub.calls == []
    assert not acts_path(run).exists()


# -- add-database-reset-and-act-checks 1: the new checks reach stored acts for free ------------


def uncaptured(ref: str, n: int) -> dict:
    act = drafted(ref, n)
    act["steps"][1]["headers"] = {"Authorization": "Token {{tok}}"}  # nothing captures tok
    return act


def test_one_bad_act_is_rejected_and_the_rest_of_the_reply_kept(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 3)

    def reply(call) -> dict:  # noqa: ANN001
        refs = call.inputs["rules"]
        return {"acts": [drafted(refs[0], 1), uncaptured(refs[1], 2), drafted(refs[2], 3)]}

    outcome, _ = draft(run, with_reset({TEMPLATE: reply}))
    stored = load_acts(run)
    assert stored is not None and sorted(stored.acts) == ["RULE-001", "RULE-003"]
    assert codes(outcome) == [("W_ACT_REJECTED", "RULE-002")] and "{{tok}}" in outcome.findings[0].message


def test_a_run_drafted_before_the_checks_is_rechecked_without_a_call(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = make_acts_run(tmp_path, 2)

    def reply(call) -> dict:  # noqa: ANN001
        refs = call.inputs["rules"]
        return {"acts": [drafted(refs[0], 1), uncaptured(refs[1], 2)]}

    monkeypatch.setattr("derive_spec_v2.acts.pipeline.check_act", lambda act, key="": None)  # an older ds2
    draft(run, with_reset({TEMPLATE: reply}))
    before = load_acts(run)
    assert before is not None and sorted(before.acts) == ["RULE-001", "RULE-002"]
    monkeypatch.undo()
    again = with_reset({TEMPLATE: reply})
    outcome, _ = draft(run, again)
    assert [call for call in again.calls if call.template == TEMPLATE] == []  # replayed from the journal
    stored = load_acts(run)
    assert stored is not None and list(stored.acts) == ["RULE-001"]
    assert stored.acts["RULE-001"] == before.acts["RULE-001"]
    assert codes(outcome) == [("W_ACT_REJECTED", "RULE-002")]
