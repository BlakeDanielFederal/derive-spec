"""The bundled legacy-port schema: graph, port text, and the acceptance shape."""

from __future__ import annotations

import re

import yaml
from test_parity import setup

from derive_spec_v2.handoff import SCHEMA_NAME, SCHEMA_VERSION, schema_bundle
from derive_spec_v2.parity import prepare


def load_schema() -> dict:
    return yaml.safe_load(schema_bundle()["schema.yaml"].decode("utf-8"))


def by_id(schema: dict) -> dict[str, dict]:
    return {artifact["id"]: artifact for artifact in schema["artifacts"]}


def test_the_port_artifact_graph() -> None:
    schema = load_schema()
    assert schema["name"] == SCHEMA_NAME and schema["version"] == SCHEMA_VERSION
    artifacts = by_id(schema)
    # add-test-first-port-closure (D1, D2, D3): version 2 adds test-plan (an apply gate) and verify
    assert schema["version"] == 2
    assert list(artifacts) == ["proposal", "specs", "design", "parity", "test-plan", "tasks", "verify"]
    assert artifacts["proposal"]["requires"] == []
    assert artifacts["specs"]["requires"] == ["proposal"]
    assert artifacts["design"]["requires"] == ["proposal"]
    assert artifacts["parity"]["requires"] == ["specs"]
    assert artifacts["parity"]["generates"] == "tests/acceptance.md"
    assert artifacts["test-plan"]["requires"] == ["specs", "parity"]
    assert artifacts["test-plan"]["generates"] == "tests/test-plan.md"
    assert artifacts["tasks"]["requires"] == ["specs", "design"]
    assert artifacts["verify"]["requires"] == ["tasks", "test-plan"]
    assert artifacts["verify"]["generates"] == "tests/verify.md"
    assert schema["apply"]["requires"] == ["tasks", "parity", "test-plan"]
    assert schema["apply"]["tracks"] == "tasks.md"


def test_every_named_template_is_bundled() -> None:
    bundle = schema_bundle()
    for artifact in load_schema()["artifacts"]:
        assert f"templates/{artifact['template']}" in bundle, artifact["id"]


def test_the_port_text_is_in_the_instructions() -> None:
    artifacts = by_id(load_schema())
    proposal = artifacts["proposal"]["instruction"]
    assert "spec-driven" in proposal and "no legacy counterpart" in proposal  # the redirect
    specs = artifacts["specs"]["instruction"]
    assert "(RULE-NNN)" in specs and "(<change-id>/h<N>)" in specs  # evidence keys
    assert "exactly one acceptance entry" in specs
    assert "edits both" in specs  # corrections
    assert "`change`" in specs and "disposition" in specs  # deviations
    parity = artifacts["parity"]["instruction"]
    assert "changes only to correct what the legacy system does" in parity
    assert "edits both" in parity and "`change`" in parity and "disposition" in parity
    assert "path:start-end" in parity and "legacyRoot" in parity
    apply = load_schema()["apply"]["instruction"]
    assert "python .derive-spec/parity/harness.py openspec/changes/<change-id>" in apply
    assert "ds2 parity record --stdin ." in apply
    assert "ds2 parity status ." in apply
    assert "Ticked tasks do not close the change" in apply
    assert "Never modify the legacy source" in apply
    # change 9's harness: seams to fill, the URL variables, exit 2, the harness is never edited
    assert ".derive-spec/parity/adapters/" in apply and "deliberate.py" in apply and "checks.py" in apply
    assert "DS2_PARITY_LEGACY_URL" in apply and "DS2_PARITY_MODERN_URL" in apply
    assert "Exit 2 is a setup error" in apply
    assert "Never edit `.derive-spec/parity/harness.py`" in apply
    # add-test-first-port-closure: tests before code, per key, closing on both kinds of evidence
    for step in (
        "Read the legacy range",
        "they must fail (`red`)",
        "Implement the requirement",
        "set the row's State to",
        "exact command that passed",
        "python .derive-spec/parity/harness.py",
        "ds2 parity record --stdin .",
    ):
        assert step in apply, step
    assert (
        apply.index("they must fail (`red`)")
        < apply.index("Implement the requirement")
        < apply.index("set the row's State to")
        # the parity run; the legacy-only check before the tests names the harness too (D22)
        < apply.index("python .derive-spec/parity/harness.py", apply.index("Run the parity harness"))
    )
    assert "no missing verdict and no open\nledger row" in apply
    assert "WHEN/GIVEN step" in specs and "THEN step" in specs  # D14: the 1.16.1 upstream line
    assert "(RULE-017, RULE-039)" in specs  # several keys, one entry each
    ledger = artifacts["test-plan"]["instruction"]
    for phrase in (
        "`red`",
        "`green`",
        "`n/a`",
        "Proof",
        "BEFORE writing implementation code",
        "ds2 never runs it",
        "W_TESTPLAN_OPEN",
        "orphaned",
    ):
        assert phrase in ledger, phrase
    verify = artifacts["verify"]["instruction"]
    for phrase in (
        "python .derive-spec/parity/harness.py openspec/changes/<change-id>",
        "ds2 parity record --stdin .",
        "ds2 parity status . --json",
        "full test suite",
        "`DECISION: PASS`",
        "`DECISION: FAIL`",
    ):
        assert phrase in verify, phrase


def test_the_ledger_and_verify_templates() -> None:
    bundle = schema_bundle()
    ledger = bundle["templates/test-plan.md"].decode("utf-8")
    assert "| Key | Requirement | Scenario | Test file | Test name | State | Proof |" in ledger
    verify = bundle["templates/verify.md"].decode("utf-8")
    assert verify.rstrip().endswith("DECISION: <!-- PASS | FAIL -->")
    for heading in ("## Harness run", "## Parity status", "## Test suite"):
        assert heading in verify


def test_spec_template_names_the_key() -> None:
    spec = schema_bundle()["templates/spec.md"].decode("utf-8")
    assert "### Requirement:" in spec and "RULE-NNN" in spec and "<change-id>/h<N>" in spec


ENTRY_HEADING = re.compile(r"^## (\S+) — ", re.MULTILINE)
LABELS = ("Given:", "When:", "Then:", "Edge cases:", "Citation:")
OPTIONAL_LABELS = ("Anchor:", "Also cited:")  # add-test-first-port-closure (D10)


def _entry_labels(text: str) -> list[list[str]]:
    """Per `## <KEY> — ` section, the line labels in order."""
    sections = ENTRY_HEADING.split(text)[1:]
    out = []
    for body in sections[1::2]:
        out.append([line.split(":")[0] + ":" for line in body.splitlines() if line.startswith(LABELS)])
    return out


def _optional_labels(text: str) -> list[list[str]]:
    sections = ENTRY_HEADING.split(text)[1:]
    out = []
    for body in sections[1::2]:
        out.append([ln.split(":")[0] + ":" for ln in body.splitlines() if ln.startswith(OPTIONAL_LABELS)])
    return out


def test_prepare_writes_the_template_entry_shape(tmp_path) -> None:  # type: ignore[no-untyped-def]
    template = schema_bundle()["templates/acceptance.md"].decode("utf-8")
    assert "## <KEY> — " in template
    assert _entry_labels(template) == [list(LABELS)]
    assert _optional_labels(template) == [list(OPTIONAL_LABELS)]  # shown, after the citation

    run, ctx = setup(tmp_path)
    prepare(ctx)
    generated = (run / "openspec" / "changes" / "derive-setup" / "tests" / "acceptance.md").read_text(
        encoding="utf-8"
    )
    assert ENTRY_HEADING.search(generated).group(1) == "RULE-001"  # type: ignore[union-attr]
    assert _entry_labels(generated) == [list(LABELS)]  # edge cases present even when empty
    assert "Edge cases: none" in generated
    assert _optional_labels(generated) == [[]]  # a card without anchor or alsoCited writes neither


def test_no_bundled_text_numbers_the_index() -> None:
    # fix-review-findings 11.10 (D19): dependencies are named and INDEX.md holds the order
    for rel, data in schema_bundle().items():
        assert "INDEX position" not in data.decode("utf-8"), rel


def test_the_specs_instruction_and_template_define_the_legacy_line() -> None:
    """add-legacy-reference-in-specs D6: the line's shape, the mirror rule, not requirement
    text, a citation fix updates both, and the anchor is allowed there only."""
    schema = load_schema()
    assert schema["version"] == 2 and SCHEMA_VERSION == 2  # text and template only
    specs = by_id(schema)["specs"]["instruction"]
    assert "``**Legacy**: <KEY> — `<path>:<start>-<end>` in `<anchor>`; also cited" in specs
    flat = " ".join(specs.split())
    assert "one evidence line per key, each followed by a blank line" in flat
    assert "It repeats the key's acceptance entry (`Citation:`, `Anchor:`, `Also cited:`)" in flat
    assert "It is not requirement text" in flat
    assert "Correcting a citation updates the entry and the line together" in flat
    assert "W_SPEC_CITATION_DRIFT" in flat
    assert "Internal class/function names (the legacy anchor on a `**Legacy**:` line is evidence" in flat
    assert "`**Legacy**:` lines not counted) to 500 characters" in flat
    template = schema_bundle()["templates/spec.md"].decode("utf-8")
    requirement_text = template.index("<!-- requirement text")
    line = template.index("\n**Legacy**: ")
    assert requirement_text < line < template.index("#### Scenario:")
    assert "in `<!-- anchor, when known -->`; also cited" in template


# -- add-drafted-acts-and-extraction-guards 13 (D22): the apply loop checks legacy first ------


def test_apply_checks_legacy_before_the_tests_and_names_each_reaction() -> None:
    schema = load_schema()
    assert schema["version"] == 2  # text only: untouched target copies upgrade on the next export
    text = " ".join(schema["apply"]["instruction"].split())
    check = text.index("--legacy-only")
    assert check < text.index("ds2 acts record --stdin .") < text.index("ds2 acts status .")
    assert text.index("ds2 acts status .") < text.index("they must fail (`red`)")
    assert "when the change has `parity/acts.json`" in text
    contradicts = text[text.index("`contradicts`") : text.index("`broken` or `missed`")]
    assert "do not implement to the rule" in contradicts
    assert "acceptance entry and its requirement" in contradicts
    assert "ds2 packet set . <key> not-sure" in contradicts
    act = text[text.index("`broken` or `missed`") : text.index("`holds` or `unchecked`")]
    assert "parity/acts.json" in act and "OVERRIDES" in act and "run the check again" in act
    assert "`holds` or `unchecked`: continue" in text
    assert "a key with a drafted act in `parity/acts.json` needs none" in text
    # the existing loop is still named, in order
    order = [
        "Read the legacy range",
        "they must fail (`red`)",
        "Implement the requirement",
        "ds2 parity record",
    ]
    positions = [text.index(part) for part in order]
    assert positions == sorted(positions)
