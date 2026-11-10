"""Drafted acts through `ds2 parity prepare` and handoff: per-change acts files, the
interface an acts store implies, and the target's write-once copy (groups 3 and 8)."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import FakeOpenSpec
from test_acts_model import act
from test_handoff import make_run, make_target
from test_parity_prepare import cli, codes, harness_text, parity_config, run_with_config
from typer.testing import CliRunner

from derive_spec_v2.acts import acts_path, write_acts
from derive_spec_v2.cli import app
from derive_spec_v2.handoff import run_handoff
from derive_spec_v2.models.acts import Act, ActsFile, stored
from derive_spec_v2.models.handoff import load_record
from derive_spec_v2.parity import load_run, prepare, prepare_target
from derive_spec_v2.textio import sha256_hex


def sha(path: Path) -> str:
    return sha256_hex(path.read_bytes())


def entry(key: str) -> dict:
    return stored(Act.model_validate(act(key=key)))


def put_acts(run: Path, *keys: str) -> dict[str, dict]:
    acts = {key: entry(key) for key in keys}
    write_acts(acts_path(run), ActsFile(runId="run-slice-a", acts=acts))
    return acts


def change_acts(workspace: Path, change: str) -> Path:
    return workspace / "openspec" / "changes" / change / "parity" / "acts.json"


def test_each_change_gets_its_own_rules_acts(tmp_path: Path) -> None:
    run = run_with_config(tmp_path)
    acts = put_acts(run, "RULE-001", "RULE-002")
    code, payload = cli(run)
    assert code == 0, payload
    setup = json.loads(change_acts(run, "derive-setup").read_text())
    alpha = json.loads(change_acts(run, "derive-alpha").read_text())
    assert setup["acts"] == {"RULE-001": acts["RULE-001"]} and alpha["acts"] == {"RULE-002": acts["RULE-002"]}
    assert setup["interface"] == "http" and setup["runId"] == "run-slice-a"
    assert str(change_acts(run, "derive-setup")) in payload["written"]


def test_no_store_no_file_and_the_state_interface_as_before(tmp_path: Path) -> None:
    run = run_with_config(tmp_path)
    code, payload = cli(run)
    assert code == 0 and payload["interface"] == "state"
    assert not change_acts(run, "derive-setup").exists() and not change_acts(run, "derive-alpha").exists()
    assert 'INTERFACE = "state"' in harness_text(run)
    assert "interface" not in parity_config(run)


def test_an_acts_store_chooses_http_and_records_it(tmp_path: Path) -> None:
    run = run_with_config(tmp_path)
    put_acts(run, "RULE-001")
    code, payload = cli(run)
    assert code == 0 and payload["interface"] == "http"
    assert 'INTERFACE = "http"' in harness_text(run)
    assert parity_config(run)["interface"] == "http"
    # a change none of whose rules has an act still gets its (empty) file
    assert json.loads(change_acts(run, "derive-alpha").read_text())["acts"] == {}
    assert cli(run)[0] == 0  # the recorded declaration agrees on the next prepare


def test_a_declared_state_interface_keeps_its_harness_and_warns(tmp_path: Path) -> None:
    run = run_with_config(tmp_path, "schema: spec-driven\nparity:\n  interface: state\n")
    put_acts(run, "RULE-001", "RULE-002")
    code, payload = cli(run)
    assert code == 1 and codes(payload) == ["W_ACTS_IGNORED"]
    assert 'INTERFACE = "state"' in harness_text(run)
    assert not change_acts(run, "derive-setup").exists()


def test_an_unreadable_store_writes_nothing(tmp_path: Path) -> None:
    run = run_with_config(tmp_path)
    acts_path(run).write_text("{half")
    code, payload = cli(run)
    assert code == 2 and codes(payload) == ["E_CONFIG"]
    assert not (run / "openspec" / "INDEX.md").exists()


def test_an_older_untouched_set_gains_the_evidence_adapters(tmp_path: Path) -> None:
    from test_parity_prepare import home, put_old_set

    run = run_with_config(tmp_path)
    put_old_set(home(run))
    code, _ = cli(run)
    assert code == 0
    assert (home(run) / "adapters" / "trace.py").is_file() and (
        home(run) / "adapters" / "mutate.py"
    ).is_file()
    assert "--legacy-only" in harness_text(run)


def test_a_filled_set_keeps_its_files_and_gains_the_absent_adapters(tmp_path: Path) -> None:
    from test_parity_prepare import FILLED, home, put_old_set

    run = run_with_config(tmp_path)
    put_old_set(home(run))
    (home(run) / "adapters" / "act.py").write_text(FILLED)
    old_harness = (home(run) / "harness.py").read_bytes()
    code, payload = cli(run)
    assert code == 1 and "W_PARITY_HARNESS_KEPT" in codes(payload)
    assert (home(run) / "harness.py").read_bytes() == old_harness
    assert (home(run) / "adapters" / "act.py").read_text() == FILLED
    assert (home(run) / "adapters" / "trace.py").is_file() and (
        home(run) / "adapters" / "mutate.py"
    ).is_file()


# -- handoff (group 8) ---------------------------------------------------------------------


def prepared_with_acts(tmp_path: Path) -> tuple[Path, dict[str, dict]]:
    run = make_run(tmp_path, failed=False, prepared=False)
    acts = put_acts(run, "RULE-001", "RULE-002")
    ctx, findings = load_run(run)
    assert ctx is not None and not findings
    assert not [f for f in prepare(ctx).findings if f.level == "error"]
    return run, acts


def legacy_files(tmp_path: Path) -> None:
    legacy = tmp_path / "legacy-src" / "modA"
    legacy.mkdir(parents=True)
    for name in ("core.py", "util.py"):
        (legacy / name).write_text("".join(f"line {n}\n" for n in range(1, 41)))


def test_acts_travel_with_the_exported_change(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, _ = prepared_with_acts(tmp_path)
    legacy_files(tmp_path)
    target = make_target(tmp_path)
    assert run_handoff(run, target).exit_code == 0
    for change in ("derive-setup", "derive-alpha"):
        assert sha(change_acts(target, change)) == sha(change_acts(run, change))
    record = load_record(run)
    assert record is not None
    files = {export.changeId: export.files for export in record.exports}
    assert files["derive-setup"]["parity/acts.json"] == sha(change_acts(target, "derive-setup"))


def test_an_edited_target_act_changes_no_classification_and_survives(
    tmp_path: Path, fake: FakeOpenSpec
) -> None:
    run, _ = prepared_with_acts(tmp_path)
    legacy_files(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    path = change_acts(target, "derive-setup")
    document = json.loads(path.read_text())
    document["acts"]["RULE-001"]["steps"][0]["path"] = "/api/corrected"
    path.write_text(json.dumps(document))
    edited = sha(path)

    result = CliRunner().invoke(app, ["handoff", "check", str(target), "--json"])
    payload = json.loads(result.output)
    classes = {key["key"]: key["classification"] for change in payload["changes"] for key in change["keys"]}
    assert classes == {"RULE-001": "untouched", "RULE-002": "untouched"}

    assert run_handoff(run, target).exit_code == 0  # a later export
    ctx, _ = load_run(run)
    assert ctx is not None
    ctx.target = target
    prepare_target(ctx)  # and a prepare over the target
    assert sha(path) == edited


def test_a_target_handed_off_before_acts_existed_gains_them(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run = make_run(tmp_path, failed=False)
    legacy_files(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    assert not change_acts(target, "derive-setup").exists()
    acts = put_acts(run, "RULE-001")  # drafted after the handoff
    ctx, _ = load_run(run)
    assert ctx is not None
    ctx.target = target
    result = prepare_target(ctx)
    assert json.loads(change_acts(target, "derive-setup").read_text())["acts"] == {
        "RULE-001": acts["RULE-001"]
    }
    assert change_acts(target, "derive-setup") in result.written
    assert not change_acts(target, "derive-alpha").exists()  # no drafted key: no file
    # the run's own change directories are frozen: they gained nothing
    assert not change_acts(run, "derive-setup").exists()


def test_an_existing_target_gains_the_drafted_acts_guidance_once(tmp_path: Path, fake: FakeOpenSpec) -> None:
    import yaml

    from derive_spec_v2.handoff import APPLY_GUIDANCE

    drafted = [entry for entry in APPLY_GUIDANCE if "OVERRIDES" in entry]
    assert len(drafted) == 1 and "parity/acts.json" in drafted[0]
    run = make_run(tmp_path, failed=False)
    target = make_target(tmp_path)
    run_handoff(run, target)
    config = target / "openspec" / "config.yaml"
    data = yaml.safe_load(config.read_text())
    earlier = [entry for entry in APPLY_GUIDANCE if entry not in drafted]
    data["operations"]["apply"]["guidance"] = earlier  # a target handed off before this entry existed
    config.write_text(yaml.safe_dump(data, sort_keys=False))
    assert run_handoff(run, target).exit_code == 0
    after = yaml.safe_load(config.read_text())["operations"]["apply"]["guidance"]
    assert after == [*earlier, *drafted]
    run_handoff(run, target)
    assert yaml.safe_load(config.read_text())["operations"]["apply"]["guidance"] == after


def test_the_legacy_check_guidance_is_appended_once(tmp_path: Path, fake: FakeOpenSpec) -> None:
    import yaml

    from derive_spec_v2.handoff import APPLY_GUIDANCE

    (check,) = [entry for entry in APPLY_GUIDANCE if "--legacy-only" in entry]
    assert "ds2 acts record --stdin ." in check and "contradicts" in check and "not-sure" in check
    assert "broken or missed" in check and "'" not in check
    run = make_run(tmp_path, failed=False)
    target = make_target(tmp_path)
    run_handoff(run, target)
    config = target / "openspec" / "config.yaml"
    fresh = yaml.safe_load(config.read_text())["operations"]["apply"]["guidance"]
    assert fresh.count(check) == 1
    data = yaml.safe_load(config.read_text())
    data["operations"]["apply"]["guidance"] = [entry for entry in fresh if entry != check]
    config.write_text(yaml.safe_dump(data, sort_keys=False))  # a target from before this entry
    run_handoff(run, target)
    run_handoff(run, target)
    after = yaml.safe_load(config.read_text())["operations"]["apply"]["guidance"]
    assert after.count(check) == 1 and after[-1] == check


# -- found by verification ---------------------------------------------------------------------


def test_prepare_over_the_run_leaves_a_handed_off_change_untouched(
    tmp_path: Path, fake: FakeOpenSpec
) -> None:
    from test_handoff import tree

    run = make_run(tmp_path, failed=False)
    legacy_files(tmp_path)
    run_handoff(run, make_target(tmp_path))
    put_acts(run, "RULE-001", "RULE-002")  # drafted after the handoff
    before = tree(run / "openspec" / "changes")
    code, payload = cli(run)
    assert code in (0, 1), payload
    assert tree(run / "openspec" / "changes") == before
    assert not change_acts(run, "derive-setup").exists()


def test_a_handed_off_run_with_no_acts_reports_status_as_before(tmp_path: Path, fake: FakeOpenSpec) -> None:
    import shutil

    from derive_spec_v2.tracker import TrackerConfig, build_rollup, discover_runs

    run = make_run(tmp_path, failed=False)
    legacy_files(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run, target)
    shutil.rmtree(target)  # the target moved away or is unmounted
    result = CliRunner().invoke(app, ["status", str(run), "--json"])
    payload = json.loads(result.output)
    assert result.exit_code == 0 and "acts" not in payload
    assert not [f for f in payload["findings"] if f["code"] == "E_CONFIG"]
    # the tracker reports the missing target once, not a second time for evidence it never had
    estate = tmp_path / "legacy-src"
    built = build_rollup(TrackerConfig(source_root=estate), discover_runs(run.parent))
    skips = [f for f in built.health if f.code == "W_TRACKER_RUN_SKIPPED" and "evidence" in f.message]
    assert skips == []
