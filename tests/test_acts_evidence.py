"""The evidence store, `ds2 acts record`, `ds2 acts status`, currency by scenario and
act hash, and the evidence block in `ds2 parity status` (groups 5 and 6.3)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest
from conftest import FakeOpenSpec, StubRunner
from test_acts_draft import TEMPLATE, draft, good_reply, make_acts_run
from test_acts_model import act
from test_acts_prepare import change_acts, legacy_files, prepared_with_acts
from test_handoff import make_target
from test_parity_ledger import prove_all
from typer.testing import CliRunner

from derive_spec_v2.acts import act_hash, acts_path, load_acts, write_acts
from derive_spec_v2.acts.evidence import load_context
from derive_spec_v2.cli import app
from derive_spec_v2.config import ActsConfig, Config
from derive_spec_v2.handoff import run_handoff
from derive_spec_v2.models.acts import Act, ActsFile, stored
from derive_spec_v2.models.disposition import UnreadableStoreError
from derive_spec_v2.models.evidence import (
    EvidenceRecord,
    append_evidence,
    evidence_path,
    latest_evidence,
    load_evidence,
)


def cli(*args: str, stdin: str | None = None) -> tuple[int, dict[str, Any]]:
    result = CliRunner().invoke(app, [*args, "--json"], input=stdin)
    return result.exit_code, json.loads(result.output)


def codes(payload: dict[str, Any]) -> list[tuple[str, str | None]]:
    return [(f["code"], f["element"]) for f in payload["findings"]]


def run_with_acts(tmp_path: Path, rules: int = 3, *, hand: tuple[str, ...] = ()) -> Path:
    """A finished extraction whose rules all have a stored act (``hand`` keys a hand entry)."""
    run = make_acts_run(tmp_path, rules)
    acts = {}
    for n in range(1, rules + 1):
        key = f"RULE-{n:03d}"
        if key in hand:
            acts[key] = {"key": key, "hand": "needs a forged token"}
        else:
            mutation = {"file": "app/views.py", "line": n * 3 - 1, "before": "==", "after": "!="}
            acts[key] = stored(Act.model_validate(act(key=key, mutation=mutation)))
    write_acts(acts_path(run), ActsFile(runId="run-acts", acts=acts))
    return run


def entry(run: Path, key: str, kind: str = "legacy", **over: Any) -> dict:
    """An evidence entry as the harness prints it, for the key's CURRENT scenario and act."""
    ctx, findings = load_context(run)
    assert ctx is not None, findings
    made = {
        "key": key,
        "kind": kind,
        "scenarioHash": ctx.scenarios[key]["hash"],
        "actHash": act_hash(ctx.acts.get(key)),
        "runId": "ev-1",
        "date": "2026-11-09",
    }
    if kind == "legacy":
        made.update(result="holds", reason="", cases=[])
    elif kind == "mutation":
        made.update(result="killed", reason="the outcome changed")
    else:
        made["executed"] = {"app/views.py": []}
    made.update(over)
    return made


def record(run: Path, *entries: dict) -> tuple[int, dict[str, Any]]:
    return cli("acts", "record", "--stdin", str(run), stdin=json.dumps({"evidence": list(entries)}))


def status(run: Path) -> tuple[int, dict[str, Any]]:
    return cli("acts", "status", str(run))


def rows(payload: dict[str, Any]) -> dict[str, dict]:
    return {row["key"]: row for row in payload["rules"]}


# -- the store ------------------------------------------------------------------------------


def test_the_store_appends_and_the_newest_record_wins(tmp_path: Path) -> None:
    assert load_evidence(tmp_path).records == []
    first = EvidenceRecord(key="RULE-001", kind="legacy", result="holds")
    append_evidence(tmp_path, [first, EvidenceRecord(key="RULE-001", kind="mutation", result="killed")])
    append_evidence(tmp_path, [EvidenceRecord(key="RULE-001", kind="legacy", result="contradicts")])
    append_evidence(tmp_path, [])
    store = load_evidence(tmp_path)
    assert len(store.records) == 3
    latest = latest_evidence(store)
    assert latest[("RULE-001", "legacy")].result == "contradicts"
    assert latest[("RULE-001", "mutation")].result == "killed"


def test_an_unreadable_store_raises_and_is_never_appended_to(tmp_path: Path) -> None:
    path = evidence_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text('{"records": [')
    with pytest.raises(UnreadableStoreError) as excinfo:
        load_evidence(tmp_path)
    assert excinfo.value.store == "evidence" and excinfo.value.finding.code == "E_CONFIG"
    with pytest.raises(UnreadableStoreError):
        append_evidence(tmp_path, [EvidenceRecord(key="RULE-001", kind="legacy", result="holds")])
    assert path.read_text() == '{"records": ['


# -- record ---------------------------------------------------------------------------------


def test_a_holds_entry_lands_on_its_rule(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path)
    code, payload = record(run, entry(run, "RULE-002"))
    assert code == 0 and payload == {"recorded": 1, "rejected": 0, "findings": []}
    (stored_record,) = load_evidence(run).records
    assert (stored_record.key, stored_record.kind, stored_record.result) == ("RULE-002", "legacy", "holds")
    assert len(stored_record.scenarioHash) == 64 and len(stored_record.actHash) == 64
    assert (stored_record.runId, stored_record.date) == ("ev-1", "2026-11-09")


def test_an_unknown_rule_is_refused_and_the_rest_recorded(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path)
    code, payload = record(run, entry(run, "RULE-001"), {**entry(run, "RULE-001"), "key": "RULE-999"})
    assert code == 2 and codes(payload) == [("E_ACTS_UNKNOWN", "RULE-999")]
    assert payload["recorded"] == 1 and payload["rejected"] == 1


@pytest.mark.parametrize(
    "over",
    [
        {"result": "same"},
        {"kind": "parity"},
        {"kind": "mutation", "result": "holds"},
        {"kind": "coverage"},
        {"kind": "coverage", "executed": {"app/views.py": ["2"]}},
        {"kind": "coverage", "executed": [1, 2]},
    ],
)
def test_words_outside_the_vocabulary_are_refused(tmp_path: Path, over: dict) -> None:
    run = run_with_acts(tmp_path)
    code, payload = record(run, {**entry(run, "RULE-001"), **over})
    assert code == 2 and codes(payload) == [("E_ACTS_VOCAB", "RULE-001")]
    assert payload["recorded"] == 0 and not evidence_path(run).exists()


@pytest.mark.parametrize("text", ["not json", "[]", '{"verdicts": []}'])
def test_input_that_is_not_evidence_is_refused(tmp_path: Path, text: str) -> None:
    run = run_with_acts(tmp_path)
    code, payload = cli("acts", "record", "--stdin", str(run), stdin=text)
    assert code == 2 and codes(payload) == [("E_ACTS_VOCAB", None)]


def test_a_truncated_store_refuses_a_record(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path)
    good = entry(run, "RULE-001")
    evidence_path(run).write_text('{"records": [{"key": ')
    before = hashlib.sha256(evidence_path(run).read_bytes()).hexdigest()
    code, payload = record(run, good)
    assert code == 2 and codes(payload) == [("E_CONFIG", None)]
    assert "evidence.json" in payload["findings"][0]["message"]
    assert hashlib.sha256(evidence_path(run).read_bytes()).hexdigest() == before
    code, payload = status(run)
    assert code == 2 and codes(payload) == [("E_CONFIG", None)]


def test_evidence_for_an_act_that_already_changed_is_recorded_stale(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path)
    code, payload = record(run, entry(run, "RULE-001", actHash="0" * 64))
    assert code == 1 and codes(payload) == [("W_EVIDENCE_STALE", "RULE-001")] and payload["recorded"] == 1
    assert rows(status(run)[1])["RULE-001"]["legacy"] is None


def test_a_partial_catalog_and_a_plain_directory_are_refused(tmp_path: Path) -> None:
    partial = make_acts_run(tmp_path / "a", 1, partial=True)
    assert codes(status(partial)[1]) == [("E_EXTRACT_PARTIAL", None)]
    (tmp_path / "plain").mkdir()
    code, payload = status(tmp_path / "plain")
    assert code == 2 and codes(payload) == [("E_CONFIG", None)]


# -- coverage (6.3): ds2 decides reached / missed from the citation --------------------------


def test_lines_inside_the_cited_range_reach_the_rule(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path)  # RULE-002 cites app/views.py:4-6
    code, _ = record(run, entry(run, "RULE-002", "coverage", executed={"app/views.py": [1, 5, 6, 40]}))
    assert code == 0
    (stored_record,) = load_evidence(run).records
    assert (stored_record.result, stored_record.hit, stored_record.lines) == ("reached", 2, 3)
    assert stored_record.reason == "2 of 3 cited line(s) executed"
    row = rows(status(run)[1])["RULE-002"]
    assert row["coverage"] == "reached" and row["cited"] == {"hit": 2, "lines": 3}


def test_lines_only_outside_the_range_miss_it(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path)
    record(run, entry(run, "RULE-002", "coverage", executed={"app/views.py": [1, 2, 3, 7], "app/x.py": [5]}))
    (stored_record,) = load_evidence(run).records
    assert (stored_record.result, stored_record.hit, stored_record.lines) == ("missed", 0, 3)
    code, payload = status(run)
    assert code == 1 and ("W_ACT_UNREACHED", "RULE-002") in codes(payload)


def test_a_hit_only_in_another_sighting_is_missed_and_counted(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path)
    catalog_path = run / "analysis" / "rules_result.json"
    catalog = json.loads(catalog_path.read_text())
    catalog["confirmed"][1]["alsoCited"] = ["app/views.py:8-9"]
    catalog_path.write_text(json.dumps(catalog))
    record(run, entry(run, "RULE-002", "coverage", executed={"app/views.py": [8, 9]}))
    (stored_record,) = load_evidence(run).records
    assert stored_record.result == "missed"
    assert stored_record.reason == "0 of 3 cited line(s) executed; 2 line(s) in other sightings"


# -- status ---------------------------------------------------------------------------------


def test_a_run_without_acts_is_clean(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 2)
    code, payload = status(run)
    assert code == 0 and payload["findings"] == []
    assert [(row["key"], row["act"]) for row in payload["rules"]] == [
        ("RULE-001", "none"),
        ("RULE-002", "none"),
    ]
    assert payload["totals"]["acts"] == {"drafted": 0, "hand": 0, "none": 2}


def test_a_contradiction_is_the_headline(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path, 1)
    why = "ask.status equals 422: observed 500"
    record(run, entry(run, "RULE-001", result="contradicts", reason=why))
    code, payload = status(run)
    assert code == 1
    row = rows(payload)["RULE-001"]
    assert row["legacy"] == "contradicts" and row["reasons"]["legacy"] == why
    (finding,) = [f for f in payload["findings"] if f["code"] == "W_LEGACY_CONTRADICTS"]
    assert finding["element"] == "RULE-001" and why in finding["message"]
    assert payload["totals"]["legacy"] == {"holds": 0, "contradicts": 1, "unchecked": 0, "broken": 0}


def test_each_flagged_result_has_its_warning_and_invalid_has_none(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path, 3)
    record(
        run,
        entry(run, "RULE-001", result="broken", reason="step 'a': capture 'token' found no value"),
        entry(run, "RULE-001", "coverage", executed={"app/views.py": [2]}),
        entry(run, "RULE-001", "mutation", result="survived", reason="the outcome did not change"),
        entry(run, "RULE-002"),
        entry(run, "RULE-002", "coverage", executed={"app/views.py": [5]}),
        entry(run, "RULE-002", "mutation", result="invalid", reason="legacy did not answer"),
        entry(run, "RULE-003"),
        entry(run, "RULE-003", "coverage", executed={"app/views.py": [8]}),
        entry(run, "RULE-003", "mutation"),
    )
    code, payload = status(run)
    assert code == 1
    assert codes(payload) == [("W_ACT_BROKEN", "RULE-001"), ("W_ACT_SURVIVED", "RULE-001")]
    assert payload["totals"]["mutation"] == {"killed": 1, "survived": 1, "invalid": 1}
    assert payload["totals"]["coverage"] == {"reached": 3, "missed": 0}
    assert all(row["missing"] == [] for row in payload["rules"])


def test_missing_evidence_is_one_warning_naming_the_rules(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path, 3, hand=("RULE-003",))
    record(run, entry(run, "RULE-001"))
    code, payload = status(run)
    assert code == 1
    assert codes(payload) == [("W_EVIDENCE_MISSING", "RULE-001, RULE-002")]
    found = rows(payload)
    assert found["RULE-001"]["missing"] == ["coverage", "mutation"]
    assert found["RULE-002"]["missing"] == ["legacy", "coverage", "mutation"]
    assert found["RULE-003"]["act"] == "hand" and found["RULE-003"]["missing"] == []


def test_a_hand_act_is_current_by_its_scenario_alone(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path, 1, hand=("RULE-001",))
    made = entry(run, "RULE-001", result="unchecked")
    assert made["actHash"] == ""
    record(run, made, entry(run, "RULE-001", "coverage", executed={"app/views.py": [2]}))
    code, payload = status(run)
    assert code == 0 and rows(payload)["RULE-001"]["legacy"] == "unchecked"
    assert rows(payload)["RULE-001"]["coverage"] == "reached"


def test_a_redrafted_act_makes_its_evidence_stale(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path, 1)
    record(
        run,
        entry(run, "RULE-001"),
        entry(run, "RULE-001", "coverage", executed={"app/views.py": [2]}),
        entry(run, "RULE-001", "mutation"),
    )
    assert status(run)[0] == 0
    store = load_acts(run)
    assert store is not None
    store.acts["RULE-001"]["steps"][0]["path"] = "/api/elsewhere"  # a later draft stored another act
    write_acts(acts_path(run), store)
    code, payload = status(run)
    assert code == 1
    assert codes(payload) == [("W_EVIDENCE_STALE", "RULE-001"), ("W_EVIDENCE_MISSING", "RULE-001")]
    row = rows(payload)["RULE-001"]
    assert row["stale"] == ["legacy", "coverage", "mutation"] and row["mutation"] is None
    assert payload["totals"]["stale"] == 3


def test_a_changed_rule_makes_its_evidence_stale(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path, 1)
    record(run, entry(run, "RULE-001"))
    catalog_path = run / "analysis" / "rules_result.json"
    catalog = json.loads(catalog_path.read_text())
    catalog["confirmed"][0]["then"] = "a different outcome"
    catalog_path.write_text(json.dumps(catalog))
    assert ("W_EVIDENCE_STALE", "RULE-001") in codes(status(run)[1])


def test_no_evidence_text_reaches_a_drafting_prompt(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 3)
    draft(run, StubRunner({TEMPLATE: good_reply}))
    secret = "OBSERVED-LEGACY-VALUE-7f3a jane.doe@example.test"
    code, _ = record(run, entry(run, "RULE-001", result="contradicts", reason=f"ask.body equals 1: {secret}"))
    assert code == 0
    again = StubRunner({TEMPLATE: good_reply})
    draft(run, again, cfg=Config(acts=ActsConfig(batch_size=2)))  # other batches: new prompts
    assert len(again.calls) == 2
    assert not any(secret in call.prompt or "OBSERVED" in call.prompt for call in again.calls)


# -- a handed-off target ---------------------------------------------------------------------


def handed_off_with_acts(tmp_path: Path) -> tuple[Path, Path]:
    run, _ = prepared_with_acts(tmp_path)
    legacy_files(tmp_path)
    target = make_target(tmp_path)
    assert run_handoff(run, target).exit_code == 0
    return run, target


def test_a_target_records_into_its_run_and_reports(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off_with_acts(tmp_path)
    code, payload = record(target, entry(target, "RULE-001"), entry(target, "RULE-002", result="contradicts"))
    assert code == 0 and payload["recorded"] == 2
    assert evidence_path(run).is_file() and not evidence_path(target).exists()
    code, payload = status(target)
    assert code == 1
    assert rows(payload)["RULE-001"]["legacy"] == "holds" and rows(payload)["RULE-001"]["act"] == "drafted"
    assert ("W_LEGACY_CONTRADICTS", "RULE-002") in codes(payload)
    assert rows(status(run)[1]) == rows(payload)  # the run reports its target's keys


def test_editing_the_targets_act_makes_its_evidence_stale(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off_with_acts(tmp_path)
    record(target, entry(target, "RULE-001"))
    assert rows(status(target)[1])["RULE-001"]["legacy"] == "holds"
    path = change_acts(target, "derive-setup")
    document = json.loads(path.read_text())
    document["acts"]["RULE-001"]["steps"][0]["path"] = "/api/corrected"
    path.write_text(json.dumps(document))
    code, payload = status(target)
    assert code == 1 and ("W_EVIDENCE_STALE", "RULE-001") in codes(payload)
    # the run's own store entry is not what counts once handed off
    assert load_acts(run) is not None and rows(payload)["RULE-001"]["legacy"] is None


# -- parity status ---------------------------------------------------------------------------


def parity_status(path: Path) -> tuple[int, dict[str, Any]]:
    return cli("parity", "status", str(path))


def verdict(run: Path, key: str, change: str) -> dict:
    ctx, _ = load_context(run)
    assert ctx is not None
    return {
        "ruleId": key,
        "change": change,
        "verdict": "same",
        "scenarioHash": ctx.scenarios[key]["hash"],
        "runId": "p-1",
        "date": "2026-11-09",
    }


def test_a_same_verdict_from_an_act_that_missed_its_lines(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, _ = prepared_with_acts(tmp_path)
    prove_all(run)
    verdicts = {
        "verdicts": [verdict(run, "RULE-001", "derive-setup"), verdict(run, "RULE-002", "derive-alpha")]
    }
    assert cli("parity", "record", "--stdin", str(run), stdin=json.dumps(verdicts))[0] == 0
    record(
        run,
        entry(run, "RULE-001"),
        entry(run, "RULE-001", "coverage", executed={"modA/core.py": [30]}),  # cites lines 1-2
        entry(run, "RULE-002", "mutation", result="survived"),
    )
    code, payload = parity_status(run)
    assert code == 1
    setup = next(c for c in payload["changes"] if c["change"] == "derive-setup")
    alpha = next(c for c in payload["changes"] if c["change"] == "derive-alpha")
    assert setup["closed"] is True and alpha["closed"] is True  # guards warn; they do not gate
    assert setup["evidence"]["coverage"] == {"reached": 0, "missed": 1}
    assert setup["evidence"]["legacy"]["holds"] == 1 and setup["evidence"]["acts"]["drafted"] == 1
    assert alpha["evidence"]["mutation"]["survived"] == 1
    assert codes(payload) == [("W_ACT_UNREACHED", "RULE-001"), ("W_ACT_SURVIVED", "RULE-002")]
    assert payload["missing"] == 0


def test_a_run_without_acts_reports_parity_as_before(tmp_path: Path, fake: FakeOpenSpec) -> None:
    from test_handoff import make_run

    run = make_run(tmp_path, failed=False)
    code, payload = parity_status(run)
    assert all("evidence" not in change for change in payload["changes"])
    assert not any(f["code"].startswith(("W_ACT", "W_EVIDENCE", "W_LEGACY")) for f in payload["findings"])


# -- the report and `ds2 status` (group 10) ---------------------------------------------------


def test_status_and_the_report_carry_acts_only_when_a_store_exists(tmp_path: Path) -> None:
    bare = make_acts_run(tmp_path / "bare", 2)
    code, payload = cli("status", str(bare))
    assert code == 0 and "acts" not in payload and "sites" not in payload

    run = run_with_acts(tmp_path / "with", 2)
    record(run, entry(run, "RULE-001", result="contradicts", reason="ask.status equals 422: observed 500"))
    code, payload = cli("status", str(run))
    assert code == 0
    assert payload["acts"]["acts"] == {"drafted": 2, "hand": 0, "none": 0}
    assert payload["acts"]["legacy"]["contradicts"] == 1
    assert payload["acts"]["flagged"] == [
        {
            "key": "RULE-001",
            "kind": "legacy",
            "result": "contradicts",
            "reason": "ask.status equals 422: observed 500",
        }
    ]
    assert CliRunner().invoke(app, ["report", str(run)]).exit_code == 0
    report = (run / "PIPELINE_REPORT.md").read_text()
    assert "## Legacy evidence" in report and "- `RULE-001` legacy `contradicts`" in report
    assert "## Decision sites" not in report


def test_status_reports_an_unreadable_evidence_store_not_zero_counts(tmp_path: Path) -> None:
    run = run_with_acts(tmp_path, 1)
    evidence_path(run).write_text("{half")
    code, payload = cli("status", str(run))
    assert code == 2 and "acts" not in payload
    assert [(f["code"], "evidence.json" in f["message"]) for f in payload["findings"]] == [("E_CONFIG", True)]


# -- group 13 (D23): a change legacy contradicts is held, not next ----------------------------


def next_and_held(run: Path) -> tuple[str | None, list | None]:
    _, payload = parity_status(run)
    return payload["next"], payload.get("held")


def test_a_contradicted_change_is_held_and_the_following_one_is_next(
    tmp_path: Path, fake: FakeOpenSpec
) -> None:
    run, _ = prepared_with_acts(tmp_path)
    assert next_and_held(run) == ("derive-setup", None)  # the bootstrap change leads; nothing is held
    record(run, entry(run, "RULE-001", result="contradicts", reason="ask.status equals 422: observed 500"))
    code, payload = parity_status(run)
    assert code == 1
    assert payload["next"] == "derive-alpha"
    assert payload["held"] == [{"change": "derive-setup", "keys": ["RULE-001"]}]
    setup = next(c for c in payload["changes"] if c["change"] == "derive-setup")
    assert setup["closed"] is False and setup["missing"] == ["RULE-001"]  # computed as before
    assert ("W_LEGACY_CONTRADICTS", "RULE-001") in codes(payload)


def test_every_change_held_leaves_no_next(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, _ = prepared_with_acts(tmp_path)
    record(run, entry(run, "RULE-001", result="contradicts"), entry(run, "RULE-002", result="contradicts"))
    assert next_and_held(run) == (
        None,
        [{"change": "derive-setup", "keys": ["RULE-001"]}, {"change": "derive-alpha", "keys": ["RULE-002"]}],
    )


def test_act_problems_do_not_hold_a_change(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, _ = prepared_with_acts(tmp_path)
    record(
        run,
        entry(run, "RULE-001", result="broken", reason="step 'a': capture 'token' found no value"),
        entry(run, "RULE-001", "coverage", executed={"modA/core.py": [30]}),
        entry(run, "RULE-001", "mutation", result="survived"),
    )
    assert next_and_held(run) == ("derive-setup", None)


def test_a_stale_contradiction_does_not_hold_a_change(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, _ = prepared_with_acts(tmp_path)
    record(run, entry(run, "RULE-001", result="contradicts"))
    assert next_and_held(run)[0] == "derive-alpha"
    store = load_acts(run)
    assert store is not None
    store.acts["RULE-001"]["steps"][0]["path"] = "/api/corrected"  # the act was corrected and re-drafted
    write_acts(acts_path(run), store)
    from derive_spec_v2.parity import load_run, prepare

    ctx, _ = load_run(run)
    assert ctx is not None
    prepare(ctx)
    assert next_and_held(run) == ("derive-setup", None)


def test_a_run_without_evidence_has_no_held_key(tmp_path: Path, fake: FakeOpenSpec) -> None:
    from test_handoff import make_run

    run = make_run(tmp_path, failed=False)
    _, payload = parity_status(run)
    assert payload["next"] == "derive-setup" and "held" not in payload
