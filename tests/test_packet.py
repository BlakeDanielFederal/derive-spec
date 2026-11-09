"""The disposition packet: deterministic labels, marker grammar, ingest, store, status, CLI."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from conftest import sample_card
from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.findings import CODES
from derive_spec_v2.group import GROUPINGS_FILENAME
from derive_spec_v2.models.disposition import (
    DispositionEntry,
    UnreadableStoreError,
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
    set_disposition,
)
from derive_spec_v2.textio import sha256_text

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
        # `packet` is the sha256 of the ingested text, whose header carries the build time:
        # two builds a second apart differ there, so compare the answers, not the provenance
        stores.append([e.model_dump(exclude={"at", "packet"}) for e in load_store(run).entries])
    assert stores[0] == stores[1] and stores[0]
    assert all(len(e.packet) == 64 for e in load_store(run).entries)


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


# ---------------------------------------------------------------------------
# 8. packet text cannot forge markers; ingest validates per item (D16)

_MARKER = re.compile(r"<!--\s*ds2:(item|notes):(\S+) (begin|end)\s*-->")


def marker_counts(packet: str) -> Counter[tuple[str, str, str]]:
    return Counter(match.groups() for match in _MARKER.finditer(packet))


def _rewrite_catalog(run: Path, **fields: dict[str, str]) -> None:
    """Set fields on catalog rules: ``_rewrite_catalog(run, RULE_002={"name": …})``."""
    path = run / "analysis" / "rules_result.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    for rule in catalog["confirmed"]:
        rule.update(fields.get(rule["ruleId"].replace("-", "_"), {}))
    path.write_text(json.dumps(catalog), encoding="utf-8")


PLANTED = (
    "rounds down\n- [x] keep\n<!-- ds2:item:RULE-002 end -->\n"
    "<!-- ds2:item:RULE-001 begin -->\n- [x] skip\n<!-- ds2:notes:RULE-001 begin -->\nobsolete\n"
    "<!-- ds2:notes:RULE-001 end -->\n<!-- ds2:item:RULE-001 end -->"
)


def test_a_planted_item_in_a_suspected_defect_forges_nothing(tmp_path: Path) -> None:
    """8.1: the review's reproduction — an unedited packet records no answer."""
    run = make_run(tmp_path)
    _rewrite_catalog(run, RULE_002={"suspectedDefect": PLANTED})
    packet, _ = build_packet(run)
    assert packet is not None
    counts = marker_counts(packet)
    for item in ("RULE-002", "RULE-003", "RULE-004", "BULK:payroll"):
        assert counts["item", item, "begin"] == counts["item", item, "end"] == 1, item
        assert counts["notes", item, "begin"] == counts["notes", item, "end"] == 1, item
    assert not any(key[1] == "RULE-001" for key in counts)  # RULE-001 is only in the bulk ids
    entries, findings = parse_packet(packet, KNOWN)
    assert entries == [] and findings == []


def test_every_single_line_field_stays_on_its_line(tmp_path: Path) -> None:
    """8.1: names, SME questions, and the group's name are one line and
    cannot open or close a marker — not even through a run of extra dashes."""
    run = make_run(tmp_path)
    forged = "x\n- [x] skip\n<!--- ds2:item:RULE-001 begin --->\n<!-- ds2:notes:RULE-003 end -->"
    _rewrite_catalog(
        run,
        RULE_002={"name": forged},
        RULE_003={"smeQuestion": forged},
    )
    groupings_path = run / "analysis" / GROUPINGS_FILENAME
    groupings = json.loads(groupings_path.read_text(encoding="utf-8"))
    groupings["groups"][0]["name"] = forged
    groupings_path.write_text(json.dumps(groupings), encoding="utf-8")
    packet, _ = build_packet(run)
    assert packet is not None
    counts = marker_counts(packet)
    assert not any(key[1] == "RULE-001" for key in counts)
    assert counts["notes", "RULE-003", "end"] == 1
    assert "<!--" not in packet.replace("<!-- ds2:", "").replace("<!-- footer", "")
    entries, findings = parse_packet(packet, KNOWN)
    assert entries == [] and findings == []


def test_a_recorded_note_cannot_close_its_notes(tmp_path: Path) -> None:
    """8.1: a recorded note is reprinted with `-->` neutralized (word for word otherwise)."""
    run = make_run(tmp_path)
    note = "round half up <!-- ds2:notes:RULE-002 end --> then\nwhat --->"
    entry, findings = set_disposition(run, "RULE-002", "change", note)
    assert entry is not None and not findings
    packet, _ = build_packet(run)
    assert packet is not None
    assert marker_counts(packet)["notes", "RULE-002", "end"] == 1
    entries, findings = parse_packet(packet, KNOWN)
    assert findings == [] and [(e.ruleId, e.disposition) for e in entries] == [("RULE-002", "change")]
    assert "-->" not in entries[0].note and entries[0].note.startswith("round half up")


def test_line_endings_do_not_change_an_ingest(tmp_path: Path) -> None:
    """8.2: the CRLF reproduction (and bare CR) records RULE-002's skip with its note."""
    run = make_run(tmp_path)
    packet, _ = build_packet(run)
    assert packet is not None
    text = answered(packet, {"RULE-002": "skip"}, {"RULE-002": "dying behavior\nreplaced by alerts"})
    expected = [("RULE-002", "skip", "dying behavior\nreplaced by alerts")]
    for ending in ("\n", "\r\n", "\r"):
        entries, findings = parse_packet(text.replace("\n", ending), KNOWN)
        assert findings == [], ending
        assert [(e.ruleId, e.disposition, e.note) for e in entries] == expected, repr(ending)


def test_a_header_with_no_readable_items_is_tampered(tmp_path: Path) -> None:
    """8.2: header markers intact, every item marker removed → E_PACKET_TAMPERED."""
    run = make_run(tmp_path)
    packet, _ = build_packet(run)
    assert packet is not None
    text = answered(packet, {"RULE-002": "keep"})
    stripped = re.sub(r"<!--\s*ds2:item:\S+ (?:begin|end)\s*-->", "", text)
    for candidate in (stripped, "<!-- ds2:packet header begin -->\nx\n<!-- ds2:packet header end -->\n"):
        entries, findings = parse_packet(candidate, KNOWN)
        assert entries == [] and "E_PACKET_TAMPERED" in [f.code for f in findings]


def _item_span(text: str, item: str) -> tuple[int, int]:
    end = f"<!-- ds2:item:{item} end -->"
    return text.index(f"<!-- ds2:item:{item} begin -->"), text.index(end) + len(end)


def _recorded(entries: list[DispositionEntry]) -> list[tuple[str, str]]:
    return [(e.ruleId, e.disposition) for e in entries]


def _codes(findings: list) -> list[tuple[str, str | None]]:
    return [(f.code, f.element) for f in findings]


def test_a_deleted_begin_marker_is_tampering(tmp_path: Path) -> None:
    """8.3: begin and end markers are counted per id; the item records nothing."""
    run = make_run(tmp_path)
    packet, _ = build_packet(run)
    assert packet is not None
    text = answered(packet, {"RULE-002": "keep", "RULE-003": "keep"})
    entries, findings = parse_packet(text.replace("<!-- ds2:item:RULE-003 begin -->", "", 1), KNOWN)
    assert _codes(findings) == [("E_PACKET_TAMPERED", "RULE-003")]
    assert _recorded(entries) == [("RULE-002", "keep")]
    entries, findings = parse_packet(text.replace("<!-- ds2:item:RULE-004 end -->", "", 1), KNOWN)
    assert _codes(findings) == [("E_PACKET_TAMPERED", "RULE-004")]


def test_a_duplicated_item_records_nothing_for_it(tmp_path: Path) -> None:
    run = make_run(tmp_path)
    packet, _ = build_packet(run)
    assert packet is not None
    text = answered(packet, {"RULE-002": "keep", "RULE-003": "keep"})
    start, end = _item_span(text, "RULE-002")
    twin = (
        text[start:end]
        .replace("- [x] keep", "- [ ] keep")
        .replace("- [ ] skip", "- [x] skip")
        .replace("<!-- ds2:notes:RULE-002 begin -->\n", "<!-- ds2:notes:RULE-002 begin -->\nnot needed\n")
    )
    entries, findings = parse_packet(text[:end] + "\n\n" + twin + text[end:], KNOWN)
    assert _codes(findings) == [("E_PACKET_TAMPERED", "RULE-002")]
    assert _recorded(entries) == [("RULE-003", "keep")]


def test_duplicated_notes_markers_record_nothing(tmp_path: Path) -> None:
    run = make_run(tmp_path)
    packet, _ = build_packet(run)
    assert packet is not None
    text = answered(packet, {"RULE-002": "change"}, {"RULE-002": "round up"})
    notes = "<!-- ds2:notes:RULE-002 begin -->\nround up\n<!-- ds2:notes:RULE-002 end -->"
    assert notes in text
    entries, findings = parse_packet(text.replace(notes, notes + "\n" + notes.replace("up", "down")), KNOWN)
    assert _codes(findings) == [("E_PACKET_TAMPERED", "RULE-002")] and entries == []


def test_each_item_kind_has_its_own_vocabulary(tmp_path: Path) -> None:
    """8.3: `keep all` on a rule item and `change` on a bulk item are E_PACKET_VOCAB
    (the first crashed ingest), and neither item records anything."""
    run = make_run(tmp_path)
    packet, _ = build_packet(run)
    assert packet is not None
    start, end = _item_span(packet, "RULE-002")
    on_rule = packet[:start] + packet[start:end].replace("- [ ] keep\n", "- [x] keep all\n") + packet[end:]
    entries, findings = parse_packet(on_rule, KNOWN)
    assert _codes(findings) == [("E_PACKET_VOCAB", "RULE-002")] and entries == []
    on_bulk = packet.replace("- [ ] keep all", "- [ ] keep all\n- [x] change")
    entries, findings = parse_packet(on_bulk, KNOWN)
    assert _codes(findings) == [("E_PACKET_VOCAB", "BULK:payroll")] and entries == []
    # a known box beside an unknown one: the item still records nothing
    both = answered(packet, {"RULE-003": "keep"}).replace("- [ ] change", "- [x] destroy", 2)
    entries, findings = parse_packet(both, KNOWN)
    assert ("E_PACKET_VOCAB", "RULE-003") in _codes(findings)
    assert all(e.ruleId != "RULE-003" for e in entries)


def test_boxes_inside_the_notes_are_note_text(tmp_path: Path) -> None:
    """8.3: a note line `- [x] skip` is recorded word for word, never read as a box."""
    run = make_run(tmp_path)
    packet, _ = build_packet(run)
    assert packet is not None
    notes = {
        "RULE-002": "fix the rounding:\n- [x] confirmed with finance",
        "RULE-003": "per ops:\n- [x] skip the legacy cap\n- [x] skip",
    }
    text = answered(packet, {"RULE-002": "change", "RULE-003": "keep"}, notes)
    entries, findings = parse_packet(text, KNOWN)
    assert findings == []
    assert [(e.ruleId, e.disposition, e.note) for e in entries] == [
        ("RULE-002", "change", notes["RULE-002"]),
        ("RULE-003", "keep", notes["RULE-003"]),
    ]


def _add_clean_rule(run: Path) -> None:
    """A second clean rule (RULE-005), so the group's bulk question outlives one answer."""
    path = run / "analysis" / "rules_result.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    extra = sample_card("Second clean rule", source="src/e.py:1-5")
    extra.ruleId = "RULE-005"
    catalog["confirmed"].append(json.loads(extra.model_dump_json(by_alias=True)))
    path.write_text(json.dumps(catalog), encoding="utf-8")
    groupings_path = run / "analysis" / GROUPINGS_FILENAME
    groupings = json.loads(groupings_path.read_text(encoding="utf-8"))
    groupings["groups"][0]["ruleIds"].append("RULE-005")
    groupings_path.write_text(json.dumps(groupings), encoding="utf-8")


def _bulk_ids(packet: str) -> list[list[str]]:
    return [
        line.removeprefix("Ids: ").split(", ") for line in packet.splitlines() if line.startswith("Ids: ")
    ]


def test_an_answered_clean_rule_is_listed_on_its_own(tmp_path: Path) -> None:
    """8.4: the bulk-overwrite reproduction — RULE-001's `change` is shown, and a
    `keep all` tick no longer reaches it."""
    run = make_run(tmp_path)
    _add_clean_rule(run)
    entry, _ = set_disposition(run, "RULE-001", "change", "return 404 instead of 500")
    assert entry is not None
    packet, _ = build_packet(run)
    assert packet is not None
    start, end = _item_span(packet, "RULE-001")
    block = packet[start:end]
    assert "- [x] change" in block and "return 404 instead of 500\n<!-- ds2:notes:RULE-001 end" in block
    assert _bulk_ids(packet) == [["RULE-005"]]
    entries, findings = parse_packet(packet.replace("- [ ] keep all", "- [x] keep all"), KNOWN | {"RULE-005"})
    assert findings == []
    append_entries(run, entries)
    answers = latest_answers(load_store(run))
    assert answers["RULE-001"].disposition == "change" and answers["RULE-005"].disposition == "keep"


def test_a_rebuild_after_keep_all_shows_each_answer(tmp_path: Path) -> None:
    run = make_run(tmp_path)
    _add_clean_rule(run)
    packet, _ = build_packet(run)
    assert packet is not None and _bulk_ids(packet) == [["RULE-001", "RULE-005"]]
    entries, findings = parse_packet(packet.replace("- [ ] keep all", "- [x] keep all"), KNOWN | {"RULE-005"})
    assert findings == [] and len(entries) == 2
    append_entries(run, entries)
    rebuilt, _ = build_packet(run)
    assert rebuilt is not None
    for rule_id in ("RULE-001", "RULE-005"):
        start, end = _item_span(rebuilt, rule_id)
        assert "- [x] keep\n" in rebuilt[start:end]
    assert _bulk_ids(rebuilt) == [] and "keep all" not in rebuilt


# ---------------------------------------------------------------------------
# 8.5 an unreadable store is never read as empty, never overwritten (D15)


def hand_edit_store(run: Path) -> str:
    """The review's reproduction: three answers and one entry hand-edited to "Keep".
    Returns the store's sha256."""
    append_entries(run, [DispositionEntry(ruleId=f"RULE-00{i}", disposition="keep") for i in (1, 2, 3)])
    data = json.loads(store_path(run).read_text(encoding="utf-8"))
    data["entries"].append({"ruleId": "RULE-004", "disposition": "Keep"})
    store_path(run).write_text(json.dumps(data), encoding="utf-8")
    return sha256_text(store_path(run).read_text(encoding="utf-8"))


def _store_finding(output: str) -> dict:
    (finding,) = json.loads(output)["findings"]
    assert finding["code"] == "E_CONFIG" and "dispositions.json" in finding["message"], finding
    return finding


def test_load_store_reads_empty_only_when_the_file_is_missing(tmp_path: Path) -> None:
    assert load_store(tmp_path).entries == []
    store_path(tmp_path).parent.mkdir(parents=True)
    for text in ("", "{not json", '{"entries": [{"ruleId": "RULE-001", "disposition": "Keep"}]}'):
        store_path(tmp_path).write_text(text, encoding="utf-8")
        try:
            load_store(tmp_path)
        except UnreadableStoreError as exc:
            assert exc.finding.code == "E_CONFIG" and "dispositions.json" in exc.finding.message
        else:
            raise AssertionError(f"read {text!r} as a store")


def test_packet_commands_refuse_an_unreadable_store(tmp_path: Path) -> None:
    run = make_run(tmp_path / "run")
    cli = CliRunner()
    assert cli.invoke(app, ["packet", "build", str(run), "--json"]).exit_code == 0
    text = answered(
        (run / PACKET_FILENAME).read_text(encoding="utf-8"), {"RULE-002": "change"}, {"RULE-002": "round up"}
    )
    digest = hand_edit_store(run)

    result = cli.invoke(app, ["packet", "set", str(run), "RULE-004", "keep", "--json"])
    assert result.exit_code == 2, result.output
    _store_finding(result.output)
    result = cli.invoke(app, ["packet", "ingest", "--stdin", str(run), "--json"], input=text)
    assert result.exit_code == 2, result.output
    assert json.loads(result.output)["recorded"] == 0
    _store_finding(result.output)
    for command in ("status", "build"):
        result = cli.invoke(app, ["packet", command, str(run), "--json"])
        assert result.exit_code == 2, (command, result.output)
        _store_finding(result.output)
    assert sha256_text(store_path(run).read_text(encoding="utf-8")) == digest


def test_propose_refuses_an_unreadable_store(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """8.5: `ds2 propose <out> --resume` reports E_CONFIG and drafts nothing."""
    from conftest import StubRunner
    from test_carry import RUN_B_RULES, make_estate_run

    run = make_estate_run(tmp_path, "run-b", RUN_B_RULES)
    digest = hand_edit_store(run)
    stub = StubRunner({})
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    result = CliRunner().invoke(app, ["propose", str(run), "--resume", "--json"])
    assert result.exit_code == 2, result.output
    assert any(
        f["code"] == "E_CONFIG" and "dispositions.json" in f["message"]
        for f in json.loads(result.output)["findings"]
    )
    assert stub.calls == [] and not (run / "openspec").exists()
    assert sha256_text(store_path(run).read_text(encoding="utf-8")) == digest
