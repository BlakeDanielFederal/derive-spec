"""`ds2 packet items`: the packet's questions as data (add-ds2-skills D4)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from test_acts_evidence import entry, record, run_with_acts
from test_carry import flask_pair
from test_packet import make_run
from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.group import GROUPINGS_FILENAME
from derive_spec_v2.models.carry import carry_path
from derive_spec_v2.models.disposition import DispositionEntry, append_entries
from derive_spec_v2.models.evidence import evidence_path
from derive_spec_v2.packet import build_packet, packet_items
from derive_spec_v2.packet.carry import build_carry

ITEM_ID = re.compile(r"<!-- ds2:item:(\S+) begin -->")


def cli(*args: str) -> tuple[int, dict[str, Any]]:
    result = CliRunner().invoke(app, [*args, "--json"])
    return result.exit_code, json.loads(result.output)


def snapshot(root: Path) -> dict[str, tuple[bytes, int]]:
    return {str(p): (p.read_bytes(), p.stat().st_mtime_ns) for p in sorted(root.rglob("*")) if p.is_file()}


def flag_lines(packet: str, key: str) -> list[str]:
    start = packet.index(f"<!-- ds2:item:{key} begin -->")
    block = packet[start : packet.index(f"<!-- ds2:item:{key} end -->", start)]
    flags = [line for line in block.splitlines() if "Needs a person:" in line]
    return [line.split("**", 1)[1].rsplit("**", 1)[0] for line in flags]


def test_items_match_the_packet(tmp_path: Path) -> None:
    run = make_run(tmp_path / "run")
    append_entries(run, [DispositionEntry(ruleId="RULE-001", disposition="keep")])  # an answered clean rule
    before = snapshot(run)
    payload, findings = packet_items(run)
    assert payload is not None and findings == []
    assert snapshot(run) == before  # reads only

    packet, _ = build_packet(run)
    assert packet is not None
    ids = [i for i in ITEM_ID.findall(packet) if not i.startswith("BULK:")]
    assert [item["key"] for item in payload["items"]] == ids
    for item in payload["items"]:
        assert item["labels"] == flag_lines(packet, item["key"])
    assert payload["clean"] == {"payroll": []}
    by_key = {item["key"]: item for item in payload["items"]}
    assert by_key["RULE-001"]["disposition"] == {"disposition": "keep", "note": ""}
    assert by_key["RULE-001"]["needsCall"] is False and by_key["RULE-002"]["needsCall"] is True
    assert by_key["RULE-002"]["given"] and by_key["RULE-002"]["group"] == "payroll"
    assert payload["counts"] == {"items": 4, "needCall": 3, "answered": 1, "clean": 0}


def test_clean_rules_are_the_bulk_ids(tmp_path: Path) -> None:
    run = make_run(tmp_path / "run")
    payload, _ = packet_items(run)
    assert payload is not None
    assert payload["clean"] == {"payroll": ["RULE-001"]}
    assert "RULE-001" not in {item["key"] for item in payload["items"]}


def test_the_refusals_are_the_packets(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    code, payload = cli("packet", "items", str(empty))
    assert code == 2 and [f["code"] for f in payload["findings"]] == ["E_CONFIG"]

    run = make_run(tmp_path / "run")
    code, payload = cli("packet", "items", str(run), "--group", "nope")
    assert code == 2 and payload["findings"][0]["code"] == "E_CONFIG"

    catalog = json.loads((run / "analysis" / "rules_result.json").read_text())
    catalog["partial"] = True
    catalog["progress"] = {"phase": "refereeing"}
    for rule in catalog["confirmed"]:
        rule.pop("ruleId")
    (run / "analysis" / "rules_result.json").write_text(json.dumps(catalog))
    code, payload = cli("packet", "items", str(run))
    assert code == 2 and payload["findings"][0]["code"] == "E_EXTRACT_PARTIAL"


def test_carried_answers_ride_along_and_the_plan_is_written(tmp_path: Path) -> None:
    run_a, run_b = flask_pair(tmp_path)
    code, payload = cli("packet", "items", str(run_b), "--carry-from", str(run_a))
    assert code in (0, 1), payload
    item = {i["key"]: i for i in payload["items"]}["RULE-017"]
    carried = item["carried"]
    assert carried["agree"] is True and carried["disposition"] == "change"
    assert carried["fromRunId"] == "run-run-a"
    assert {(s["key"], s["disposition"], s["note"]) for s in carried["sources"]} == {
        ("RULE-017", "change", "keep 404 for non-owners")
    }
    assert "carried from run run-run-a" in item["labels"]
    from_items = json.loads(carry_path(run_b).read_text())

    carry_path(run_b).unlink()
    code, _ = cli("packet", "build", str(run_b), "--carry-from", str(run_a))
    from_build = json.loads(carry_path(run_b).read_text())
    from_items.pop("at"), from_build.pop("at")
    assert from_items == from_build  # the same table, stamped at its own time


def test_a_plan_passed_in_is_used_without_writing(tmp_path: Path) -> None:
    run_a, run_b = flask_pair(tmp_path)
    plan, _ = build_carry(run_a, run_b)
    payload, _ = packet_items(run_b, plan=plan)
    assert payload is not None and not carry_path(run_b).exists()
    assert {i["key"]: i for i in payload["items"]}["RULE-017"]["carried"]["agree"] is True


def grouped_acts_run(tmp_path: Path) -> Path:
    """A run with acts for three rules, grouped, RULE-001 and RULE-002 flagged Medium."""
    run = run_with_acts(tmp_path, 3)
    catalog_path = run / "analysis" / "rules_result.json"
    catalog = json.loads(catalog_path.read_text())
    for rule in catalog["confirmed"]:
        if rule["ruleId"] in ("RULE-001", "RULE-002"):
            rule["confidence"] = "Medium"
            rule["smeQuestion"] = "Is this still true?"
    catalog_path.write_text(json.dumps(catalog))
    groups = {
        "groups": [
            {
                "name": "All",
                "slug": "all",
                "rationale": "r",
                "capability": "all",
                "ruleIds": ["RULE-001", "RULE-002", "RULE-003"],
                "bootstrap": True,
            }
        ],
        "verification": {"ok": True},
    }
    (run / "analysis" / GROUPINGS_FILENAME).write_text(json.dumps(groups))
    return run


def test_legacy_evidence_rides_along(tmp_path: Path) -> None:
    run = grouped_acts_run(tmp_path)
    code, _ = record(run, entry(run, "RULE-001", result="contradicts", reason="legacy answered 422"))
    assert code in (0, 1)
    code, payload = cli("packet", "items", str(run))
    assert code == 0, payload
    by_key = {item["key"]: item for item in payload["items"]}
    evidence = by_key["RULE-001"]["evidence"]
    assert evidence["legacy"] == "contradicts" and evidence["act"] == "drafted"
    assert evidence["reasons"] == {"legacy": "legacy answered 422"}
    assert evidence["coverage"] is None and evidence["mutation"] is None and evidence["stale"] == []
    assert by_key["RULE-002"]["evidence"] is None


def test_a_run_without_stores_never_reads_evidence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run = make_run(tmp_path / "run")

    def boom(*_a: object, **_k: object) -> None:
        raise AssertionError("an evidence read on a run without stores")

    monkeypatch.setattr("derive_spec_v2.acts.evidence.load_context", boom)
    payload, findings = packet_items(run)
    assert payload is not None and findings == []
    assert all(item["evidence"] is None for item in payload["items"])


def test_an_unreadable_evidence_store_is_refused(tmp_path: Path) -> None:
    run = grouped_acts_run(tmp_path)
    evidence_path(run).write_text("{not json")
    code, payload = cli("packet", "items", str(run))
    assert code == 2 and payload["findings"][0]["code"] == "E_CONFIG"
    assert "evidence" in payload["findings"][0]["message"]


def test_options_from_the_config_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    run = make_run(tmp_path / "runs" / "shop")
    (tmp_path / "derive-spec.yaml").write_text("output_dir: runs/shop\npacket:\n  group: payroll\n")
    monkeypatch.chdir(tmp_path)
    code, from_file = cli("packet", "items")
    assert code == 0, from_file
    code, typed = cli("packet", "items", str(run), "--group", "payroll")
    assert from_file["items"] == typed["items"] and from_file["scope"] == "payroll"


def test_the_human_output_lists_each_item(tmp_path: Path) -> None:
    run = make_run(tmp_path / "run")
    result = CliRunner().invoke(app, ["packet", "items", str(run)])
    assert result.exit_code == 0, result.output
    assert "RULE-002 [payroll] Defect rule — unanswered" in result.output
    assert "1 clean rule(s)" in result.output


# -- settled at verify (D17): a contradicted rule needs a call even when nothing else flagged it


def test_a_contradicted_clean_rule_needs_a_call(tmp_path: Path) -> None:
    run = grouped_acts_run(tmp_path)  # RULE-003 is High-confidence, clean
    code, payload = cli("packet", "items", str(run))
    assert payload["clean"] == {"all": ["RULE-003"]}

    record(run, entry(run, "RULE-003", result="contradicts", reason="legacy answered 422"))
    code, payload = cli("packet", "items", str(run))
    assert code == 0, payload
    item = {i["key"]: i for i in payload["items"]}["RULE-003"]
    assert item["needsCall"] is True
    assert item["labels"] == ["legacy contradicts this rule: legacy answered 422"]
    assert item["evidence"]["legacy"] == "contradicts" and item["disposition"] is None
    assert payload["clean"] == {"all": []}

    packet, _ = build_packet(run)
    assert packet is not None and "<!-- ds2:item:RULE-003 begin -->" in packet
    assert flag_lines(packet, "RULE-003") == ["legacy contradicts this rule: legacy answered 422"]
    code, status = cli("packet", "status", str(run))
    assert status["totalCallsNeeded"] == 3 and status["totalDecided"] == 0

    record(run, entry(run, "RULE-003", result="holds"))  # the newest evidence decides
    code, payload = cli("packet", "items", str(run))
    assert payload["clean"] == {"all": ["RULE-003"]}


def test_a_contradiction_reaches_the_drafting_warning(tmp_path: Path) -> None:
    from derive_spec_v2.packet import contradicted_keys, needs_call

    run = grouped_acts_run(tmp_path)
    record(run, entry(run, "RULE-003", result="contradicts", reason="422"))
    contradicted, findings = contradicted_keys(run)
    assert contradicted == {"RULE-003": "422"} and findings == []
    catalog = json.loads((run / "analysis" / "rules_result.json").read_text())
    from derive_spec_v2.models.rules import RuleCatalog

    rules = {r.ruleId: r for r in RuleCatalog.model_validate(catalog).confirmed}
    assert needs_call(rules["RULE-003"], None, set(), contradicted)
    assert not needs_call(rules["RULE-003"], None, set())  # without the evidence it is clean


def test_an_unreadable_evidence_store_refuses_every_packet_command(tmp_path: Path) -> None:
    run = grouped_acts_run(tmp_path)
    evidence_path(run).write_text("{not json")
    for command in ("build", "items", "status"):
        code, payload = cli("packet", command, str(run))
        assert code == 2 and payload["findings"][0]["code"] == "E_CONFIG", command
