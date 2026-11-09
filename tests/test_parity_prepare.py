"""`ds2 parity prepare` under change 9: the declared interface, the parity config keys
written as text, the harness-set upgrade rule over a run and a target, and exit 1 on
warnings."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import typer.main
import yaml
from conftest import FakeOpenSpec
from test_handoff import tree
from test_parity import make_run_dir
from test_reconcile import handed_off
from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.parity import load_run, prepare
from derive_spec_v2.parity.templates import (
    INTERFACES,
    SHIPPED_DIGESTS,
    digest,
    harness_files,
    harness_template,
)

OLD_SET = Path(__file__).parent / "fixtures" / "parity-harness-2b73a71"
FILLED = '"""FILLED by the port team: see parity/run_parity.py."""\n\n\ndef perform(scenario):\n    ...\n'
BASE_KEYS = {"harness", "run", "profiles", "selection", "verdicts"}
HTTP_KEYS = {"interface", "legacyUrl", "modernUrl"}


def home(workspace: Path) -> Path:
    return workspace / ".derive-spec" / "parity"


def put_old_set(parity_home: Path) -> None:
    """The set exactly as ds2 2b73a71 wrote it (the real runs' copies)."""
    for source in OLD_SET.rglob("*.py.txt"):
        rel = source.relative_to(OLD_SET).as_posix()[: -len(".txt")]
        (parity_home / rel).parent.mkdir(parents=True, exist_ok=True)
        (parity_home / rel).write_bytes(source.read_bytes())


def run_with_config(tmp_path: Path, text: str = "schema: spec-driven\n") -> Path:
    run = make_run_dir(tmp_path, "slice-a")
    (run / "openspec").mkdir(parents=True, exist_ok=True)
    (run / "openspec" / "config.yaml").write_text(text, encoding="utf-8")
    return run


def cli(workspace: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = CliRunner().invoke(app, ["parity", "prepare", str(workspace), *args, "--json"])
    return result.exit_code, json.loads(result.output)


def parity_config(workspace: Path) -> dict[str, Any]:
    return yaml.safe_load((workspace / "openspec" / "config.yaml").read_text(encoding="utf-8"))["parity"]


def harness_text(workspace: Path) -> str:
    return (home(workspace) / "harness.py").read_text(encoding="utf-8")


def codes(payload: dict[str, Any]) -> list[str]:
    return [finding["code"] for finding in payload["findings"]]


def test_the_old_fixture_is_the_shipped_2b73a71_set() -> None:
    for source in OLD_SET.rglob("*.py.txt"):
        rel = source.relative_to(OLD_SET).as_posix()[: -len(".txt")]
        assert digest(source.read_bytes()) in SHIPPED_DIGESTS[rel], rel
    assert digest((OLD_SET / "harness.py.txt").read_bytes()).startswith("0b914076c30e")


# ---------------------------------------------------------------------------
# 2.1 the declaration (D7)


def test_declaring_http(tmp_path: Path) -> None:
    run = run_with_config(tmp_path)
    code, payload = cli(run, "--interface", "http")
    assert code == 0, payload
    assert payload["interface"] == "http"
    parity = parity_config(run)
    assert (parity["interface"], parity["legacyUrl"], parity["modernUrl"]) == (
        "http",
        "DS2_PARITY_LEGACY_URL",
        "DS2_PARITY_MODERN_URL",
    )
    assert harness_text(run) == harness_template("http")


def test_the_declaration_persists(tmp_path: Path) -> None:
    run = run_with_config(tmp_path)
    cli(run, "--interface", "http")
    code, payload = cli(run)
    assert (code, payload["interface"]) == (0, "http")
    assert harness_text(run) == harness_template("http")


def test_no_declaration_stays_database_only(tmp_path: Path) -> None:
    run = run_with_config(tmp_path)
    code, payload = cli(run)
    assert (code, payload["interface"]) == (0, "state")
    assert set(parity_config(run)) == BASE_KEYS  # no interface key: nothing is locked
    assert harness_text(run) == harness_template("state")
    code, payload = cli(run, "--interface", "http")  # so a later declaration is free
    assert (code, payload["interface"]) == (0, "http")


def test_a_contradicting_flag_writes_nothing(tmp_path: Path) -> None:
    run = run_with_config(tmp_path)
    cli(run, "--interface", "state")
    assert parity_config(run)["interface"] == "state"
    before = tree(run)
    code, payload = cli(run, "--interface", "http")
    assert code == 2
    (finding,) = payload["findings"]
    assert finding["code"] == "E_CONFIG"
    assert "--interface http" in finding["message"] and "parity.interface: state" in finding["message"]
    assert tree(run) == before


def test_an_unknown_recorded_interface_is_a_config_error(tmp_path: Path) -> None:
    run = run_with_config(tmp_path, "schema: spec-driven\nparity:\n  interface: grpc\n")
    code, payload = cli(run)
    assert code == 2 and codes(payload) == ["E_CONFIG"]


def test_help_documents_the_interface() -> None:
    result = CliRunner().invoke(app, ["parity", "prepare", "--help"])
    assert result.exit_code == 0
    assert "--interface" in result.output and "state|http" in result.output


# ---------------------------------------------------------------------------
# 2.2 config keys written as text (D9)


COMMENTED = (
    "schema: spec-driven\n"
    "# the operator's note about this file\n"
    "parity:\n"
    "  # the harness lives here\n"
    "  harness: .derive-spec/parity/harness.py\n"
)


def test_a_comment_survives(tmp_path: Path) -> None:
    run = run_with_config(tmp_path, COMMENTED)
    cli(run, "--interface", "http")
    text = (run / "openspec" / "config.yaml").read_text(encoding="utf-8")
    assert text.startswith(COMMENTED)  # every existing line, comments included
    assert "  interface: http\n" in text
    assert set(parity_config(run)) == BASE_KEYS | HTTP_KEYS


def test_an_existing_block_gains_only_the_missing_keys(tmp_path: Path) -> None:
    original = "schema: spec-driven\nparity:\n  harness: custom/harness.py\ncontext: hand-edited\n"
    run = run_with_config(tmp_path, original)
    ctx = load_run(run)[0]
    assert ctx is not None
    prepare(ctx)
    text = (run / "openspec" / "config.yaml").read_text(encoding="utf-8")
    parity = parity_config(run)
    assert parity["harness"] == "custom/harness.py" and set(parity) == BASE_KEYS
    assert text.index("verdicts:") < text.index("context: hand-edited")  # inside the block
    assert "  harness: custom/harness.py\n" in text and "context: hand-edited\n" in text
    prepare(ctx)
    assert (run / "openspec" / "config.yaml").read_text(encoding="utf-8") == text  # nothing more to add


@pytest.mark.parametrize(
    ("line", "filled"),
    [
        (
            "  interface:   # http or state, decided later\n",
            "  interface: http  # http or state, decided later\n",
        ),
        ("  interface: null\n", "  interface: http\n"),
        ("  interface: ~  # later\n", "  interface: http  # later\n"),
    ],
)
def test_a_null_interface_is_filled_in_place(tmp_path: Path, line: str, filled: str) -> None:
    # fix-review-findings 11.8: a present-but-null declaration is recorded, never duplicated
    run = run_with_config(tmp_path, "schema: spec-driven\nparity:\n" + line)
    code, payload = cli(run, "--interface", "http")
    assert (code, payload["interface"]) == (0, "http"), payload
    text = (run / "openspec" / "config.yaml").read_text(encoding="utf-8")
    assert filled in text and text.count("interface:") == 1, text
    assert set(parity_config(run)) == BASE_KEYS | HTTP_KEYS and parity_config(run)["interface"] == "http"
    code, payload = cli(run)  # the next prepare stays http
    assert (code, payload["interface"]) == (0, "http")
    assert harness_text(run) == harness_template("http")


def test_a_flow_style_block_falls_back_and_still_parses(tmp_path: Path) -> None:
    run = run_with_config(tmp_path, "schema: spec-driven\nparity: {harness: custom/h.py}\n")
    code, _ = cli(run, "--interface", "http")
    assert code == 0
    parity = parity_config(run)
    assert parity["harness"] == "custom/h.py" and parity["interface"] == "http"
    assert set(parity) == BASE_KEYS | HTTP_KEYS


# ---------------------------------------------------------------------------
# 2.3 the upgrade rule (D8), over a run


def test_an_earlier_untouched_set_is_upgraded(tmp_path: Path) -> None:
    run = run_with_config(tmp_path)
    put_old_set(home(run))
    code, payload = cli(run, "--interface", "http")
    assert code == 0, payload
    for rel, text in harness_files("http").items():
        assert (home(run) / rel).read_text(encoding="utf-8") == text, rel
        assert str(home(run) / rel) in payload["written"], rel


def test_filled_adapters_keep_an_older_harness(tmp_path: Path) -> None:
    # the real-world shape: the 2b73a71 harness with act/align/read_db filled as pointers
    run = run_with_config(tmp_path)
    put_old_set(home(run))
    for name in ("act.py", "align.py", "read_db.py"):
        (home(run) / "adapters" / name).write_text(FILLED, encoding="utf-8")
    kept = {rel: digest((home(run) / rel).read_bytes()) for rel in ("harness.py", "adapters/act.py")}
    code, payload = cli(run, "--interface", "http")
    assert code == 1
    assert codes(payload) == ["W_PARITY_HARNESS_KEPT"]
    message = payload["findings"][0]["message"]
    assert "adapters/act.py, adapters/align.py, adapters/read_db.py were edited" in message
    assert {rel: digest((home(run) / rel).read_bytes()) for rel in kept} == kept
    for name in ("checks.py", "deliberate.py", "normalize.py"):  # absent files are written
        assert str(home(run) / "adapters" / name) in payload["written"]


def test_filled_adapters_under_the_current_harness_raise_no_warning(tmp_path: Path) -> None:
    run = run_with_config(tmp_path)
    cli(run, "--interface", "http")
    for rel in harness_files("http"):
        if rel.startswith("adapters/"):
            (home(run) / rel).write_text(f"# filled in by the port team: {rel}\n", encoding="utf-8")
    code, payload = cli(run)
    assert (code, payload["findings"]) == (0, [])
    assert (home(run) / "adapters" / "act.py").read_text(encoding="utf-8").startswith("# filled in")


def test_an_edited_harness_alone_is_kept(tmp_path: Path) -> None:
    run = run_with_config(tmp_path)
    cli(run)
    (home(run) / "harness.py").write_text("# edited by the project\n", encoding="utf-8")
    code, payload = cli(run)
    assert code == 1 and codes(payload) == ["W_PARITY_HARNESS_KEPT"]
    assert "harness.py" in payload["findings"][0]["message"]
    assert harness_text(run) == "# edited by the project\n"


CHANGE_9_HARNESS = Path(__file__).parent / "fixtures" / "parity-harness-87f619f" / "harness.py.txt"


def test_an_untouched_change_9_set_is_upgraded(tmp_path: Path) -> None:
    # fix-review-findings 11.4: the change-9 http harness, its stubs as shipped, is replaced
    old = CHANGE_9_HARNESS.read_bytes()
    assert digest(old) in SHIPPED_DIGESTS["harness.py"] and old != harness_template("http").encode()
    run = run_with_config(tmp_path, "schema: spec-driven\nparity:\n  interface: http\n")
    for rel, text in harness_files("http").items():
        (home(run) / rel).parent.mkdir(parents=True, exist_ok=True)
        (home(run) / rel).write_text(text, encoding="utf-8")
    (home(run) / "harness.py").write_bytes(old)
    code, payload = cli(run)
    assert (code, payload["findings"]) == (0, [])
    assert harness_text(run) == harness_template("http")
    assert str(home(run) / "harness.py") in payload["written"]


def test_an_extra_helper_in_adapters_is_ignored(tmp_path: Path) -> None:
    run = run_with_config(tmp_path)
    put_old_set(home(run))
    (home(run) / "adapters" / "helpers.py").write_text("SHARED = 1\n", encoding="utf-8")
    code, _ = cli(run)
    assert code == 0
    assert harness_text(run) == harness_template("state")  # still upgraded
    assert (home(run) / "adapters" / "helpers.py").read_text(encoding="utf-8") == "SHARED = 1\n"


# ---------------------------------------------------------------------------
# the upgrade rule and the declaration over a target


def test_a_targets_stub_harness_is_upgraded(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    before = tree(run)
    code, payload = cli(target, "--interface", "http")
    assert code == 0, payload
    assert harness_text(target) == harness_template("http")
    assert parity_config(target) == {
        "interface": "http",
        "legacyUrl": "DS2_PARITY_LEGACY_URL",
        "modernUrl": "DS2_PARITY_MODERN_URL",
    }  # the interface keys only
    assert tree(run) == before  # the run's files keep their sha256


def test_a_targets_config_keeps_its_own_text(tmp_path: Path, fake: FakeOpenSpec) -> None:
    _run, target = handed_off(tmp_path)
    config = target / "openspec" / "config.yaml"
    before = config.read_bytes()
    code, payload = cli(target)
    assert code == 0, payload
    assert config.read_bytes() == before


def test_a_target_follows_its_runs_declaration(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    (run / "openspec" / "config.yaml").write_text("schema: spec-driven\nparity:\n  interface: http\n")
    config = target / "openspec" / "config.yaml"
    before = config.read_bytes()
    code, payload = cli(target)
    assert (code, payload["interface"]) == (0, "http")
    assert harness_text(target) == harness_template("http")
    assert config.read_bytes() == before


def test_a_target_may_declare_its_own(tmp_path: Path, fake: FakeOpenSpec) -> None:
    run, target = handed_off(tmp_path)
    (run / "openspec" / "config.yaml").write_text("schema: spec-driven\nparity:\n  interface: http\n")
    code, payload = cli(target, "--interface", "state")
    assert (code, payload["interface"]) == (0, "state")
    code, payload = cli(target, "--interface", "http")  # now it contradicts the target's own
    assert code == 2 and codes(payload) == ["E_CONFIG"]


# ---------------------------------------------------------------------------
# 2.4 exit 1 on warnings (D10)


def test_prepare_exits_1_on_an_unknown_authored_edge(tmp_path: Path) -> None:
    run = run_with_config(tmp_path)
    (run / "analysis" / "depends.json").write_text(json.dumps({"nope": []}), encoding="utf-8")
    code, payload = cli(run)
    assert code == 1 and codes(payload) == ["W_PARITY_MISSING"]


# ---------------------------------------------------------------------------
# fix-review-findings 10.5: the harness set is written atomically (D23)


def test_install_harness_writes_through_the_atomic_writer(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import derive_spec_v2.parity as parity

    written: list[Path] = []
    atomic = parity.write_bytes_atomic

    def recording(path: Path, data: bytes) -> None:
        written.append(path)
        atomic(path, data)

    monkeypatch.setattr(parity, "write_bytes_atomic", recording)
    parity_home = tmp_path / "parity"
    put_old_set(parity_home)  # an untouched older set: upgraded file by file
    (parity_home / "adapters" / "act.py").unlink()  # and one absent file
    outcome = parity.install_harness(parity_home, "http")
    assert sorted(written) == sorted(outcome.written) and len(written) == len(harness_files("http"))
    templates = harness_files("http")
    assert tree(parity_home) == {rel: digest(text.encode("utf-8")) for rel, text in templates.items()}


# ---------------------------------------------------------------------------
# fix-review-findings 11.11: one list of interfaces

CHOICES = """
import derive_spec_v2.parity.templates as templates
templates.INTERFACES = ("state", "http", "grpc")
import typer.main
from derive_spec_v2.cli import app
prepare = typer.main.get_command(app).commands["parity"].commands["prepare"]
print(",".join(next(p for p in prepare.params if p.name == "interface").type.choices))
"""


def test_the_interface_choices_are_the_templates_interfaces() -> None:
    prepare_command = typer.main.get_command(app).commands["parity"].commands["prepare"]  # type: ignore[attr-defined]
    (option,) = [param for param in prepare_command.params if param.name == "interface"]
    assert tuple(option.type.choices) == INTERFACES
    # the enum is built from INTERFACES, not a second copy of it
    result = subprocess.run([sys.executable, "-c", CHOICES], capture_output=True, text=True, check=True)
    assert result.stdout.strip() == "state,http,grpc"
