"""`ds2 handoff`: refusals, init, config, schema, exports, the link, the freeze.

Default suite: the openspec CLI is faked at the subprocess boundary, so every
argv the driver builds is recorded and the target tree is what a real init
would leave (verified against openspec 1.15.0; the `openspec`-marked suite in
test_handoff_openspec.py runs the real CLI).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import yaml
from conftest import FakeOpenSpec, StubRunner
from test_parity import _verdicts, make_run_dir
from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.handoff import (
    APPLY_GUIDANCE,
    ARCHIVE_GUIDANCE,
    SCHEMA_NAME,
    SCHEMA_VERSION,
    port_context,
    run_handoff,
    schema_bundle,
)
from derive_spec_v2.models.handoff import load_record, pointer_path, record_path
from derive_spec_v2.models.parity import parity_path
from derive_spec_v2.models.state import RunStateDoc
from derive_spec_v2.parity import load_run, prepare
from derive_spec_v2.parity.templates import harness_files
from derive_spec_v2.propose import openspec_cli as osc
from derive_spec_v2.reconcile import reconcile, resolve_pair
from derive_spec_v2.textio import write_text_atomic

# ---------------------------------------------------------------------------
# fixtures: a finished, prepared run with two gate-passed changes and one gate-failed


def _artifacts(change_dir: Path, capability: str, rule_id: str) -> None:
    files = {
        ".openspec.yaml": "schema: spec-driven\ncreated: 2026-11-04\n",
        "proposal.md": f"# Proposal\n\n## Why\nPort.\n\n## Capabilities\n- `{capability}`: derived\n",
        f"specs/{capability}/spec.md": (
            "# Spec Delta\n\n## ADDED Requirements\n\n"
            f"### Requirement: Derived behavior ({rule_id})\nThe system SHALL behave.\n\n"
            "#### Scenario: It behaves\n- **WHEN** it runs\n- **THEN** it behaves\n"
        ),
        "design.md": "# Design\n\n## Context\nDerived.\n",
        "tasks.md": "# Tasks\n\n## 1. Build\n- [ ] 1.1 Build it and verify with a test\n",
    }
    for rel, text in files.items():
        write_text_atomic(change_dir / rel, text)


def make_run(
    tmp_path: Path,
    *,
    runner: str = "claude",
    failed: bool = True,
    stack: str | None = "Go 1.23, Gin and GORM",
    architecture: str | None = "# Target architecture\n\nHexagonal services.\n",
    prepared: bool = True,
) -> Path:
    run = make_run_dir(tmp_path, "run-a")
    state_file = run / ".derive-spec" / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state["runner"] = runner
    state["source"] = str(tmp_path / "legacy-src")
    state["target"] = {"stack": stack, "architectureMd": architecture}
    for stage in ("extract", "group"):
        state[stage] = {"status": "done"}
    if failed:
        state["propose"]["changes"].append(
            {
                "changeId": "derive-beta",
                "slug": "beta",
                "capability": "beta",
                "status": "gate-failed",
                "ruleIds": [],
            }
        )
    write_text_atomic(state_file, json.dumps(state))
    _artifacts(run / "openspec" / "changes" / "derive-setup", "platform/foundation", "RULE-001")
    _artifacts(run / "openspec" / "changes" / "derive-alpha", "cap", "RULE-002")
    if failed:
        _artifacts(run / "openspec" / "changes" / "derive-beta", "beta", "RULE-009")
    if prepared:
        ctx, findings = load_run(run)
        assert ctx is not None, findings
        prepare(ctx)
    return run


def make_target(tmp_path: Path) -> Path:
    target = tmp_path / "target"
    target.mkdir()
    return target


def tree(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def codes(outcome) -> list[str]:  # noqa: ANN001
    return [f.code for f in outcome.findings]


# ---------------------------------------------------------------------------
# 3.1 readiness


def test_a_partial_catalog_is_refused(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    catalog_path = run / "analysis" / "rules_result.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    catalog["partial"] = True
    write_text_atomic(catalog_path, json.dumps(catalog))
    (run / "analysis" / "GROUPINGS.json").unlink()  # a checkpoint run has none yet
    target = make_target(tmp_path)
    outcome = run_handoff(run, target)
    assert outcome.exit_code == 2 and codes(outcome) == ["E_EXTRACT_PARTIAL"]
    assert tree(target) == {} and not fake.calls


def test_an_unprepared_run_is_refused(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path, prepared=False)
    target = make_target(tmp_path)
    outcome = run_handoff(run, target)
    assert outcome.exit_code == 2
    assert set(codes(outcome)) == {"E_HANDOFF_UNPREPARED"}
    assert all(f"ds2 parity prepare {run}" in f.message for f in outcome.findings)
    assert {f.element for f in outcome.findings} == {"derive-setup", "derive-alpha"}
    assert tree(target) == {} and not fake.calls


def test_a_prepared_change_missing_its_scenarios_is_refused(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    (run / "openspec" / "changes" / "derive-alpha" / "parity" / "scenarios.json").unlink()
    outcome = run_handoff(run, make_target(tmp_path))
    assert (
        codes(outcome) == ["E_HANDOFF_UNPREPARED"] and "parity/scenarios.json" in outcome.findings[0].message
    )


def test_a_run_with_no_gate_passed_change_is_refused(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    state_file = run / ".derive-spec" / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    for change in state["propose"]["changes"]:
        change["status"] = "gate-failed"
    write_text_atomic(state_file, json.dumps(state))
    outcome = run_handoff(run, make_target(tmp_path))
    assert outcome.exit_code == 2 and codes(outcome) == ["E_HANDOFF_UNPREPARED"]
    assert "ds2 parity prepare" in outcome.findings[0].message


# ---------------------------------------------------------------------------
# 3.2 target checks


def test_a_missing_target_is_refused_and_not_created(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    missing = tmp_path / "does-not-exist"
    outcome = run_handoff(run, missing)
    assert outcome.exit_code == 2 and codes(outcome) == ["E_HANDOFF_TARGET"]
    assert not missing.exists()


def test_a_file_target_is_refused(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    file_target = tmp_path / "a-file"
    file_target.write_text("x", encoding="utf-8")
    assert codes(run_handoff(run, file_target)) == ["E_HANDOFF_TARGET"]


def test_the_run_itself_is_refused(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    outcome = run_handoff(run, run)
    assert codes(outcome) == ["E_HANDOFF_TARGET"] and "run directory itself" in outcome.findings[0].message


def test_a_target_inside_the_run_is_refused(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    inner = run / "nested-target"
    inner.mkdir()
    outcome = run_handoff(run, inner)
    assert codes(outcome) == ["E_HANDOFF_TARGET"] and "inside the run" in outcome.findings[0].message


def test_a_target_containing_the_run_is_refused(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    outcome = run_handoff(run, tmp_path)
    assert codes(outcome) == ["E_HANDOFF_TARGET"] and "contains the run" in outcome.findings[0].message


def test_a_target_linked_to_another_run_is_refused(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    write_text_atomic(pointer_path(target), json.dumps({"runId": "run-A", "run": "/elsewhere"}))
    before = tree(target)
    outcome = run_handoff(run, target)
    assert outcome.exit_code == 2 and codes(outcome) == ["E_HANDOFF_TARGET"]
    message = outcome.findings[0].message
    assert "run-A" in message and "run-run-a" in message
    assert tree(target) == before


def test_a_moved_run_refreshes_the_pointer(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    write_text_atomic(pointer_path(target), json.dumps({"runId": "run-run-a", "run": "/old/place"}))
    outcome = run_handoff(run, target)
    assert outcome.exit_code == 0, [f.render() for f in outcome.findings]
    assert json.loads(pointer_path(target).read_text(encoding="utf-8"))["run"] == str(run.resolve())


def test_a_second_unlinked_target_is_refused(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    assert run_handoff(run, make_target(tmp_path)).exit_code == 0
    other = tmp_path / "other"
    other.mkdir()
    outcome = run_handoff(run, other)
    assert codes(outcome) == ["E_HANDOFF_TARGET"] and "one target per run" in outcome.findings[0].message
    assert tree(other) == {}


# ---------------------------------------------------------------------------
# 3.3 openspec


def test_a_missing_openspec_is_refused(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(osc.shutil, "which", lambda name: None)
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    outcome = run_handoff(run, target)
    assert outcome.exit_code == 2 and codes(outcome) == ["E_OPENSPEC_MISSING"]
    assert tree(target) == {} and not record_path(run).exists()


def test_an_old_openspec_is_refused(tmp_path: Path, fake: FakeOpenSpec) -> None:
    fake.version = "1.14.0"
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    outcome = run_handoff(run, target)
    assert outcome.exit_code == 2 and codes(outcome) == ["E_OPENSPEC_VERSION"]
    assert "1.14.0" in outcome.findings[0].message and "1.15.0" in outcome.findings[0].message
    assert tree(target) == {} and fake.calls == [["--version"]]


# ---------------------------------------------------------------------------
# 4.1 init


@pytest.mark.parametrize(
    ("runner", "tools"),
    [
        ("claude", "claude"),
        ("codex", "codex"),
        ("gemini", "gemini"),
        ("copilot", "github-copilot"),
        ("custom", "none"),
    ],
)
def test_init_tools_follow_the_runner(tmp_path: Path, fake: FakeOpenSpec, runner: str, tools: str) -> None:
    run = make_run(tmp_path, runner=runner)
    target = make_target(tmp_path)
    outcome = run_handoff(run, target)
    assert outcome.exit_code == 0, [f.render() for f in outcome.findings]
    assert fake.argv("init") == [
        [
            "init",
            str(target.resolve()),
            "--tools",
            tools,
            "--profile",
            "core",
            "--no-animation",
            "--no-copilot-cloud",
        ]
    ]
    assert outcome.initialized and outcome.tools == tools


def test_tools_flag_overrides_the_runner(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path, runner="custom")
    run_handoff(run, make_target(tmp_path), tools="claude,codex")
    assert fake.argv("init")[0][3] == "claude,codex"


def test_an_initialized_target_is_not_reinitialized(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    write_text_atomic(target / "openspec" / "config.yaml", "schema: spec-driven\n")
    write_text_atomic(target / "openspec" / "specs" / "billing" / "spec.md", "# billing\n")
    write_text_atomic(target / ".claude" / "skills" / "mine" / "SKILL.md", "mine\n")
    before = {k: v for k, v in tree(target).items() if not k.startswith("openspec/config")}
    outcome = run_handoff(run, target)
    assert outcome.exit_code == 0 and not outcome.initialized
    assert fake.argv("init") == []
    after = tree(target)
    assert all(after[k] == v for k, v in before.items())


# ---------------------------------------------------------------------------
# 4.2 config


def _config(target: Path) -> tuple[str, dict]:
    text = (target / "openspec" / "config.yaml").read_text(encoding="utf-8")
    return text, yaml.safe_load(text)


def test_a_fresh_target_gets_the_port_context_and_guidance(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    outcome = run_handoff(run, target)
    assert "W_HANDOFF_KEPT" not in codes(outcome)
    text, data = _config(target)
    assert data["schema"] == "spec-driven"
    context = data["context"]
    for phrase in (
        "estate",
        "run-run-a",
        "Go 1.23, Gin and GORM",
        "openspec/target-architecture.md",
        "RULE-NNN",
        "<change-id>/h<N>",
        ".derive-spec/run.json",
        "same",
        "meets",
        "expected_diff",
    ):
        assert phrase in context, phrase
    assert data["operations"]["apply"]["guidance"] == APPLY_GUIDANCE
    assert data["operations"]["archive"]["guidance"] == ARCHIVE_GUIDANCE
    assert "rules" not in data
    assert "# Per-operation guidance (optional)" in text  # init's comments survive
    assert "#     Write all artifacts in Spanish" in text


def test_an_open_stack_and_no_architecture_are_said(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path, stack=None, architecture=None)
    target = make_target(tmp_path)
    run_handoff(run, target)
    context = _config(target)[1]["context"]
    assert "still open" in context and "target-architecture.md" not in context
    assert not (target / "openspec" / "target-architecture.md").exists()


def test_a_hand_written_context_survives(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    write_text_atomic(
        target / "openspec" / "config.yaml",
        "schema: spec-driven\n# my notes\ncontext: |\n  Our own words.\n\n# trailing comment\n",
    )
    outcome = run_handoff(run, target)
    kept = [f for f in outcome.findings if f.code == "W_HANDOFF_KEPT"]
    assert [f.element for f in kept] == ["context"]
    text, data = _config(target)
    assert data["context"] == "Our own words.\n"
    assert data["operations"]["apply"]["guidance"] == APPLY_GUIDANCE  # still added
    assert "# my notes" in text and "# trailing comment" in text


def test_operator_guidance_is_kept_and_ours_appended(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    write_text_atomic(
        target / "openspec" / "config.yaml",
        "schema: spec-driven\noperations:\n  apply:\n    guidance:\n      - Keep summaries short\n"
        "# after operations\nrules:\n  proposal:\n    - Be brief\n",
    )
    run_handoff(run, target)
    text, data = _config(target)
    assert data["operations"]["apply"]["guidance"] == ["Keep summaries short", *APPLY_GUIDANCE]
    assert data["operations"]["archive"]["guidance"] == ARCHIVE_GUIDANCE
    assert data["rules"] == {"proposal": ["Be brief"]}  # untouched: no port rule added
    assert "# after operations" in text


def test_a_repeated_handoff_adds_no_duplicates(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    first = _config(target)[0]
    second = run_handoff(run, target)
    text, _ = _config(target)
    assert text == first
    for entry in [*APPLY_GUIDANCE, *ARCHIVE_GUIDANCE]:
        assert text.count(entry) == 1
    assert "W_HANDOFF_KEPT" not in codes(second)


def test_another_default_schema_is_kept(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    write_text_atomic(target / "openspec" / "config.yaml", "schema: my-flow\n")
    outcome = run_handoff(run, target)
    assert [f.element for f in outcome.findings if f.code == "W_HANDOFF_KEPT"] == ["schema"]
    assert _config(target)[1]["schema"] == "my-flow"


# ---------------------------------------------------------------------------
# 4.3 schema install


def _schema_dir(target: Path) -> Path:
    return target / "openspec" / "schemas" / SCHEMA_NAME


def test_the_schema_is_installed_when_absent(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    for rel, data in schema_bundle().items():
        assert (_schema_dir(target) / rel).read_bytes() == data
    record = load_record(run)
    assert record is not None
    assert f"openspec/schemas/{SCHEMA_NAME}/schema.yaml" in record.files


def test_an_unedited_schema_is_replaced(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    # simulate an older bundled copy: the target holds what the record says handoff wrote
    old = b"name: legacy-port\nversion: 0\n"
    (_schema_dir(target) / "schema.yaml").write_bytes(old)
    record_file = record_path(run)
    record = json.loads(record_file.read_text(encoding="utf-8"))
    record["files"][f"openspec/schemas/{SCHEMA_NAME}/schema.yaml"] = hashlib.sha256(old).hexdigest()
    write_text_atomic(record_file, json.dumps(record))
    outcome = run_handoff(run, target)
    assert "W_HANDOFF_KEPT" not in codes(outcome)
    assert (_schema_dir(target) / "schema.yaml").read_bytes() == schema_bundle()["schema.yaml"]


def test_an_edited_schema_survives(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    edited = _schema_dir(target) / "templates" / "acceptance.md"
    edited.write_text("# our own acceptance template\n", encoding="utf-8")
    outcome = run_handoff(run, target)
    kept = [f for f in outcome.findings if f.code == "W_HANDOFF_KEPT"]
    assert [f.element for f in kept] == [f"openspec/schemas/{SCHEMA_NAME}/templates/acceptance.md"]
    assert edited.read_text(encoding="utf-8") == "# our own acceptance template\n"
    outcome = run_handoff(run, target)  # still edited relative to the last export: still kept
    assert "W_HANDOFF_KEPT" in codes(outcome)


# ---------------------------------------------------------------------------
# 5.1 change exports


def test_gate_passed_changes_land_pinned_and_restamped(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_tree = tree(run / "openspec" / "changes")
    outcome = run_handoff(run, target)
    assert outcome.exit_code == 0, [f.render() for f in outcome.findings]
    assert outcome.exported == ["derive-setup", "derive-alpha"]
    for change_id in outcome.exported:
        change = target / "openspec" / "changes" / change_id
        for rel in ("proposal.md", "design.md", "tasks.md", "tests/acceptance.md", "parity/scenarios.json"):
            assert (change / rel).is_file(), rel
        assert any((change / "specs").rglob("spec.md"))
        meta = yaml.safe_load((change / ".openspec.yaml").read_text(encoding="utf-8"))
        assert meta == {"schema": SCHEMA_NAME, "created": __import__("datetime").date(2026, 11, 4)}
        acceptance = (change / "tests" / "acceptance.md").read_text(encoding="utf-8")
        assert acceptance.startswith("<!-- exported by ds2 handoff from run run-run-a")
        assert "DO NOT EDIT" not in acceptance and "correct what the legacy" in acceptance
        assert "## RULE-" in acceptance
        run_acceptance = (run / "openspec" / "changes" / change_id / "tests" / "acceptance.md").read_text(
            encoding="utf-8"
        )
        assert "generated by ds2 parity prepare — DO NOT EDIT" in run_acceptance
    assert tree(run / "openspec" / "changes") == run_tree  # the run copy is untouched
    assert not (target / "openspec" / "changes" / "derive-beta").exists()
    unexported = [f for f in outcome.findings if f.code == "W_HANDOFF_UNEXPORTED"]
    assert [f.element for f in unexported] == ["derive-beta"] and outcome.unexported == ["derive-beta"]


def test_an_in_place_fix_survives_a_repeated_handoff(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path, failed=False)
    target = make_target(tmp_path)
    run_handoff(run, target)
    spec = target / "openspec" / "changes" / "derive-alpha" / "specs" / "cap" / "spec.md"
    spec.write_text(spec.read_text(encoding="utf-8") + "\n<!-- fixed in place -->\n", encoding="utf-8")
    fixed = spec.read_bytes()
    outcome = run_handoff(run, target)
    assert outcome.exit_code == 0 and outcome.exported == []
    assert outcome.kept == ["derive-setup", "derive-alpha"]
    assert spec.read_bytes() == fixed


def test_an_archived_export_is_not_re_exported(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path, failed=False)
    target = make_target(tmp_path)
    run_handoff(run, target)
    changes = target / "openspec" / "changes"
    (changes / "derive-setup").rename(changes / "archive" / "2026-11-06-derive-setup")
    outcome = run_handoff(run, target)
    assert outcome.exported == [] and "derive-setup" in outcome.kept
    assert not (changes / "derive-setup").exists()


def test_a_newly_passed_change_is_exported_alone(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    state_file = run / ".derive-spec" / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state["propose"]["changes"][2].update(status="gate-passed", ruleIds=["RULE-002"])
    write_text_atomic(state_file, json.dumps(state))
    ctx, _ = load_run(run)
    assert ctx is not None
    prepare(ctx)
    outcome = run_handoff(run, target)
    assert outcome.exported == ["derive-beta"] and outcome.kept == ["derive-setup", "derive-alpha"]
    assert outcome.unexported == []
    record = load_record(run)
    assert record is not None and record.exported_ids() == ["derive-setup", "derive-alpha", "derive-beta"]
    assert fake.argv("validate")[-1][1] == "derive-beta"  # the gate checks this invocation's exports


# ---------------------------------------------------------------------------
# 5.2 index, architecture, harness


def test_index_and_architecture_are_exported(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    assert (target / "openspec" / "INDEX.md").read_bytes() == (run / "openspec" / "INDEX.md").read_bytes()
    architecture = (target / "openspec" / "target-architecture.md").read_text(encoding="utf-8")
    assert architecture == "# Target architecture\n\nHexagonal services.\n"


def test_an_edited_index_is_kept_and_an_unedited_one_replaced(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    index = target / "openspec" / "INDEX.md"

    # unedited in the target: a re-prepared run index replaces it
    ctx, _ = load_run(run)
    assert ctx is not None
    write_text_atomic(run / "openspec" / "INDEX.md", "# regenerated\n")
    outcome = run_handoff(run, target)
    assert index.read_text(encoding="utf-8") == "# regenerated\n" and "W_HANDOFF_KEPT" not in codes(outcome)

    # edited in the target: kept, and named
    index.write_text("# our order\n", encoding="utf-8")
    write_text_atomic(run / "openspec" / "INDEX.md", "# regenerated again\n")
    outcome = run_handoff(run, target)
    assert index.read_text(encoding="utf-8") == "# our order\n"
    assert [f.element for f in outcome.findings if f.code == "W_HANDOFF_KEPT"] == ["openspec/INDEX.md"]


def test_the_architecture_is_written_only_when_absent(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    write_text_atomic(target / "openspec" / "target-architecture.md", "# ours\n")
    write_text_atomic(target / "openspec" / "config.yaml", "schema: spec-driven\n")
    run_handoff(run, target)
    assert (target / "openspec" / "target-architecture.md").read_text(encoding="utf-8") == "# ours\n"


def test_the_harness_is_exported_and_filled_adapters_survive(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    outcome = run_handoff(run, target)
    harness = target / ".derive-spec" / "parity"
    assert (harness / "harness.py").read_bytes() == (
        run / ".derive-spec" / "parity" / "harness.py"
    ).read_bytes()
    assert sorted(p.name for p in (harness / "adapters").iterdir()) == [
        "act.py",
        "align.py",
        "checks.py",
        "deliberate.py",
        "mutate.py",
        "normalize.py",
        "read_db.py",
        "trace.py",
    ]
    assert harness / "harness.py" in outcome.written

    # filled in under the current harness: kept, and nothing to warn about
    adapter = harness / "adapters" / "act.py"
    adapter.write_text("def perform(client, side, scenario):\n    return [client.call('GET', '/')]\n")
    outcome = run_handoff(run, target)
    assert adapter.read_text(encoding="utf-8").endswith("client.call('GET', '/')]\n")
    assert ".derive-spec/parity/adapters/act.py" in outcome.kept_files
    assert not [f for f in outcome.findings if f.code == "W_PARITY_HARNESS_KEPT"]


def test_filled_adapters_under_an_older_harness_are_kept_with_a_warning(
    tmp_path: Path, fake: FakeOpenSpec
) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    harness = target / ".derive-spec" / "parity"
    old = Path(__file__).parent / "fixtures" / "parity-harness-2b73a71"
    (harness / "harness.py").write_bytes((old / "harness.py.txt").read_bytes())  # an earlier ds2's
    (harness / "adapters" / "act.py").write_text("def perform(scenario):\n    ...\n", encoding="utf-8")
    before = tree(harness)
    outcome = run_handoff(run, target)
    assert tree(harness) == before
    (warning,) = [f for f in outcome.findings if f.code == "W_PARITY_HARNESS_KEPT"]
    assert "adapters/act.py was edited" in warning.message
    assert outcome.exit_code == 0  # a warning never changes handoff's exit


def test_an_unedited_exported_harness_follows_the_run(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    run_home = run / ".derive-spec" / "parity"
    old = Path(__file__).parent / "fixtures" / "parity-harness-2b73a71"

    def put_old_set(home: Path) -> None:
        for name in ("checks.py", "deliberate.py", "normalize.py"):
            (home / "adapters" / name).unlink()
        for source in old.rglob("*.py.txt"):
            (home / source.relative_to(old).as_posix()[: -len(".txt")]).write_bytes(source.read_bytes())

    put_old_set(run_home)  # a run an earlier ds2 prepared
    target = make_target(tmp_path)
    run_handoff(run, target)
    target_home = target / ".derive-spec" / "parity"
    put_old_set(target_home)  # the target holds that set exactly as that earlier ds2 exported it
    (run / "openspec" / "config.yaml").write_text("schema: spec-driven\n", encoding="utf-8")
    ctx, findings = load_run(run)
    assert ctx is not None, findings
    prepare(ctx, "http")  # the run is re-prepared for HTTP after the first handoff
    outcome = run_handoff(run, target)
    assert tree(target_home) == tree(run_home)
    record = load_record(run)
    assert record is not None
    for rel in ("harness.py", "adapters/act.py", "adapters/align.py", "adapters/read_db.py"):
        assert target_home / rel in outcome.written, rel
        assert record.files[f".derive-spec/parity/{rel}"] == tree(run_home)[rel], rel
    assert not [f for f in outcome.findings if f.code == "W_PARITY_HARNESS_KEPT"]


# ---------------------------------------------------------------------------
# 5.3 the record and the pointer


def test_the_record_names_every_exported_file(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    record = load_record(run)
    assert record is not None
    assert record.runId == "run-run-a" and record.target == str(target.resolve())
    assert (record.schemaName, record.schemaVersion) == (SCHEMA_NAME, SCHEMA_VERSION)
    assert record.openspecVersion == "1.15.0" and record.tools == "claude" and record.at
    assert record.exported_ids() == ["derive-setup", "derive-alpha"]
    for export in record.exports:
        change = target / "openspec" / "changes" / export.changeId
        on_disk = tree(change)
        assert export.files == on_disk  # one sha256 for every file written there


def test_the_record_is_extended_never_truncated(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    first = load_record(run)
    run_handoff(run, target)
    second = load_record(run)
    assert first is not None and second is not None
    assert second.exports == first.exports and len(second.history) == 2
    assert second.history[1].exported == [] and second.history[1].kept == ["derive-setup", "derive-alpha"]


def test_machine_local_paths_stay_in_the_pointer(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    write_text_atomic(target / ".gitignore", "node_modules/")
    outcome = run_handoff(run, target)
    pointer = json.loads(pointer_path(target).read_text(encoding="utf-8"))
    legacy_root = str(tmp_path / "legacy-src")
    assert pointer == {
        "runId": "run-run-a",
        "run": str(run.resolve()),
        "legacyRoot": legacy_root,
        "legacyCommit": "",  # the fixture's snapshot recorded no commit (a run before D9, or no git)
    }
    assert (target / ".gitignore").read_text(encoding="utf-8") == "node_modules/\n.derive-spec/run.json\n"
    written_in_target = [p for p in outcome.written if target.resolve() in p.resolve().parents]
    assert written_in_target
    for path in written_in_target:
        if path.resolve() == pointer_path(target).resolve():
            continue
        text = path.read_text(encoding="utf-8")
        assert str(run.resolve()) not in text and str(run) not in text, path
        assert legacy_root not in text, path
    run_handoff(run, target)
    assert (target / ".gitignore").read_text(encoding="utf-8").count(".derive-spec/run.json") == 1


# ---------------------------------------------------------------------------
# 6.1 prepare keeps handed-off changes


def test_prepare_skips_handed_off_changes(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    run_handoff(run, make_target(tmp_path))
    # hand-craft the frozen subset: only derive-setup counts as exported
    record_file = record_path(run)
    record = json.loads(record_file.read_text(encoding="utf-8"))
    record["exports"] = [e for e in record["exports"] if e["changeId"] == "derive-setup"]
    write_text_atomic(record_file, json.dumps(record))
    setup_dir = run / "openspec" / "changes" / "derive-setup"
    alpha_dir = run / "openspec" / "changes" / "derive-alpha"
    frozen = tree(setup_dir)
    (alpha_dir / "tests" / "acceptance.md").unlink()

    ctx, _ = load_run(run)
    assert ctx is not None
    result = prepare(ctx)
    assert tree(setup_dir) == frozen
    assert str(setup_dir) in result.kept
    assert (alpha_dir / "tests" / "acceptance.md").is_file()
    assert run / "openspec" / "INDEX.md" in result.written


def test_an_unreadable_record_keeps_the_freeze(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    run_handoff(run, make_target(tmp_path))
    write_text_atomic(record_path(run), "{not json")
    frozen = tree(run / "openspec" / "changes")
    ctx, _ = load_run(run)
    assert ctx is not None
    result = prepare(ctx)
    assert [f.code for f in result.findings] == ["E_CONFIG"]
    assert tree(run / "openspec" / "changes") == frozen


# ---------------------------------------------------------------------------
# 6.2 the freeze


@pytest.mark.parametrize(
    "argv",
    [
        ["run", "{src}", "--output", "{run}", "--force"],
        ["extract", "{src}", "--output", "{run}", "--force"],
        ["group", "{run}", "--force"],
        ["propose", "{run}", "--force"],
    ],
)
def test_force_over_a_handed_off_run_is_refused(
    tmp_path: Path, fake: FakeOpenSpec, monkeypatch, argv: list[str]
) -> None:  # type: ignore[no-untyped-def]
    run = make_run(tmp_path)
    run_handoff(run, make_target(tmp_path))
    source = tmp_path / "legacy-src"
    source.mkdir()
    write_text_atomic(run / ".derive-spec" / "journal.jsonl", '{"type": "stage"}\n')
    before = tree(run)
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: StubRunner())
    args = [a.format(src=source, run=run) for a in argv]
    result = CliRunner().invoke(app, args)
    assert result.exit_code == 2, result.output
    assert "E_HANDOFF_FROZEN" in result.output and "new output directory" in result.output
    assert tree(run) == before  # nothing discarded


def test_resume_over_a_handed_off_run_is_unchanged(tmp_path: Path, fake: FakeOpenSpec, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = make_run(tmp_path, failed=False)
    run_handoff(run, make_target(tmp_path))
    state_file = run / ".derive-spec" / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state["propose"]["status"] = "done"
    write_text_atomic(state_file, json.dumps(state))
    stub = StubRunner()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    changes_before = tree(run / "openspec" / "changes")
    source = tmp_path / "legacy-src"
    source.mkdir()
    result = CliRunner().invoke(app, ["run", str(source), "--output", str(run), "--resume", "--json"])
    assert result.exit_code == 0, result.output
    assert not stub.calls and record_path(run).is_file()
    assert tree(run / "openspec" / "changes") == changes_before


# ---------------------------------------------------------------------------
# 6.3 parity commands from the target


def test_parity_status_and_record_from_the_target(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    cli = CliRunner()
    from_run = cli.invoke(app, ["parity", "status", str(run), "--json"])
    from_target = cli.invoke(app, ["parity", "status", str(target), "--json"])
    assert from_target.exit_code == from_run.exit_code == 1  # verdicts missing
    assert json.loads(from_target.output) == json.loads(from_run.output)

    before = tree(target)
    recorded = cli.invoke(
        app, ["parity", "record", "--stdin", str(target), "--json"], input=_verdicts(run, "derive-setup")
    )
    assert recorded.exit_code == 0, recorded.output
    assert json.loads(parity_path(run).read_text(encoding="utf-8"))["records"][0]["change"] == "derive-setup"
    assert tree(target) == before  # verdicts land in the run, nothing in the target


def test_a_dangling_pointer_is_reported(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    (run / ".derive-spec" / "state.json").unlink()
    result = CliRunner().invoke(app, ["parity", "status", str(target), "--json"])
    assert result.exit_code == 2
    finding = json.loads(result.output)["findings"][0]
    assert finding["code"] == "E_CONFIG" and str(run.resolve()) in finding["message"]


# ---------------------------------------------------------------------------
# 7.1 the command


def test_cli_handoff_payload_and_clean_repeat(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    cli = CliRunner()
    first = cli.invoke(app, ["handoff", "export", str(run), "--into", str(target), "--json"])
    assert first.exit_code == 0, first.output
    payload = json.loads(first.output)
    assert payload["target"] == str(target.resolve()) and payload["runId"] == "run-run-a"
    assert payload["exported"] == ["derive-setup", "derive-alpha"] and payload["unexported"] == [
        "derive-beta"
    ]
    assert payload["kept"] == [] and payload["written"]
    assert [f["code"] for f in payload["findings"]] == ["W_HANDOFF_UNEXPORTED"]
    assert fake.argv("schema") == [["schema", "validate", SCHEMA_NAME, "--json"]]
    assert sorted(c[1] for c in fake.argv("validate")) == ["derive-alpha", "derive-setup"]
    assert all("--strict" in c for c in fake.argv("validate"))

    second = cli.invoke(app, ["handoff", "export", str(run), "--into", str(target), "--json"])
    assert second.exit_code == 0, second.output
    again = json.loads(second.output)
    assert again["exported"] == [] and again["kept"] == ["derive-setup", "derive-alpha"]
    assert [f["code"] for f in again["findings"]] == ["W_HANDOFF_UNEXPORTED"]  # nothing new to report
    assert all(str(target.resolve()) not in w for w in again["written"])  # nothing rewritten in the target


def test_cli_gate_failure_keeps_files_and_exits_1(tmp_path: Path, fake: FakeOpenSpec) -> None:
    fake.invalid_changes = {"derive-alpha"}
    fake.schema_valid = False
    run = make_run(tmp_path, failed=False)
    target = make_target(tmp_path)
    result = CliRunner().invoke(app, ["handoff", "export", str(run), "--into", str(target), "--json"])
    assert result.exit_code == 1, result.output
    gate = [f for f in json.loads(result.output)["findings"] if f["code"] == "E_GATE_FAILED"]
    assert sorted(f["element"] for f in gate) == ["derive-alpha", SCHEMA_NAME]
    assert (target / "openspec" / "changes" / "derive-alpha" / "proposal.md").is_file()  # kept


def test_cli_refusal_exits_2(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    result = CliRunner().invoke(
        app, ["handoff", "export", str(run), "--into", str(tmp_path / "nope"), "--json"]
    )
    assert result.exit_code == 2
    assert json.loads(result.output)["findings"][0]["code"] == "E_HANDOFF_TARGET"


# ---------------------------------------------------------------------------
# the command group (add-handoff-reconciliation D12)


def test_the_handoff_group_lists_export_and_check() -> None:
    result = CliRunner().invoke(app, ["handoff", "--help"])
    assert result.exit_code == 0
    assert "export" in result.output and "check" in result.output


def test_the_old_handoff_form_is_a_usage_error(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    before_run, before_target = tree(run), tree(target)
    result = CliRunner().invoke(app, ["handoff", str(run), "--into", str(target), "--json"])
    assert result.exit_code == 2
    assert tree(run) == before_run and tree(target) == before_target
    assert fake.calls == []


# ---------------------------------------------------------------------------
# adoption (add-handoff-reconciliation D13): a port copied in by hand


def test_derived_changes_already_in_the_target_are_adopted(tmp_path: Path, fake: FakeOpenSpec) -> None:
    import shutil

    run = make_run(tmp_path, failed=False)
    target = make_target(tmp_path)
    changes = target / "openspec" / "changes"
    shutil.copytree(run / "openspec" / "changes" / "derive-setup", changes / "derive-setup")
    shutil.copytree(
        run / "openspec" / "changes" / "derive-alpha", changes / "archive" / "2026-11-04-derive-alpha"
    )
    archived = changes / "archive" / "2026-11-04-derive-alpha"
    before = {"setup": tree(changes / "derive-setup"), "alpha": tree(archived)}

    acceptance_before = {
        name: (directory / "tests" / "acceptance.md").read_text(encoding="utf-8")
        for name, directory in (("setup", changes / "derive-setup"), ("alpha", archived))
    }

    outcome = run_handoff(run, target)
    assert outcome.exit_code == 0, [f.render() for f in outcome.findings]
    assert outcome.adopted == ["derive-setup", "derive-alpha"]
    assert outcome.exported == [] and outcome.kept == []
    rewritten = {".openspec.yaml", "tests/acceptance.md"}
    for name, directory in (("setup", changes / "derive-setup"), ("alpha", archived)):
        meta = (directory / ".openspec.yaml").read_text(encoding="utf-8")
        assert meta == "schema: legacy-port\ncreated: 2026-11-04\n"
        after = tree(directory)
        assert {k: v for k, v in after.items() if k not in rewritten} == {
            k: v for k, v in before[name].items() if k not in rewritten
        }
        # 10.6 (D28): the prepare banner is re-stamped as the export banner, nothing else
        acceptance = (directory / "tests" / "acceptance.md").read_text(encoding="utf-8")
        assert acceptance.startswith("<!-- exported by ds2 handoff from run run-run-a at ")
        assert "DO NOT EDIT" not in acceptance and "DO NOT EDIT" in acceptance_before[name]
        assert acceptance.split("-->", 1)[1] == acceptance_before[name].split("-->", 1)[1]
        assert directory / "tests" / "acceptance.md" in outcome.written
    record = load_record(run)
    assert record is not None
    assert [(e.changeId, e.adopted) for e in record.exports] == [
        ("derive-setup", True),
        ("derive-alpha", True),
    ]
    assert record.exports[0].files == tree(changes / "derive-setup")
    assert record.history[-1].adopted == ["derive-setup", "derive-alpha"]
    assert outcome.payload()["adopted"] == ["derive-setup", "derive-alpha"]

    assert record.exports[1].files == tree(archived)
    pair, findings = resolve_pair(target)
    assert pair is not None, findings
    assert {(k.key, k.classification) for c in reconcile(pair).changes for k in c.keys.values()} == {
        ("RULE-001", "untouched"),
        ("RULE-002", "untouched"),
    }

    snapshot = tree(target)
    again = run_handoff(run, target)
    assert again.adopted == [] and again.kept == ["derive-setup", "derive-alpha"]
    assert all(target.resolve() not in p.resolve().parents or p.name in ("run.json",) for p in again.written)
    assert tree(changes / "derive-setup") == record.exports[0].files
    assert tree(target) == snapshot  # a repeated handoff writes nothing


def test_an_adopted_change_without_the_prepare_banner_keeps_its_acceptance(
    tmp_path: Path, fake: FakeOpenSpec
) -> None:
    import shutil

    run = make_run(tmp_path, failed=False)
    target = make_target(tmp_path)
    copy = target / "openspec" / "changes" / "derive-setup"
    shutil.copytree(run / "openspec" / "changes" / "derive-setup", copy)
    acceptance = copy / "tests" / "acceptance.md"
    hand = "<!-- our notes -->\n" + acceptance.read_text(encoding="utf-8").split("-->", 1)[1]
    acceptance.write_text(hand, encoding="utf-8")
    outcome = run_handoff(run, target)
    assert outcome.adopted == ["derive-setup"]
    assert acceptance.read_text(encoding="utf-8") == hand and acceptance not in outcome.written


# ---------------------------------------------------------------------------
# guidance is appended as text: the operator's lines survive as written


HAND_WRAPPED = """schema: spec-driven

context: |
  A hand-written port context.

operations:
  apply:
    guidance:
    - Implement changes strictly in openspec/INDEX.md order; the bootstrap change
      lands first.
    # keep this comment
    - >-
      After implementing, run the parity stack:
      `make parity CHANGE=<change-id>`.
  archive:
    guidance:
    - Only archive a change whose tasks are fully ticked, whose tests pass, and
      whose every parity scenario has a verdict.

parity:
  harness: parity/acts.py
"""


def _is_subsequence(lines: list[str], within: list[str]) -> bool:
    it = iter(within)
    return all(any(line == other for other in it) for line in lines)


def test_appended_guidance_keeps_every_hand_written_line(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    config = target / "openspec" / "config.yaml"
    write_text_atomic(config, HAND_WRAPPED)
    original = yaml.safe_load(HAND_WRAPPED)

    outcome = run_handoff(run, target)
    assert outcome.exit_code == 0, [f.render() for f in outcome.findings]
    text = config.read_text(encoding="utf-8")
    assert _is_subsequence(HAND_WRAPPED.splitlines(), text.splitlines())
    data = yaml.safe_load(text)
    assert (
        data["operations"]["apply"]["guidance"]
        == original["operations"]["apply"]["guidance"] + APPLY_GUIDANCE
    )
    assert data["operations"]["archive"]["guidance"] == (
        original["operations"]["archive"]["guidance"] + ARCHIVE_GUIDANCE
    )
    assert data["parity"] == original["parity"] and data["context"] == original["context"]
    assert "# keep this comment" in text

    run_handoff(run, target)  # nothing new to append: the file is untouched
    assert config.read_text(encoding="utf-8") == text


def test_a_missing_operation_is_added_as_text(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    config = target / "openspec" / "config.yaml"
    only_apply = (
        "schema: spec-driven\n\noperations:\n  apply:\n    guidance:\n"
        "      - Mine, wrapped\n        by hand.\n"
    )
    write_text_atomic(config, only_apply)
    run_handoff(run, target)
    text = config.read_text(encoding="utf-8")
    assert _is_subsequence(only_apply.splitlines(), text.splitlines())
    data = yaml.safe_load(text)
    assert data["operations"]["apply"]["guidance"] == ["Mine, wrapped by hand.", *APPLY_GUIDANCE]
    assert data["operations"]["archive"]["guidance"] == ARCHIVE_GUIDANCE


def test_a_flow_style_block_falls_back_to_a_rewrite(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    config = target / "openspec" / "config.yaml"
    write_text_atomic(config, "schema: spec-driven\noperations:\n  apply: {guidance: [Mine]}\n")
    run_handoff(run, target)
    data = yaml.safe_load(config.read_text(encoding="utf-8"))
    assert data["operations"]["apply"]["guidance"] == ["Mine", *APPLY_GUIDANCE]
    assert data["operations"]["archive"]["guidance"] == ARCHIVE_GUIDANCE


# ---------------------------------------------------------------------------
# fix-review-findings 10.4: a config edit parses or writes nothing (D22)


@pytest.mark.parametrize(
    ("text", "keys"),
    [
        (
            "schema: spec-driven\noperations: {\n  apply: {guidance: [Keep summaries short]}\n}\n",
            {"context", "operations"},
        ),
        ("{}\n", {"schema", "context", "operations"}),
        ("{schema: spec-driven}\n", {"context", "operations"}),
        ("schema: spec-driven\n...\n", {"context", "operations"}),
    ],
    ids=["flow-operations", "empty-flow", "flow-schema", "document-end"],
)
def test_a_config_edit_parses_or_keeps_the_file(
    tmp_path: Path, fake: FakeOpenSpec, text: str, keys: set[str]
) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    config = target / "openspec" / "config.yaml"
    write_text_atomic(config, text)
    before = hashlib.sha256(config.read_bytes()).hexdigest()
    outcome = run_handoff(run, target)
    after = config.read_text(encoding="utf-8")
    if hashlib.sha256(config.read_bytes()).hexdigest() == before:
        kept = {f.element for f in outcome.findings if f.code == "W_HANDOFF_KEPT"}
        assert keys <= kept, [f.render() for f in outcome.findings]
        assert config not in outcome.written
        return
    original = yaml.safe_load(text) or {}
    data = yaml.safe_load(after)
    assert data["schema"] == "spec-driven" and data["context"].startswith("Port of the legacy system")
    for op, ours in (("apply", APPLY_GUIDANCE), ("archive", ARCHIVE_GUIDANCE)):
        mine = ((original.get("operations") or {}).get(op) or {}).get("guidance") or []
        assert data["operations"][op]["guidance"] == [*mine, *ours]


def test_a_document_end_marker_keeps_the_context_inside_the_document(
    tmp_path: Path, fake: FakeOpenSpec
) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    config = target / "openspec" / "config.yaml"
    write_text_atomic(config, "schema: spec-driven\n...\n# trailing note\n")
    outcome = run_handoff(run, target)
    assert "W_HANDOFF_KEPT" not in codes(outcome), [f.render() for f in outcome.findings]
    text = config.read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    state = RunStateDoc.model_validate_json((run / ".derive-spec" / "state.json").read_text(encoding="utf-8"))
    assert data["context"] == port_context(state, True)
    assert data["operations"]["apply"]["guidance"] == APPLY_GUIDANCE
    assert text.endswith("...\n# trailing note\n")


# ---------------------------------------------------------------------------
# fix-review-findings 10.5: absent harness files follow the run's set (D23)

OLD_HARNESS = Path(__file__).parent / "fixtures" / "parity-harness-2b73a71"


def _http_target(tmp_path: Path) -> Path:
    target = make_target(tmp_path)
    config = "schema: spec-driven\nparity:\n  interface: http\n"
    write_text_atomic(target / "openspec" / "config.yaml", config)
    return target


def test_a_first_export_of_a_shipped_set_installs_the_target_templates(
    tmp_path: Path, fake: FakeOpenSpec
) -> None:
    run = make_run(tmp_path)
    run_home = run / ".derive-spec" / "parity"
    for name in ("checks.py", "deliberate.py", "normalize.py"):
        (run_home / "adapters" / name).unlink()  # a run an earlier ds2 prepared
    for source in OLD_HARNESS.rglob("*.py.txt"):
        rel = source.relative_to(OLD_HARNESS).as_posix()[: -len(".txt")]
        (run_home / rel).write_bytes(source.read_bytes())
    target = _http_target(tmp_path)
    outcome = run_handoff(run, target)
    target_home = target / ".derive-spec" / "parity"
    templates = {rel: text.encode("utf-8") for rel, text in harness_files("http").items()}
    assert tree(target_home) == {rel: hashlib.sha256(data).hexdigest() for rel, data in templates.items()}
    assert not [f for f in outcome.findings if f.code == "W_PARITY_HARNESS_KEPT"]


def test_a_first_export_of_a_filled_set_keeps_it_whole(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    run_home = run / ".derive-spec" / "parity"
    (run_home / "adapters" / "act.py").write_text("def perform(client, side, scenario):\n    return []\n")
    (run_home / "adapters" / "client_helpers.py").write_text("BASE = '/api'\n")  # an operator's helper
    target = _http_target(tmp_path)
    run_handoff(run, target)
    assert tree(target / ".derive-spec" / "parity") == tree(run_home)


# ---------------------------------------------------------------------------
# add-test-first-port-closure 10: guidance entries, the ledger on export, the v2 upgrade


def test_an_earlier_target_gains_only_the_new_guidance(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    config = target / "openspec" / "config.yaml"
    data = yaml.safe_load(config.read_text(encoding="utf-8"))
    # roll the target back to the version-1 guidance: everything but the ledger entries
    v1_apply = [g for g in APPLY_GUIDANCE if "test-plan" not in g]
    v1_archive = [g for g in ARCHIVE_GUIDANCE if "test-plan" not in g]
    data["operations"] = {"apply": {"guidance": v1_apply}, "archive": {"guidance": v1_archive}}
    config.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    outcome = run_handoff(run, target)
    assert outcome.exit_code == 0, [f.render() for f in outcome.findings]
    after = yaml.safe_load(config.read_text(encoding="utf-8"))["operations"]
    assert after["apply"]["guidance"] == [*v1_apply, *(g for g in APPLY_GUIDANCE if "test-plan" in g)]
    assert after["archive"]["guidance"] == [*v1_archive, *(g for g in ARCHIVE_GUIDANCE if "test-plan" in g)]
    assert any("red" in g and "green" in g for g in after["apply"]["guidance"])
    assert any("closed: true" in g for g in after["archive"]["guidance"])


def test_the_exported_ledger_is_write_once(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path, failed=False)
    target = make_target(tmp_path)
    run_handoff(run, target)
    ledger = target / "openspec" / "changes" / "derive-setup" / "tests" / "test-plan.md"
    assert ledger.is_file() and "| RULE-001 |" in ledger.read_text(encoding="utf-8")
    ledger.write_text(
        ledger.read_text(encoding="utf-8").replace(
            "| red |", "| green | pytest -q |".replace(" | pytest -q |", " |")
        ),
        "utf-8",
    )
    filled = ledger.read_text(encoding="utf-8").replace(
        "|  |  | green |  |", "| tests/t.py | test_it | green | pytest -q |"
    )
    ledger.write_text(filled, encoding="utf-8")
    before = hashlib.sha256(ledger.read_bytes()).hexdigest()
    outcome = run_handoff(run, target)
    assert outcome.kept == ["derive-setup", "derive-alpha"] or set(outcome.kept) == {
        "derive-setup",
        "derive-alpha",
    }
    assert hashlib.sha256(ledger.read_bytes()).hexdigest() == before


def test_an_untouched_version_1_schema_copy_is_upgraded(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    # a target exported by version 1: schema.yaml says version 1, the two new templates do not exist,
    # and the record knows only the files version 1 shipped
    schema_dir = _schema_dir(target)
    v1_schema = schema_bundle()["schema.yaml"].replace(b"version: 2", b"version: 1")
    (schema_dir / "schema.yaml").write_bytes(v1_schema)
    for new in ("templates/test-plan.md", "templates/verify.md"):
        (schema_dir / new).unlink()
    record_file = record_path(run)
    record = json.loads(record_file.read_text(encoding="utf-8"))
    record["files"][f"openspec/schemas/{SCHEMA_NAME}/schema.yaml"] = hashlib.sha256(v1_schema).hexdigest()
    for new in ("templates/test-plan.md", "templates/verify.md"):
        record["files"].pop(f"openspec/schemas/{SCHEMA_NAME}/{new}")
    write_text_atomic(record_file, json.dumps(record))
    outcome = run_handoff(run, target)
    assert "W_HANDOFF_KEPT" not in codes(outcome), [f.render() for f in outcome.findings]
    for rel, data in schema_bundle().items():
        assert (schema_dir / rel).read_bytes() == data, rel
    assert (schema_dir / "templates" / "test-plan.md").is_file()


def test_an_edited_version_1_schema_copy_is_kept_and_still_reconciles(
    tmp_path: Path, fake: FakeOpenSpec
) -> None:
    run = make_run(tmp_path, failed=False)
    target = make_target(tmp_path)
    run_handoff(run, target)
    schema_dir = _schema_dir(target)
    edited = schema_bundle()["schema.yaml"].replace(b"version: 2", b"version: 1") + b"# our note\n"
    (schema_dir / "schema.yaml").write_bytes(edited)
    record_file = record_path(run)
    record = json.loads(record_file.read_text(encoding="utf-8"))
    for new in ("templates/test-plan.md", "templates/verify.md"):  # a version-1 record never had them
        (schema_dir / new).unlink()
        record["files"].pop(f"openspec/schemas/{SCHEMA_NAME}/{new}")
    write_text_atomic(record_file, json.dumps(record))
    outcome = run_handoff(run, target)
    kept = [f.element for f in outcome.findings if f.code == "W_HANDOFF_KEPT"]
    assert kept == [f"openspec/schemas/{SCHEMA_NAME}/schema.yaml"]
    assert (schema_dir / "schema.yaml").read_bytes() == edited
    assert not (schema_dir / "templates" / "test-plan.md").exists()  # the whole copy is kept
    pair, findings = resolve_pair(target)
    assert pair is not None and not findings
    assert not [f for f in reconcile(pair).findings if f.code == "E_HANDOFF_KEY"]


def test_a_pre_legacy_spec_template_is_upgraded_and_an_edited_one_kept(
    tmp_path: Path, fake: FakeOpenSpec
) -> None:
    """add-legacy-reference-in-specs 4.2: the same install record that upgraded version 1
    copies carries the `**Legacy**:` template line into an untouched target copy."""
    import re

    run = make_run(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    rel = f"openspec/schemas/{SCHEMA_NAME}/templates/spec.md"
    template = schema_bundle()["templates/spec.md"]
    before = re.sub(rb"\n\*\*Legacy\*\*: [^\n]*\n", b"", template)  # the template this change edits
    assert before != template and b"**Legacy**" not in before
    (target / rel).write_bytes(before)
    record_file = record_path(run)
    record = json.loads(record_file.read_text(encoding="utf-8"))
    record["files"][rel] = hashlib.sha256(before).hexdigest()
    write_text_atomic(record_file, json.dumps(record))
    outcome = run_handoff(run, target)
    assert "W_HANDOFF_KEPT" not in codes(outcome), [f.render() for f in outcome.findings]
    assert (target / rel).read_bytes() == template

    edited = before + b"<!-- our own note -->\n"
    (target / rel).write_bytes(edited)
    outcome = run_handoff(run, target)
    assert [f.element for f in outcome.findings if f.code == "W_HANDOFF_KEPT"] == [rel]
    assert (target / rel).read_bytes() == edited
