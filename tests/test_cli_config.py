"""Every setting from derive-spec.yaml (add-config-for-every-cli-option).

Every command reads the config (D3), a flag beats the file and the file the default (D1),
a run directory comes from ``output_dir`` (D4), declarations from the file go the flags'
way (D5), some arguments stay on the command line (D6), unknown keys are refused (D7),
and every option is either configurable or recorded as command-line only (D8).
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import typer
import yaml
from typer.testing import CliRunner

from derive_spec_v2 import cli as cli_module
from derive_spec_v2.cli import COMMAND_LINE_ONLY, CONFIG_KEYS, app, config_key
from derive_spec_v2.config import config_keys, load_config
from derive_spec_v2.parity import config_path

REPO = Path(__file__).resolve().parents[1]
FIXTURE = Path(__file__).parent / "fixtures" / "tiny-cobol"


def commands(root: typer.Typer = app) -> list[tuple[str, Any]]:
    """Every leaf command of a typer tree, by its command line path (``parity status``)."""
    found: list[tuple[str, Any]] = []

    def walk(group: Any, prefix: str) -> None:
        for name, command in sorted(getattr(group, "commands", {}).items()):
            path = f"{prefix} {name}".strip()
            if isinstance(command, typer.core.TyperGroup):
                walk(command, path)
            else:
                found.append((path, command))

    walk(typer.main.get_command(root), "")
    return found


# the positional arguments a command still requires, filled with throwaway values
REQUIRED = {
    "packet set": ["{run}", "RULE-001", "keep"],
    "sites set": ["{run}", "x.py", "open"],
}


def argv_for(command: str, run: Path) -> list[str]:
    return [*command.split(), *(a.format(run=run) for a in REQUIRED.get(command, []))]


def write_config(directory: Path, data: dict[str, Any] | str, name: str = "derive-spec.yaml") -> Path:
    path = directory / name
    path.write_text(data if isinstance(data, str) else yaml.safe_dump(data), encoding="utf-8")
    return path


def payload(result) -> dict[str, Any]:  # noqa: ANN001
    return json.loads(result.stdout)


def codes(result) -> list[str]:  # noqa: ANN001
    return [f["code"] for f in payload(result)["findings"]]


def test_the_tree_is_the_one_the_design_counted() -> None:
    paths = [path for path, _command in commands()]
    # 27 configurable commands + version (add-config-for-every-cli-option),
    # + packet items, skills install, skills list (add-ds2-skills)
    # + sites parsers list, sites parsers install (add-tree-sitter-site-finders)
    assert len(paths) == 33 and "version" in paths
    assert {"packet items", "skills install", "skills list"} <= set(paths)
    assert {"sites parsers list", "sites parsers install"} <= set(paths)


# ---------------------------------------------------------------------------
# D3, D7: every command reads the config; a malformed or unknown key is E_CONFIG


@pytest.mark.parametrize("command", [path for path, _c in commands() if path != "version"])
@pytest.mark.parametrize(
    ("text", "named"),
    [
        ("runner: [unclosed\n", "not valid YAML"),
        ("runer:\n  type: claude\n", "unknown key 'runer'"),
        ("run:\n  force: true\n", "unknown key 'run.force'"),  # D6: --force has no key
        ("propose:\n  redraft: true\n", "unknown key 'propose.redraft'"),
    ],
)
def test_every_command_refuses_a_bad_config_before_anything(
    tmp_path: Path, command: str, text: str, named: str
) -> None:
    bad = write_config(tmp_path, text, "bad.yaml")
    before = sorted(p.name for p in tmp_path.iterdir())
    result = CliRunner().invoke(app, [*argv_for(command, tmp_path / "run"), "--config", str(bad), "--json"])
    assert result.exit_code == 2, result.output
    assert codes(result) == ["E_CONFIG"]
    message = payload(result)["findings"][0]["message"]
    assert str(bad) in message and named in message
    assert sorted(p.name for p in tmp_path.iterdir()) == before  # nothing written


def test_a_discovered_misspelled_key_stops_status(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.chdir(tmp_path)
    write_config(tmp_path, "runer: {type: claude}\n")
    result = CliRunner().invoke(app, ["status", "--json"])
    assert result.exit_code == 2 and codes(result) == ["E_CONFIG"]
    message = payload(result)["findings"][0]["message"]
    assert "derive-spec.yaml" in message and "runer" in message


def test_without_json_a_bad_config_is_one_stderr_line(tmp_path: Path) -> None:
    bad = write_config(tmp_path, "runer: {}\n", "bad.yaml")
    result = CliRunner().invoke(app, ["parity", "status", "--config", str(bad)])
    assert result.exit_code == 2 and result.stdout == ""
    assert result.stderr.startswith("ERROR E_CONFIG:") and "runer" in result.stderr


def test_an_explicit_file_wins_over_discovery(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    seen: list[float] = []
    _capture_rollup(monkeypatch, seen)
    monkeypatch.chdir(tmp_path)
    write_config(tmp_path, {"tracker": {"stall_minutes": 30}})
    other = write_config(tmp_path, {"tracker": {"stall_minutes": 45}}, "other.yaml")
    home = _tracker_home(tmp_path)
    result = CliRunner().invoke(app, ["tracker", "build", "--home", str(home), "--config", str(other)])
    assert result.exit_code == 0, result.output
    assert seen == [45]


# ---------------------------------------------------------------------------
# D1: flag over file over default


def _capture_rollup(monkeypatch, seen: list[float]) -> None:  # type: ignore[no-untyped-def]
    import derive_spec_v2.tracker as tracker
    import derive_spec_v2.tracker.watch as watch

    real = tracker.build_rollup

    def build_rollup(config, runs, stall_minutes=15, now=None):  # noqa: ANN001, ANN202
        seen.append(stall_minutes)
        return real(config, runs, stall_minutes=stall_minutes, now=now)

    monkeypatch.setattr(tracker, "build_rollup", build_rollup)
    monkeypatch.setattr(watch, "build_rollup", build_rollup)  # imported by name there


def _tracker_home(tmp_path: Path) -> Path:
    source = tmp_path / "legacy"
    (source / "billing").mkdir(parents=True)
    (source / "billing" / "rates.py").write_text("RATE = 1\n", encoding="utf-8")
    home = tmp_path / "derived" / "tracker"
    result = CliRunner().invoke(app, ["tracker", "init", str(source), "--home", str(home)])
    assert result.exit_code == 0, result.output
    return home


@pytest.mark.parametrize(
    ("config", "flag", "expected"),
    [
        ({"tracker": {"stall_minutes": 30}}, [], 30),  # the file
        ({"tracker": {"stall_minutes": 30}}, ["--stall-minutes", "5"], 5),  # the flag over the file
        (None, [], 15),  # the default
    ],
)
@pytest.mark.parametrize("command", ["build", "health", "watch"])
def test_the_stall_threshold(  # type: ignore[no-untyped-def]
    tmp_path: Path, monkeypatch, command: str, config: dict | None, flag: list[str], expected: float
) -> None:
    seen: list[float] = []
    home = _tracker_home(tmp_path)
    _capture_rollup(monkeypatch, seen)
    monkeypatch.chdir(tmp_path)
    if config is not None:
        write_config(tmp_path, config)
    extra = ["--once"] if command == "watch" else []
    result = CliRunner().invoke(app, ["tracker", command, "--home", str(home), *flag, *extra])
    assert result.exit_code in (0, 1), result.output
    assert set(seen) == {expected}


def test_the_tracker_home_and_once_from_the_file(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    home = _tracker_home(tmp_path)
    monkeypatch.chdir(tmp_path)
    write_config(tmp_path, {"tracker": {"home": str(home), "once": True, "interval": 0.01}})
    result = CliRunner().invoke(app, ["tracker", "watch", "--json"])
    assert result.exit_code == 0, result.output
    assert payload(result)["home"] == str(home) and payload(result)["passes"] == 1
    assert (home / "STATUS.md").is_file()


def test_tracker_init_takes_the_source_from_the_file(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    source = tmp_path / "legacy"
    (source / "billing").mkdir(parents=True)
    (source / "billing" / "rates.py").write_text("RATE = 1\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    write_config(tmp_path, {"source": str(source), "tracker": {"home": "estate/tracker"}})
    result = CliRunner().invoke(app, ["tracker", "init", "--json"])
    assert result.exit_code == 0, result.output
    assert payload(result)["features"] == ["billing"]
    assert (tmp_path / "estate" / "tracker" / "tracker.toml").is_file()


def _run(tmp_path: Path) -> Path:
    from test_parity import make_run_dir

    return make_run_dir(tmp_path, "slice-a")


def test_json_output_by_default_and_no_json_for_one_call(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = _run(tmp_path)
    monkeypatch.chdir(tmp_path)
    write_config(tmp_path, {"output": {"json": True}})
    as_json = CliRunner().invoke(app, ["status", str(run)])
    assert as_json.exit_code == 0, as_json.output
    assert "findings" in payload(as_json)  # the --json payload
    human = CliRunner().invoke(app, ["status", str(run), "--no-json"])
    assert human.exit_code == 0, human.output
    assert "findings" not in json.loads(human.stdout)  # the human form: findings, then the payload
    flagged = CliRunner().invoke(
        app, ["status", str(run), "--json", "--config", str(write_config(tmp_path, {}, "plain.yaml"))]
    )
    assert "findings" in payload(flagged)


def _no_stages(monkeypatch, seen: list[dict]) -> None:  # type: ignore[no-untyped-def]
    def run_all(cfg, source, output, journal, budgets, state, resume, findings, as_json=False):  # noqa: ANN001, ANN202
        seen.append({"resume": resume, "runner": cfg.runner.type})
        return False

    monkeypatch.setattr(cli_module, "_run_all_stages", run_all)
    monkeypatch.setattr(cli_module, "write_report", lambda out, text: out / "PIPELINE_REPORT.md")


def test_run_resume_from_the_file_continues_an_existing_run(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from test_cli import _extracted

    output = _extracted(tmp_path, monkeypatch)
    seen: list[dict] = []
    _no_stages(monkeypatch, seen)
    argv = ["run", str(FIXTURE), "--output", str(output), "--json"]
    refused = CliRunner().invoke(app, [*argv, "--config", str(write_config(tmp_path, {}, "plain.yaml"))])
    assert refused.exit_code == 2 and "already holds a run" in payload(refused)["findings"][0]["message"]
    resumed = CliRunner().invoke(
        app, [*argv, "--config", str(write_config(tmp_path, {"run": {"resume": True}}, "resume.yaml"))]
    )
    assert resumed.exit_code == 0, resumed.output
    assert seen == [{"resume": True, "runner": "claude"}]


def test_a_runner_from_the_file_on_resume_warns_like_the_flag(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from test_cli import _extracted

    output = _extracted(tmp_path, monkeypatch)  # recorded runner: claude
    seen: list[dict] = []
    _no_stages(monkeypatch, seen)
    switch = write_config(tmp_path, {"runner": {"type": "codex"}}, "codex.yaml")
    result = CliRunner().invoke(app, ["resume", str(output), "--config", str(switch), "--json"])
    assert result.exit_code == 0, result.output
    changed = [f["message"] for f in payload(result)["findings"] if f["code"] == "W_CONFIG_CHANGED"]
    assert changed == ["runner changed: claude → codex"]
    assert seen == [{"resume": True, "runner": "codex"}]


# ---------------------------------------------------------------------------
# D4: the run directory from the file


def test_status_reports_on_the_configured_run(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = _run(tmp_path)
    monkeypatch.chdir(tmp_path)
    write_config(tmp_path, {"output_dir": "slice-a"})
    result = CliRunner().invoke(app, ["status", "--json"])
    assert result.exit_code == 0, result.output
    assert payload(result)["runId"] == "run-slice-a" and payload(result)["source"] == "/tmp/estate"
    assert run.is_dir()


def test_an_explicit_argument_wins_over_output_dir(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = _run(tmp_path)
    monkeypatch.chdir(tmp_path)
    write_config(tmp_path, {"output_dir": "does-not-exist"})
    result = CliRunner().invoke(app, ["status", str(run), "--json"])
    assert result.exit_code == 0, result.output
    assert payload(result)["runId"] == "run-slice-a"


@pytest.mark.parametrize(
    ("argv", "shown", "key"),
    [
        (["status"], "OUTPUT", "output_dir"),
        (["parity", "status"], "OUTPUT", "output_dir"),
        (["propose", "--resume"], "OUTPUT", "output_dir"),
        (["handoff", "export"], "RUN", "output_dir"),
        (["handoff", "export", "{run}"], "--into", "handoff.into"),
        (["handoff", "check"], "PATH", "output_dir"),
        (["tracker", "init"], "SOURCE", "source"),
    ],
)
def test_neither_argument_nor_key_names_both(  # type: ignore[no-untyped-def]
    tmp_path: Path, monkeypatch, argv: list[str], shown: str, key: str
) -> None:
    run = _run(tmp_path)
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, [*(a.format(run=run) for a in argv), "--json"])
    assert result.exit_code == 2, result.output
    assert codes(result) == ["E_CONFIG"]
    message = payload(result)["findings"][0]["message"]
    assert shown in message and f"`{key}`" in message


def test_parity_status_over_the_configured_run(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    run = _run(tmp_path)
    monkeypatch.chdir(tmp_path)
    write_config(tmp_path, {"output_dir": str(run)})
    with_file = CliRunner().invoke(app, ["parity", "status", "--json"])
    explicit = CliRunner().invoke(app, ["parity", "status", str(run), "--json"])
    assert with_file.exit_code == explicit.exit_code and payload(with_file) == payload(explicit)


def test_propose_resume_over_the_configured_run(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import derive_spec_v2.propose.pipeline as pipeline

    run = _run(tmp_path)
    seen: list[tuple[Path, str | None]] = []

    def run_propose(*, output_dir, only, **_kwargs):  # noqa: ANN001, ANN202
        seen.append((output_dir, only))
        return SimpleNamespace(findings=[], changes=[], outOfScope=[])

    monkeypatch.setattr(pipeline, "run_propose", run_propose)
    monkeypatch.setattr(cli_module, "get_runner", lambda cfg: object())
    monkeypatch.chdir(tmp_path)
    write_config(tmp_path, {"output_dir": "slice-a", "propose": {"only": "alpha"}})
    result = CliRunner().invoke(app, ["propose", "--resume", "--json"])
    assert result.exit_code == 0, result.output
    assert seen == [(run.resolve(), "alpha")]
    flag = CliRunner().invoke(app, ["propose", "--resume", "--only", "setup", "--json"])
    assert flag.exit_code == 0, flag.output
    assert seen[-1] == (run.resolve(), "setup")


def test_handoff_export_from_the_file(tmp_path: Path, monkeypatch, fake) -> None:  # type: ignore[no-untyped-def]
    from test_handoff import make_run, make_target

    run = make_run(tmp_path)
    target = make_target(tmp_path)
    monkeypatch.chdir(tmp_path)
    write_config(tmp_path, {"output_dir": str(run), "handoff": {"into": str(target), "tools": "none"}})
    result = CliRunner().invoke(app, ["handoff", "export", "--json"])
    assert result.exit_code == 0, result.output
    assert payload(result)["target"] == str(target.resolve())
    init = fake.argv("init")
    assert init and init[0][init[0].index("--tools") + 1] == "none"
    check = CliRunner().invoke(app, ["handoff", "check", "--json"])  # path from output_dir too
    assert check.exit_code == 0, check.output


# ---------------------------------------------------------------------------
# D5: workspace declarations from the file are applied like flags


def test_the_file_declares_the_legacy_database(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from test_acts_draft import TEMPLATE, good_reply, make_acts_run, with_reset

    run = make_acts_run(tmp_path, 1, declared=False)
    config = write_config(tmp_path, {"parity": {"legacy_database": "conduit_legacy"}}, "db.yaml")
    stub = with_reset({TEMPLATE: good_reply})
    monkeypatch.setattr(cli_module, "get_runner", lambda cfg: stub)
    result = CliRunner().invoke(app, ["acts", "draft", str(run), "--config", str(config), "--json"])
    assert result.exit_code in (0, 1), result.output
    assert yaml.safe_load(config_path(run).read_text())["parity"]["legacyDatabase"] == "conduit_legacy"


def test_a_flag_wins_over_the_files_declaration(tmp_path: Path) -> None:
    from test_parity_prepare import run_with_config

    run = run_with_config(tmp_path)
    config = write_config(tmp_path, {"parity": {"legacy_database": "from_file"}}, "db.yaml")
    result = CliRunner().invoke(
        app,
        ["parity", "prepare", str(run), "--legacy-database", "from_flag", "--config", str(config), "--json"],
    )
    assert result.exit_code in (0, 1), result.output
    assert yaml.safe_load(config_path(run).read_text())["parity"]["legacyDatabase"] == "from_flag"


def test_the_file_contradicting_the_workspace_writes_nothing(tmp_path: Path) -> None:
    from test_parity_prepare import run_with_config

    run = run_with_config(tmp_path, "schema: spec-driven\nparity:\n  interface: state\n")
    before = config_path(run).read_bytes()
    config = write_config(tmp_path, {"parity": {"interface": "http"}}, "http.yaml")
    result = CliRunner().invoke(app, ["parity", "prepare", str(run), "--config", str(config), "--json"])
    assert result.exit_code == 2 and codes(result) == ["E_CONFIG"]
    assert config_path(run).read_bytes() == before
    assert not (run / ".derive-spec" / "parity").exists() and not (run / "openspec" / "INDEX.md").exists()


def test_the_files_interface_is_recorded_like_the_flag(tmp_path: Path) -> None:
    from test_parity_prepare import run_with_config

    run = run_with_config(tmp_path)
    config = write_config(tmp_path, {"parity": {"interface": "http"}}, "http.yaml")
    result = CliRunner().invoke(app, ["parity", "prepare", str(run), "--config", str(config), "--json"])
    assert result.exit_code in (0, 1), result.output
    assert payload(result)["interface"] == "http"
    assert yaml.safe_load(config_path(run).read_text())["parity"]["interface"] == "http"


# ---------------------------------------------------------------------------
# D1, D8: every option resolves through `settings`, and every option is decided


# resolved by `_prepare`, which adds a recorded run's own values to flag > file > default
PREPARED = {"runner", "model", "target_stack", "target_architecture", "pattern"}
PREPARED_PATHS = {("run", "source"), ("run", "output"), ("extract", "source"), ("extract", "output")}


def test_every_mapped_option_goes_through_settings(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    routed: dict[str, set[str]] = {}

    def capture(command, config_path, json_flag, *, require=None, **flags):  # noqa: ANN001, ANN202
        routed[command] = set(flags) | {"json_output"}
        raise typer.Exit(0)

    monkeypatch.setattr(cli_module, "_invocation", capture)
    for command, _click in commands():
        if command == "version":
            continue
        result = CliRunner().invoke(app, argv_for(command, tmp_path / "run"))
        assert result.exit_code == 0, (command, result.output)
    for command, click_command in commands():
        if command == "version":
            continue
        mapped = {
            p.name
            for p in click_command.params
            if config_key(command, p.name) is not None
            and p.name not in PREPARED
            and (command, p.name) not in PREPARED_PATHS
        }
        assert mapped <= routed[command], (command, mapped - routed[command])


def undecided(root: typer.Typer = app) -> list[str]:
    """Each option or argument with neither a config key nor a command-line-only reason;
    a key must be one the config defines, and nothing may be both."""
    keys = set(config_keys())
    found = []
    for command, click_command in commands(root):
        for param in click_command.params:
            key = config_key(command, param.name)
            only = (command, param.name) in COMMAND_LINE_ONLY or ("*", param.name) in COMMAND_LINE_ONLY
            if key is None and not only:
                found.append(f"{command} {param.opts[0]}")
            assert key is None or key in keys, (command, param.name, key)
            assert not (key and only), (command, param.name)
    return found


def test_every_option_is_configurable_or_command_line_only() -> None:
    assert undecided() == []


def test_the_completeness_check_catches_a_new_flag() -> None:
    """The same walk over a tree whose `status` gained `--retries` with no decision."""

    def status(
        output: Path | None = typer.Argument(None),  # noqa: B008
        retries: int | None = typer.Option(None, "--retries"),
        config: Path | None = cli_module.ConfigOpt,
        json_output: bool | None = cli_module.JsonOpt,
    ) -> None:
        """A stand-in."""

    probe = typer.Typer()
    probe.command("status")(status)
    probe.command("version")(cli_module.version)
    assert undecided(probe) == ["status --retries"]


def test_every_recorded_key_and_reason_names_a_real_parameter() -> None:
    params = {(path, p.name) for path, command in commands() for p in command.params}
    names = {p.name for _path, command in commands() for p in command.params}
    for command, name in [*CONFIG_KEYS, *COMMAND_LINE_ONLY]:
        assert ((command, name) in params) if command != "*" else (name in names), (command, name)
    assert all(reason for reason in COMMAND_LINE_ONLY.values())


# ---------------------------------------------------------------------------
# D10: settled at verify (2026-11-11)


@pytest.mark.parametrize("command", ["run", "extract"])
@pytest.mark.parametrize(
    ("file_resume", "flags", "expected"),
    [
        (True, ["--force"], False),  # a typed --force wins over the file's run.resume
        (True, ["--force", "--resume"], True),  # both typed: the rule they always had
        (True, [], True),
        (False, ["--force"], False),
    ],
)
def test_a_typed_force_wins_over_the_files_resume(  # type: ignore[no-untyped-def]
    tmp_path: Path, monkeypatch, command: str, file_resume: bool, flags: list[str], expected: bool
) -> None:
    seen: list[tuple[bool, bool]] = []

    def prepare(*, resume, force, **_kwargs):  # noqa: ANN001, ANN202
        seen.append((resume, force))
        raise typer.Exit(0)

    monkeypatch.setattr(cli_module, "_prepare", prepare)
    config = write_config(tmp_path, {"run": {"resume": file_resume}}, "resume.yaml")
    result = CliRunner().invoke(app, [command, str(FIXTURE), *flags, "--config", str(config)])
    assert result.exit_code == 0, result.output
    assert seen == [(expected, "--force" in flags)]


def test_a_typed_force_moves_the_run_aside_despite_the_files_resume(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from test_cli import _extracted

    output = _extracted(tmp_path, monkeypatch)
    earlier = json.loads((output / ".derive-spec" / "state.json").read_text())["runId"]
    seen: list[dict] = []
    _no_stages(monkeypatch, seen)
    config = write_config(tmp_path, {"run": {"resume": True}}, "resume.yaml")
    result = CliRunner().invoke(
        app, ["run", str(FIXTURE), "--output", str(output), "--force", "--config", str(config), "--json"]
    )
    assert result.exit_code == 0, result.output
    moved = output / ".derive-spec" / "previous" / earlier  # run ids are per second: they may repeat
    assert payload(result)["movedAside"] == str(moved) and (moved / ".derive-spec" / "state.json").is_file()
    assert seen == [{"resume": False, "runner": "claude"}]


def test_redraft_takes_its_change_from_the_command_line_only(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import derive_spec_v2.propose.pipeline as pipeline

    run = _run(tmp_path)
    state = run / ".derive-spec" / "state.json"
    before = state.read_bytes()
    drafted = SimpleNamespace(findings=[], changes=[], outOfScope=[])
    monkeypatch.setattr(pipeline, "run_propose", lambda **_kwargs: drafted)
    monkeypatch.setattr(cli_module, "get_runner", lambda cfg: object())
    only = write_config(tmp_path, {"propose": {"only": "alpha"}}, "only.yaml")
    refused = CliRunner().invoke(app, ["propose", str(run), "--redraft", "--config", str(only), "--json"])
    assert refused.exit_code == 2 and codes(refused) == ["E_CONFIG"]
    assert "--only <slug> on the command line" in payload(refused)["findings"][0]["message"]
    assert state.read_bytes() == before  # nothing deleted
    typed = CliRunner().invoke(
        app, ["propose", str(run), "--only", "alpha", "--redraft", "--config", str(only), "--json"]
    )
    assert typed.exit_code == 0, typed.output
    changes = [c["changeId"] for c in json.loads(state.read_text())["propose"]["changes"]]
    assert "derive-alpha" not in changes  # the typed --only re-drafts as before


def test_relative_paths_in_the_file_are_relative_to_the_file(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _run(tmp_path)  # tmp_path/slice-a
    write_config(tmp_path, {"output_dir": "slice-a"})
    (tmp_path / "notes").mkdir()
    monkeypatch.chdir(tmp_path / "notes")
    found = CliRunner().invoke(app, ["status", "--json"])  # the file is discovered from a subdirectory
    assert found.exit_code == 0, found.output
    assert payload(found)["runId"] == "run-slice-a"

    (tmp_path / "conf").mkdir()
    write_config(tmp_path / "conf", {"output_dir": "../slice-a"}, "flask.yaml")
    elsewhere = CliRunner().invoke(app, ["status", "--config", "../conf/flask.yaml", "--json"])
    assert elsewhere.exit_code == 0, elsewhere.output
    assert payload(elsewhere)["runId"] == "run-slice-a"
    flag = CliRunner().invoke(app, ["status", "slice-a", "--json"])  # a flag stays cwd-relative
    assert flag.exit_code == 2, flag.output


@pytest.mark.parametrize(
    "argv",
    [
        ["tracker", "build", "--stall-minutes", "0"],
        ["tracker", "health", "--stall-minutes", "-3"],
        ["tracker", "watch", "--once", "--interval", "0"],
    ],
)
def test_a_flag_gets_the_files_range_rule(tmp_path: Path, argv: list[str]) -> None:
    home = _tracker_home(tmp_path)
    result = CliRunner().invoke(app, [*argv, "--home", str(home), "--json"])
    assert result.exit_code == 2, result.output
    assert codes(result) == ["E_CONFIG"]
    assert "must be greater than 0" in payload(result)["findings"][0]["message"]


def test_the_file_contradicting_the_workspace_in_acts_draft_writes_nothing(
    tmp_path: Path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    from test_acts_draft import make_acts_run

    run = make_acts_run(tmp_path, 1, declared=True)  # declares parity.legacyDatabase: legacy_db
    before = config_path(run).read_bytes()
    config = write_config(tmp_path, {"parity": {"legacy_database": "other_db"}}, "db.yaml")

    def no_runner(cfg):  # noqa: ANN001, ANN202
        raise AssertionError("a refused draft builds no runner")

    monkeypatch.setattr(cli_module, "get_runner", no_runner)
    result = CliRunner().invoke(app, ["acts", "draft", str(run), "--config", str(config), "--json"])
    assert result.exit_code == 2, result.output
    assert codes(result) == ["E_CONFIG"]
    assert config_path(run).read_bytes() == before
    assert not (run / "analysis" / "acts.json").exists()


# ---------------------------------------------------------------------------
# D8: the example file lists every key


def _leaves(data: Any, prefix: str = "") -> set[str]:
    if isinstance(data, dict):
        out: set[str] = set()
        for key, value in data.items():
            nested = isinstance(value, dict) and value  # an empty mapping (`env: {}`) is a key's value
            out |= _leaves(value, f"{prefix}{key}.") if nested else {f"{prefix}{key}"}
        return out
    return set()


def test_the_example_lists_every_key_and_loads() -> None:
    example = REPO / "derive-spec.yaml.example"
    data = yaml.safe_load(example.read_text(encoding="utf-8"))
    assert _leaves(data) == set(config_keys())
    load_config(example)  # no finding


# ---------------------------------------------------------------------------
# 4.3: the README documents every key and every command-line-only argument, and its
# examples run


def _configuration_section() -> str:
    text = (REPO / "README.md").read_text(encoding="utf-8")
    start = text.index("## Configuration (`derive-spec.yaml`, optional)")
    return text[start : text.index("\n## ", start + 1)]


def _yaml_blocks(section: str) -> list[str]:
    import re

    return re.findall(r"```yaml\n(.*?)```", section, flags=re.DOTALL)


def test_every_readme_config_block_loads(tmp_path: Path) -> None:
    blocks = _yaml_blocks(_configuration_section())
    assert len(blocks) == 2
    for n, block in enumerate(blocks):
        load_config(write_config(tmp_path, block, f"block-{n}.yaml"))


def test_the_readme_names_every_key_and_every_command_line_only_argument() -> None:
    section = _configuration_section()
    documented = set(_leaves(yaml.safe_load(_yaml_blocks(section)[0])))
    for key in set(config_keys()) - documented:  # the first block shows the run settings
        assert f"`{key}`" in section, key
    for flag in ("--force", "--redraft", "--stdin", "--config", "packet set", "sites set", "--note"):
        assert flag in section, flag


def test_the_readme_run_directory_example_runs(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from test_parity import make_run_dir

    import derive_spec_v2.propose.pipeline as pipeline

    run = make_run_dir(tmp_path / "derived-specs", "flask")
    monkeypatch.chdir(tmp_path)
    write_config(tmp_path, _yaml_blocks(_configuration_section())[1])
    seen: list[Path] = []

    def run_propose(*, output_dir, **_kwargs):  # noqa: ANN001, ANN202
        seen.append(output_dir)
        return SimpleNamespace(findings=[], changes=[], outOfScope=[])

    monkeypatch.setattr(pipeline, "run_propose", run_propose)
    monkeypatch.setattr(cli_module, "get_runner", lambda cfg: object())
    status = CliRunner().invoke(app, ["status"])  # output.json: true in the example
    assert status.exit_code == 0, status.output
    assert payload(status)["runId"] == "run-flask"
    proposed = CliRunner().invoke(app, ["propose", "--resume"])
    assert proposed.exit_code == 0, proposed.output
    assert seen == [run.resolve()]
    parity = CliRunner().invoke(app, ["parity", "status"])
    assert parity.exit_code in (0, 1), parity.output
    explicit = CliRunner().invoke(app, ["parity", "status", str(run)])
    assert payload(parity) == payload(explicit)
