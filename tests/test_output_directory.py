"""output_dir: where deliverables (rendered openspec tree, reports) root; precedence and validation."""

import json
import shutil

import pytest
import yaml
from typer.testing import CliRunner

from derive_spec.assign import set_assignment
from derive_spec.cli import app
from derive_spec.config import load, resolve_output
from derive_spec.workspace import Workspace

from .conftest import FIXTURE, PLACE_ORDER
from .test_config import GOOD


def cli(*args: str, input: str | None = None):
    return CliRunner().invoke(app, list(args), input=input)


@pytest.fixture()
def rendered_ws(tmp_path):
    """A workspace with one accepted statement, source_root configured, ready to render."""
    ws = Workspace(tmp_path / "ws")
    ws.index_dir.mkdir(parents=True)
    shutil.copy(FIXTURE.parent / "shop-legacy-index" / "index.json", ws.index_dir / "index.json")
    shutil.copy(FIXTURE / "architecture-map.yaml", ws.arch_map)
    set_assignment(ws, PLACE_ORDER, "order", "place-order", by="test")
    (ws.root / "derive-spec.yaml").write_text(
        yaml.safe_dump({"source_root": str(FIXTURE), "output_dir": "docs"})
    )
    root = ("--root", str(ws.root))
    built = cli("context", "build", PLACE_ORDER, "--json", *root)
    assert built.exit_code == 0, built.output
    sub = json.dumps({"bundle_id": json.loads(built.stdout)["bundle_id"], "statements": [GOOD]})
    submitted = cli("submit", "--stdin", "--json", *root, input=sub)
    assert submitted.exit_code == 0, submitted.output
    return ws


def test_resolve_output_defaults_to_workspace_root(tmp_path):
    """Task 1.3 parity: no output_dir key -> output root is exactly the workspace root."""
    ws = Workspace(tmp_path)
    assert ws.root.resolve() == tmp_path.resolve()
    assert resolve_output(tmp_path) == tmp_path.resolve()
    assert load(tmp_path).output(tmp_path) == tmp_path.resolve()


def test_resolve_output_relative_anchors_to_workspace(tmp_path):
    (tmp_path / "derive-spec.yaml").write_text(yaml.safe_dump({"output_dir": "docs"}))
    assert resolve_output(tmp_path) == (tmp_path / "docs").resolve()


def test_resolve_output_absolute_and_tilde_used_as_given(tmp_path):
    out = tmp_path / "elsewhere"
    (tmp_path / "derive-spec.yaml").write_text(yaml.safe_dump({"output_dir": str(out)}))
    assert resolve_output(tmp_path) == out.resolve()


def test_explicit_flag_beats_yaml(tmp_path):
    yaml_out, flag_out = tmp_path / "yaml-docs", tmp_path / "flag-docs"
    (tmp_path / "derive-spec.yaml").write_text(yaml.safe_dump({"output_dir": "yaml-docs"}))
    assert resolve_output(tmp_path, flag_out) == flag_out.resolve()
    assert resolve_output(tmp_path) == yaml_out.resolve()


def test_configure_output_dir_stores_and_creates(tmp_path):
    ws = Workspace(tmp_path)
    assert not (ws.root / "docs").exists()
    out = cli("configure", "--output-dir", "docs", "--json", "--root", str(ws.root))
    assert out.exit_code == 0, out.output
    assert json.loads(out.stdout)["written"] == ["output_dir"]
    assert (ws.root / "docs").is_dir()  # missing-but-creatable was created
    assert load(ws.root).output_dir == "docs"


def test_configure_output_dir_preserves_other_keys(tmp_path):
    ws = Workspace(tmp_path)
    (ws.root / "derive-spec.yaml").write_text(yaml.safe_dump({"source_root": "/tmp/src"}))
    out = cli("configure", "--output-dir", "docs", "--root", str(ws.root))
    assert out.exit_code == 0, out.output
    cfg = load(ws.root)
    assert cfg.source_root == "/tmp/src"  # untouched
    assert cfg.output_dir == "docs"


def test_configure_output_dir_shows_resolution(tmp_path):
    ws = Workspace(tmp_path)
    out = cli("configure", "--output-dir", "docs", "--json", "--root", str(ws.root))
    shown = json.loads(out.stdout)
    assert shown["output_dir"] == "docs"
    assert shown["output"] == str((ws.root / "docs").resolve())


def test_configure_output_dir_uncreatable_is_usage_error(tmp_path):
    ws = Workspace(tmp_path)
    blocker = ws.root / "blocker"
    blocker.write_text("a file, not a directory")
    out = cli("configure", "--output-dir", "blocker/docs", "--json", "--root", str(ws.root))
    assert out.exit_code == 2
    assert "blocker/docs" in out.output or "blocker/docs" in (out.stderr or "")
    # nothing was written
    assert load(ws.root).output_dir is None


def test_configure_output_dir_rejects_a_file(tmp_path):
    ws = Workspace(tmp_path)
    (ws.root / "notdir").write_text("x")
    out = cli("configure", "--output-dir", "notdir", "--root", str(ws.root))
    assert out.exit_code == 2


def test_render_relocates_the_change_tree(rendered_ws):
    ws = rendered_ws
    out = cli("render", "--json", "--root", str(ws.root))
    assert out.exit_code == 0, out.output
    written = json.loads(out.stdout)["written"]
    change_base = ws.root / "docs" / "openspec" / "changes" / "derive-order-place-order"
    openspec_paths = [p for p in written if "/openspec/" in p]
    assert openspec_paths and all(p.startswith(str(change_base)) for p in openspec_paths), written
    assert (change_base / "proposal.md").exists()


def test_render_keeps_workspace_state_out_of_the_output_dir(rendered_ws):
    """Task 2.4: nothing named .derive-spec and no traceability tree lands under docs/."""
    ws = rendered_ws
    out = cli("render", "--json", "--root", str(ws.root))
    assert out.exit_code == 0, out.output
    docs_tree = [str(p.relative_to(ws.root / "docs")) for p in (ws.root / "docs").rglob("*")]
    assert docs_tree and all(not p.startswith((".derive-spec", "traceability", "reports")) for p in docs_tree)
    # the traceability sidecar stays with the workspace state, as before
    assert (ws.traceability_dir / "order" / "place-order.json").exists()
    assert (ws.ledger).exists()


def test_render_output_dir_flag_beats_yaml(rendered_ws):
    ws = rendered_ws
    elsewhere = ws.root.parent / "elsewhere"
    out = cli("render", "--json", "--output-dir", str(elsewhere), "--root", str(ws.root))
    assert out.exit_code == 0, out.output
    written = json.loads(out.stdout)["written"]
    openspec_paths = [p for p in written if "/openspec/" in p]
    assert openspec_paths and all(p.startswith(str(elsewhere / "openspec")) for p in openspec_paths), written
    assert not (ws.root / "docs" / "openspec").exists()  # the yaml location stayed empty


def test_render_mode_baseline_relocates(rendered_ws):
    ws = rendered_ws
    out = cli("render", "--mode", "baseline", "--json", "--root", str(ws.root))
    assert out.exit_code == 0, out.output
    written = json.loads(out.stdout)["written"]
    spec = ws.root / "docs" / "openspec" / "specs" / "order" / "place-order" / "spec.md"
    assert str(spec) in written and spec.exists()


def test_render_without_output_dir_is_unchanged(tmp_path):
    """Parity: unset output_dir renders exactly at the workspace root, as before this change."""
    ws = Workspace(tmp_path / "ws")
    ws.index_dir.mkdir(parents=True)
    shutil.copy(FIXTURE.parent / "shop-legacy-index" / "index.json", ws.index_dir / "index.json")
    shutil.copy(FIXTURE / "architecture-map.yaml", ws.arch_map)
    set_assignment(ws, PLACE_ORDER, "order", "place-order", by="test")
    (ws.root / "derive-spec.yaml").write_text(yaml.safe_dump({"source_root": str(FIXTURE)}))
    root = ("--root", str(ws.root))
    built = cli("context", "build", PLACE_ORDER, "--json", *root)
    sub = json.dumps({"bundle_id": json.loads(built.stdout)["bundle_id"], "statements": [GOOD]})
    assert cli("submit", "--stdin", "--json", *root, input=sub).exit_code == 0
    out = cli("render", "--json", *root)
    written = json.loads(out.stdout)["written"]
    base = ws.root / "openspec" / "changes" / "derive-order-place-order"
    openspec_paths = [p for p in written if "/openspec/" in p]
    assert openspec_paths and all(p.startswith(str(base)) for p in openspec_paths), written


def test_gate_runs_against_the_output_root(rendered_ws, monkeypatch):
    captured = {}

    def fake_run(root, mode="change", names=None):
        captured["root"] = root
        return True, {"mode": mode, "validated": names}

    monkeypatch.setattr("derive_spec.render.gate.run", fake_run)
    out = cli("render", "--gate", "--json", "--root", str(rendered_ws.root))
    assert out.exit_code == 0, out.output
    assert captured["root"] == (rendered_ws.root / "docs").resolve()


def test_reports_follow_out_root(tmp_path):
    """Task 2.3: the report writers root under <out>/reports only when an output root is passed."""
    from derive_spec.render.reports import write_gaps, write_proposals, write_unassigned

    ws = Workspace(tmp_path / "ws")
    out_root = tmp_path / "out"
    gaps = [{"id": "ORD-001", "statement": "Quantity limit", "gap": "who approves?"}]
    assert write_gaps(ws, "order", "place-order", gaps, out_root=out_root) == (
        out_root / "reports" / "gaps" / "order" / "place-order.md"
    )
    assert (out_root / "reports" / "gaps" / "order" / "place-order.md").exists()
    assert write_unassigned(ws, []) == ws.reports_dir / "unassigned.md"  # unset: old path
    assert write_unassigned(ws, [], out_root=out_root).parent == out_root / "reports"
    assert write_proposals(ws, [], out_root=out_root).parent == out_root / "reports"
    assert not (ws.reports_dir / "proposals.md").exists()


@pytest.mark.openspec()
def test_gate_passes_on_a_bare_output_root(tmp_path):
    """D4 checkpoint: gate a render into a repo whose only openspec/ is the one render just wrote."""
    ws = Workspace(tmp_path / "ws")
    ws.index_dir.mkdir(parents=True)
    shutil.copy(FIXTURE.parent / "shop-legacy-index" / "index.json", ws.index_dir / "index.json")
    shutil.copy(FIXTURE / "architecture-map.yaml", ws.arch_map)
    set_assignment(ws, PLACE_ORDER, "order", "place-order", by="test")
    (ws.root / "derive-spec.yaml").write_text(
        yaml.safe_dump({"source_root": str(FIXTURE), "output_dir": "docs"})
    )
    root = ("--root", str(ws.root))
    built = cli("context", "build", PLACE_ORDER, "--json", *root)
    sub = json.dumps({"bundle_id": json.loads(built.stdout)["bundle_id"], "statements": [GOOD]})
    assert cli("submit", "--stdin", "--json", *root, input=sub).exit_code == 0

    out = cli("render", "--gate", "--json", *root)
    assert out.exit_code == 0, out.output
    payload = json.loads(out.stdout)
    assert payload["ok"] and payload["gate"]["ok"], json.dumps(payload.get("gate", {}), indent=1)[:2000]
