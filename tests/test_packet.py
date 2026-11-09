"""The disposition packet: deterministic labels, marker grammar, ingest, store, status, CLI."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import sample_card
from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.findings import CODES
from derive_spec_v2.group import GROUPINGS_FILENAME
from derive_spec_v2.models.disposition import (
    DispositionEntry,
    append_entries,
    latest_answers,
    load_store,
    stale_ids,
    store_path,
)
from derive_spec_v2.models.grouping import Grouping, GroupingsFile, PartitionCheck
from derive_spec_v2.models.rules import CoverageGaps, RuleCatalog
from derive_spec_v2.packet import (
    PACKET_FILENAME,
    build_packet,
    labels_for,
    needs_call,
    packet_status,
    parse_packet,
)

# ---------------------------------------------------------------------------
# fixture: a grouped run whose rules carry every signal


def make_run(output: Path) -> Path:
    analysis = output / "analysis"
    analysis.mkdir(parents=True)
    clean = sample_card("Clean core rule", source="src/a.py:1-5")
    clean.ruleId = "RULE-001"
    defect = sample_card("Defect rule", source="src/b.py:1-5", suspectedDefect="rounds down wrongly")
    defect.ruleId = "RULE-002"
    unsure = sample_card(
        "Unsure rule", source="src/c.py:1-5", confidence="Medium", smeQuestion="Is 80 still the cap?"
    )
    unsure.ruleId = "RULE-003"
    p0 = sample_card("Unjudged P0 rule", source="src/d.py:1-5", priority="P0")
    p0.ruleId = "RULE-004"
    catalog = RuleCatalog(
        system="shop",
        mode="modules",
        confirmed=[clean, defect, unsure, p0],
        coverage=CoverageGaps(p0Unjudged=["Unjudged P0 rule"]),
    )
    (analysis / "rules_result.json").write_text(catalog.model_dump_json(by_alias=True), encoding="utf-8")
    groupings = GroupingsFile(
        groups=[
            Grouping(
                name="Payroll",
                slug="payroll",
                rationale="r",
                capability="payroll",
                ruleIds=["RULE-001", "RULE-002", "RULE-003", "RULE-004"],
            )
        ],
        verification=PartitionCheck(ok=True),
    )
    (analysis / GROUPINGS_FILENAME).write_text(groupings.model_dump_json(by_alias=True), encoding="utf-8")
    return output


KNOWN = {"RULE-001", "RULE-002", "RULE-003", "RULE-004"}


def answered(packet_text: str, ticks: dict[str, str], notes: dict[str, str] | None = None) -> str:
    """Tick boxes and fill notes in a generated packet."""
    notes = notes or {}
    lines = packet_text.splitlines()
    out = []
    current: str | None = None
    in_notes = False
    for line in lines:
        if "ds2:notes:" in line and " begin" in line:
            in_notes = True
            current = line.split("ds2:notes:")[1].split()[0]
            out.append(line)
            if current in notes:
                out.append(notes[current])
            continue
        if in_notes and " end" in line and "ds2:notes:" in line:
            in_notes = False
            current = None
            out.append(line)
            continue
        if in_notes:
            continue  # drop previously recorded notes; replaced above
        match = line.strip()
        for rid in ticks:
            if current is None and line.startswith(f"<!-- ds2:item:{rid}"):
                current = rid
        if current in ticks and match.startswith("- [ ]"):
            option = match[5:].strip()
            if option == ticks[current]:
                out.append(f"- [x] {option}")
                continue
        out.append(line)
        if current and line.startswith(f"<!-- ds2:item:{current} end"):
            current = None
    return "\n".join(out)


# ---------------------------------------------------------------------------
# deterministic flagging


def test_labels_derive_from_recorded_state(tmp_path: Path) -> None:
    make_run(tmp_path)
    catalog = RuleCatalog.model_validate_json(
        (tmp_path / "analysis" / "rules_result.json").read_text(encoding="utf-8")
    )
    by_id = {r.ruleId: r for r in catalog.confirmed}
    defect_labels = labels_for(by_id["RULE-002"], catalog.coverage)
    assert any("possible legacy bug" in label for label in defect_labels)
    unsure_labels = labels_for(by_id["RULE-003"], catalog.coverage)
    assert any("confirm as described" in label and "Is 80 still the cap?" in label for label in unsure_labels)
    p0_labels = labels_for(by_id["RULE-004"], catalog.coverage)
    assert any("P0 panel did not judge" in label for label in p0_labels)
    assert needs_call(by_id["RULE-002"], catalog.coverage)
    assert not needs_call(by_id["RULE-001"], catalog.coverage)  # clean: bulk-eligible only


def test_a_rule_can_carry_several_labels(tmp_path: Path) -> None:
    both = sample_card(
        "Double-flagged",
        source="src/z.py:1-2",
        priority="P1",
        suspectedDefect="bug",
        confidence="Medium",
        smeQuestion="really?",
    )
    labels = labels_for(both, CoverageGaps(p0Unjudged=["Double-flagged"]))
    assert len(labels) == 2  # defect + confirm-as-described (P1: no panel flag)


# ---------------------------------------------------------------------------
# store


def test_store_append_latest_wins_and_stale(tmp_path: Path) -> None:
    make_run(tmp_path)
    append_entries(
        tmp_path,
        [DispositionEntry(ruleId="RULE-002", disposition="keep", note="fine as-is", at="2026-11-04")],
    )
    append_entries(
        tmp_path,
        [
            DispositionEntry(
                ruleId="RULE-002", disposition="change", note="actually, alter it", at="2026-11-05"
            )
        ],
    )
    append_entries(
        tmp_path, [DispositionEntry(ruleId="RULE-099", disposition="keep", note="ghost", at="2026-11-05")]
    )
    answers = latest_answers(load_store(tmp_path))
    assert answers["RULE-002"].disposition == "change"  # newest wins
    assert answers["RULE-002"].note == "actually, alter it"
    assert stale_ids(load_store(tmp_path), KNOWN) == ["RULE-099"]
    assert store_path(tmp_path).name == "dispositions.json"


# ---------------------------------------------------------------------------
# build


def test_build_lists_flagged_and_bulk_only(tmp_path: Path) -> None:
    make_run(tmp_path)
    packet, findings = build_packet(tmp_path)
    assert packet is not None and not findings
    assert "RULE-002" in packet and "RULE-003" in packet and "RULE-004" in packet
    assert "possible legacy bug" in packet and "confirm as described" in packet
    assert "P0 panel did not judge" in packet
    # the clean rule appears only inside the bulk question, never as its own item
    assert "### RULE-001" not in packet
    assert "RULE-001" in packet  # named in the bulk ids
    assert "- [ ] keep all" in packet


def test_build_scoped_to_one_group_and_missing_group(tmp_path: Path) -> None:
    make_run(tmp_path)
    packet, _ = build_packet(tmp_path, group_slug="payroll")
    assert packet is not None and "## Group: Payroll" in packet
    _, findings = build_packet(tmp_path, group_slug="nope")
    assert any(f.code == "E_CONFIG" for f in findings)


def test_build_requires_a_grouped_run(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()
    packet, findings = build_packet(empty)
    assert packet is None and any(f.code == "E_CONFIG" for f in findings)


def test_rebuild_keeps_recorded_answers(tmp_path: Path) -> None:
    make_run(tmp_path)
    first, _ = build_packet(tmp_path)
    assert first is not None
    answered_text = answered(first, {"RULE-002": "keep"}, {"RULE-002": "live with it"})
    entries, findings = parse_packet(answered_text, KNOWN)
    assert not findings and len(entries) == 1
    append_entries(tmp_path, entries)
    second, _ = build_packet(tmp_path)
    assert second is not None
    assert "- [x] keep" in second  # pre-checked
    assert "live with it" in second  # recorded note reprinted verbatim


# ---------------------------------------------------------------------------
# ingest


def test_ingest_clean_keep_and_skip_with_note(tmp_path: Path) -> None:
    make_run(tmp_path)
    packet, _ = build_packet(tmp_path)
    assert packet is not None
    text = answered(
        packet,
        {"RULE-002": "keep", "RULE-003": "skip"},
        {"RULE-003": "dying behavior, replaced by notifications"},
    )
    entries, findings = parse_packet(text, KNOWN)
    assert not findings, [f.render() for f in findings]
    by_rule = {e.ruleId: e for e in entries}
    assert by_rule["RULE-002"].disposition == "keep"
    assert by_rule["RULE-003"].disposition == "skip"
    assert by_rule["RULE-003"].note == "dying behavior, replaced by notifications"


def test_ingest_rejects_bare_skip_and_multi_answers(tmp_path: Path) -> None:
    make_run(tmp_path)
    packet, _ = build_packet(tmp_path)
    assert packet is not None
    bare = answered(packet, {"RULE-003": "skip"})
    _, findings = parse_packet(bare, KNOWN)
    assert any(f.code == "E_PACKET_NOTE_REQUIRED" and "RULE-003" in (f.element or "") for f in findings)

    twice = packet.replace("- [ ] keep\n- [ ] change", "- [x] keep\n- [x] change", 1)
    _, findings = parse_packet(twice, KNOWN)
    assert any(f.code == "E_PACKET_ANSWER" for f in findings)


def test_ingest_rejects_unknown_vocab_and_tampering(tmp_path: Path) -> None:
    make_run(tmp_path)
    packet, _ = build_packet(tmp_path)
    assert packet is not None
    foreign = packet.replace("- [ ] keep", "- [x] destroy", 1)
    _, findings = parse_packet(foreign, KNOWN)
    assert any(f.code == "E_PACKET_VOCAB" for f in findings)

    unknown_text = answered(packet, {"RULE-002": "keep"})
    unknown = unknown_text.replace("RULE-002", "RULE-999")
    _, findings = parse_packet(unknown, KNOWN)
    assert any(f.code == "E_PACKET_UNKNOWN" for f in findings)

    _, findings = parse_packet("no markers at all", KNOWN)
    assert any(f.code == "E_PACKET_TAMPERED" for f in findings)
    assert all(
        code in CODES
        for code in [
            "E_PACKET_VOCAB",
            "E_PACKET_UNKNOWN",
            "E_PACKET_TAMPERED",
            "E_PACKET_ANSWER",
            "E_PACKET_NOTE_REQUIRED",
            "W_PACKET_OPEN",
        ]
    )


def test_ingest_bulk_keep_all_expands(tmp_path: Path) -> Path | None:
    make_run(tmp_path)
    packet, _ = build_packet(tmp_path)
    assert packet is not None
    text = answered(packet, {"BULK:payroll": "keep all"})
    entries, findings = parse_packet(text, KNOWN)
    assert not findings, [f.render() for f in findings]
    assert {e.ruleId for e in entries} == {"RULE-001"}  # only the clean rule is in the bulk set
    assert entries[0].disposition == "keep"
    return None


# ---------------------------------------------------------------------------
# status + CLI


def test_packet_status_counts(tmp_path: Path) -> None:
    make_run(tmp_path)
    append_entries(
        tmp_path,
        [
            DispositionEntry(ruleId="RULE-002", disposition="keep", at="x"),
            DispositionEntry(ruleId="RULE-099", disposition="skip", at="x"),
        ],
    )
    status, findings = packet_status(tmp_path)
    assert status is not None and not findings
    group = status["groups"][0]
    assert group == {"group": "payroll", "callsNeeded": 3, "decided": 1, "open": 2}
    assert status["stale"] == ["RULE-099"]


def test_cli_build_ingest_status_end_to_end(tmp_path: Path) -> None:
    run = make_run(tmp_path / "run")
    runner = CliRunner()
    built = runner.invoke(app, ["packet", "build", str(run), "--json"])
    assert built.exit_code == 0, built.output
    packet_path = run / PACKET_FILENAME
    assert packet_path.is_file()
    packet = packet_path.read_text(encoding="utf-8")

    answered_text = answered(packet, {"RULE-002": "change"}, {"RULE-002": "round half-up instead"})
    ingest = runner.invoke(app, ["packet", "ingest", str(run), "--json"], input=answered_text)
    assert ingest.exit_code == 0, ingest.output
    assert json.loads(ingest.output)["recorded"] == 1

    status = runner.invoke(app, ["packet", "status", str(run), "--json"])
    assert status.exit_code == 0
    payload = json.loads(status.output)
    assert payload["totalDecided"] == 1 and payload["stale"] == []

    bad = runner.invoke(app, ["packet", "ingest", str(run), "--json"], input="not a packet")
    assert bad.exit_code == 2  # malformed input

    ungrouped = runner.invoke(app, ["packet", "build", str(tmp_path / "nope"), "--json"])
    assert ungrouped.exit_code == 2


def test_ingest_accepts_the_documented_stdin_flag(tmp_path: Path) -> None:
    # the disposition-packets spec names `ds2 packet ingest --stdin <run>`
    runner = CliRunner()
    stores = []
    for name, args in (("flag", ["--stdin"]), ("plain", [])):
        run = make_run(tmp_path / name)
        assert runner.invoke(app, ["packet", "build", str(run), "--json"]).exit_code == 0
        packet = (run / PACKET_FILENAME).read_text(encoding="utf-8")
        text = answered(packet, {"RULE-002": "change"}, {"RULE-002": "round half-up instead"})
        result = runner.invoke(app, ["packet", "ingest", *args, str(run), "--json"], input=text)
        assert result.exit_code == 0, result.output
        assert json.loads(result.output)["recorded"] == 1
        stores.append([e.model_dump(exclude={"at"}) for e in load_store(run).entries])
    assert stores[0] == stores[1] and stores[0]


def test_ingest_over_a_checkpoint_is_refused(tmp_path: Path) -> None:
    """6.8: a partial catalog has no ids, so ingest refuses it as partial —
    not as E_PACKET_UNKNOWN for every answered item — and records nothing."""
    run = make_run(tmp_path / "run")
    runner = CliRunner()
    assert runner.invoke(app, ["packet", "build", str(run), "--json"]).exit_code == 0
    text = answered(
        (run / PACKET_FILENAME).read_text(encoding="utf-8"),
        {"RULE-002": "change"},
        {"RULE-002": "round half-up instead"},
    )
    catalog_path = run / "analysis" / "rules_result.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    catalog["partial"] = True
    catalog["progress"] = {"phase": "refereeing"}
    for rule in catalog["confirmed"]:
        rule["ruleId"] = None
    catalog_path.write_text(json.dumps(catalog), encoding="utf-8")

    result = runner.invoke(app, ["packet", "ingest", "--stdin", str(run), "--json"], input=text)
    assert result.exit_code == 2, result.output
    codes = [f["code"] for f in json.loads(result.output)["findings"]]
    assert "E_EXTRACT_PARTIAL" in codes and "E_PACKET_UNKNOWN" not in codes
    assert load_store(run).entries == []
