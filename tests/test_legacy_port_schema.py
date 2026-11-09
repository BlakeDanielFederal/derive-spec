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
    assert list(artifacts) == ["proposal", "specs", "design", "parity", "tasks"]
    assert artifacts["proposal"]["requires"] == []
    assert artifacts["specs"]["requires"] == ["proposal"]
    assert artifacts["design"]["requires"] == ["proposal"]
    assert artifacts["parity"]["requires"] == ["specs"]
    assert artifacts["parity"]["generates"] == "tests/acceptance.md"
    assert artifacts["tasks"]["requires"] == ["specs", "design"]
    assert schema["apply"]["requires"] == ["tasks", "parity"]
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
    assert "Never edit\n   `.derive-spec/parity/harness.py`." in apply


def test_spec_template_names_the_key() -> None:
    spec = schema_bundle()["templates/spec.md"].decode("utf-8")
    assert "### Requirement:" in spec and "RULE-NNN" in spec and "<change-id>/h<N>" in spec


ENTRY_HEADING = re.compile(r"^## (\S+) — ", re.MULTILINE)
LABELS = ("Given:", "When:", "Then:", "Edge cases:", "Citation:")


def _entry_labels(text: str) -> list[list[str]]:
    """Per `## <KEY> — ` section, the line labels in order."""
    sections = ENTRY_HEADING.split(text)[1:]
    out = []
    for body in sections[1::2]:
        out.append([line.split(":")[0] + ":" for line in body.splitlines() if line.startswith(LABELS)])
    return out


def test_prepare_writes_the_template_entry_shape(tmp_path) -> None:  # type: ignore[no-untyped-def]
    template = schema_bundle()["templates/acceptance.md"].decode("utf-8")
    assert "## <KEY> — " in template
    assert _entry_labels(template) == [list(LABELS)]

    run, ctx = setup(tmp_path)
    prepare(ctx)
    generated = (run / "openspec" / "changes" / "derive-setup" / "tests" / "acceptance.md").read_text(
        encoding="utf-8"
    )
    assert ENTRY_HEADING.search(generated).group(1) == "RULE-001"  # type: ignore[union-attr]
    assert _entry_labels(generated) == [list(LABELS)]  # edge cases present even when empty
    assert "Edge cases: none" in generated


def test_no_bundled_text_numbers_the_index() -> None:
    # fix-review-findings 11.10 (D19): dependencies are named and INDEX.md holds the order
    for rel, data in schema_bundle().items():
        assert "INDEX position" not in data.decode("utf-8"), rel
