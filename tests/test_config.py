"""derive-spec.yaml roots: the workspace lives in the target repo, evidence paths point into the source repo."""

import json
import shutil
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from derive_spec.assign import set_assignment
from derive_spec.cli import app
from derive_spec.config import anchor, load, resolve_source, resolve_target
from derive_spec.workspace import Workspace, find_root

from .conftest import FIXTURE, PLACE_ORDER, QTY_EVIDENCE, build_bundle, doc, statement, submit_sub

SHOP_TARGET = FIXTURE.parent / "shop-modulith"
GOOD = {
    "draft_key": "k-qty",
    "kind": "validation",
    "title": "Quantity limit",
    "requirement": 'The system SHALL reject an order with quantity above 100, with the message "too many".',
    "scenarios": [{"name": "Over limit", "when": "qty exceeds 100", "then": 'rejected with "too many"'}],
    "evidence": [QTY_EVIDENCE],
}


def cli(*args: str, input: str | None = None):
    return CliRunner().invoke(app, list(args), input=input)


@pytest.fixture()
def split_ws(tmp_path):
    """A workspace that is NOT the source repo: index, map and assignment here; source_root → the fixture."""
    ws = Workspace(tmp_path / "target")
    ws.index_dir.mkdir(parents=True)
    shutil.copy(FIXTURE.parent / "shop-legacy-index" / "index.json", ws.index_dir / "index.json")
    shutil.copy(FIXTURE / "architecture-map.yaml", ws.arch_map)
    set_assignment(ws, PLACE_ORDER, "order", "place-order", by="test")
    (ws.root / "derive-spec.yaml").write_text(yaml.safe_dump({"source_root": str(FIXTURE)}))
    return ws


def test_build_submit_render_without_source_root_flag(split_ws):
    root = ("--root", str(split_ws.root))
    built = cli("context", "build", PLACE_ORDER, "--json", *root)
    assert built.exit_code == 0, built.output
    bundle = json.loads(built.stdout)
    assert any("placeOrder" in m["names"][-1] for m in bundle["methods"])

    sub = json.dumps({"bundle_id": bundle["bundle_id"], "statements": [GOOD]})
    submitted = cli("submit", "--stdin", "--json", *root, input=sub)
    assert submitted.exit_code == 0, submitted.output
    assert [a["id"] for a in json.loads(submitted.stdout)["accepted"]] == ["ORD-001"]

    rendered = cli("render", "--json", *root)
    assert rendered.exit_code == 0, rendered.output
    trace = json.loads((split_ws.traceability_dir / "order" / "place-order.json").read_text())
    assert trace["source_root"] == str(FIXTURE.resolve())
    assert trace["requirements"][0]["evidence"][0]["range_sha256"]  # the cited file was read from the source
    assert not (split_ws.root / "src").exists()


def test_unconfigured_source_is_a_usage_error_not_a_crash(split_ws):
    (split_ws.root / "derive-spec.yaml").unlink()
    out = cli("context", "build", PLACE_ORDER, "--json", "--root", str(split_ws.root))
    assert out.exit_code == 2
    assert "derive-spec configure --source-root" in json.loads(out.stdout)["error"]


def test_explicit_source_root_beats_config(split_ws, fixture_source_copy):
    assert resolve_source(split_ws.root) == FIXTURE.resolve()
    assert resolve_source(split_ws.root, fixture_source_copy) == fixture_source_copy.resolve()
    bundle = build_bundle(split_ws, resolve_source(split_ws.root))
    submit_sub(split_ws, FIXTURE, bundle["bundle_id"], [GOOD])
    out = cli("render", "--json", "--root", str(split_ws.root), "--source-root", str(fixture_source_copy))
    assert out.exit_code == 0, out.output
    trace = json.loads((split_ws.traceability_dir / "order" / "place-order.json").read_text())
    assert trace["source_root"] == str(fixture_source_copy.resolve())


def test_verify_resolves_source_from_found_workspace(split_ws, tmp_path, monkeypatch):
    path = tmp_path / "statements.json"
    path.write_text(json.dumps(doc(statement(evidence=[QTY_EVIDENCE]))))
    monkeypatch.chdir(split_ws.root)  # no --root, no --source-root: the workspace is found from cwd
    found = cli("verify", str(path), "--json")
    assert found.exit_code == 0, found.output
    assert json.loads(found.stdout)["errors"] == 0
    wrong = cli("verify", str(path), "--json", "--source-root", str(tmp_path))  # flag wins; no src there
    assert wrong.exit_code == 1, wrong.output
    assert "E_FILE_MISSING" in {f["code"] for f in json.loads(wrong.stdout)["findings"]}


def test_assign_suggest_defaults_to_configured_target(split_ws, monkeypatch):
    seen: list = []
    monkeypatch.setattr(
        "derive_spec.assign_scoring.suggest", lambda *a, **kw: seen.append(kw["target_root"]) or []
    )
    root = ("--root", str(split_ws.root))
    assert cli("assign", "suggest", "--json", *root).exit_code == 0  # nothing configured: no target signal
    config = {"source_root": str(FIXTURE), "target_root": str(SHOP_TARGET)}
    (split_ws.root / "derive-spec.yaml").write_text(yaml.safe_dump(config))
    assert cli("assign", "suggest", "--json", *root).exit_code == 0
    assert cli("assign", "suggest", "--json", *root, "--target-root", str(FIXTURE)).exit_code == 0
    assert seen == [None, SHOP_TARGET.resolve(), FIXTURE.resolve()]


def test_configure_round_trip(tmp_path):
    ws_root = tmp_path / "target"
    ws_root.mkdir()
    (ws_root / "derive-spec.yaml").write_text("char_budget: 1234\n")
    legacy = tmp_path / "legacy"
    legacy.mkdir()
    root = ("--root", str(ws_root))

    out = cli("configure", "--source-root", "../legacy", "--target-root", ".", "--json", *root)
    assert out.exit_code == 0, out.output
    data = json.loads(out.stdout)
    assert data["written"] == ["source_root", "target_root"]
    assert data["source"] == str(legacy.resolve()) and data["target"] == str(ws_root.resolve())
    raw = yaml.safe_load((ws_root / "derive-spec.yaml").read_text())
    assert raw == {"char_budget": 1234, "source_root": "../legacy", "target_root": "."}  # stored as given

    shown = json.loads(cli("configure", "--json", *root).stdout)
    assert shown["written"] == [] and shown["source_root"] == "../legacy"
    assert shown["source"] == str(legacy.resolve()) and load(ws_root).char_budget == 1234

    bad = cli("configure", "--source-root", "../missing", "--json", *root)
    assert bad.exit_code == 2 and "not a directory" in json.loads(bad.stdout)["error"]
    assert yaml.safe_load((ws_root / "derive-spec.yaml").read_text())["source_root"] == "../legacy"

    text = cli("configure", *root)
    assert text.exit_code == 0 and f"source_root: ../legacy -> {legacy.resolve()}" in text.stdout


def test_find_root_recognizes_project_config(tmp_path):
    (tmp_path / "derive-spec.yaml").write_text("source_root: ../legacy\n")
    (tmp_path / "a" / "b").mkdir(parents=True)
    assert find_root(tmp_path / "a" / "b") == tmp_path.resolve()


def test_anchor_and_defaults(tmp_path):
    assert anchor(tmp_path, None) == tmp_path.resolve()
    assert anchor(tmp_path, "~/x") == Path.home() / "x"
    assert anchor(tmp_path, str(FIXTURE)) == FIXTURE.resolve()
    assert resolve_source(tmp_path) == resolve_target(tmp_path) == tmp_path.resolve()  # no derive-spec.yaml
