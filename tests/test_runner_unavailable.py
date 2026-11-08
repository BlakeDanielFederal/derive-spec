"""A runner outage stops a run resumable, end to end through the CLI.

Observed live on the Flask RealWorld run: the Ollama-cloud session limit made
every `claude -p` call return a 429 error envelope; the old behavior journaled
each call as exhausted (null) and marched on. Now: exit 2 with
E_RUNNER_UNAVAILABLE, state written, nothing journaled for the call, and a
resume with a healthy runner finishes the stage.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import StubRunner
from test_e2e_stub import make_full_stub
from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.runner.base import RunnerResult
from derive_spec_v2.state import Journal, StateStore

FIXTURE = Path(__file__).parent / "fixtures" / "tiny-cobol"

# The stub's reply is its stdout, so a silent attempt is an empty stdout with the
# error on stderr (the claude adapter's is_error envelope → "" is unit-tested in
# test_runner_adapters).
RATE_LIMITED = RunnerResult(
    1, "", "API Error: Request rejected (429) · you have reached your session usage limit", 0.0
)


def test_outage_stops_resumable_then_resume_completes(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    down = StubRunner({"extract_lens": lambda call: RATE_LIMITED})
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: down)
    output = tmp_path / "derived"
    cli = CliRunner()

    stopped = cli.invoke(app, ["extract", str(FIXTURE), "--output", str(output), "-r", "claude", "--json"])
    assert stopped.exit_code == 2, stopped.output
    payload = json.loads(stopped.output)
    assert payload["stopped"] == "runner unavailable"
    unavailable = [f for f in payload["findings"] if f["code"] == "E_RUNNER_UNAVAILABLE"]
    assert unavailable and "429" in unavailable[0]["message"]
    assert f"ds2 resume {output}" in unavailable[0]["message"]

    # three lens calls, each silent at most 1 + 2 times, never a repair prompt
    assert 3 <= len(down.calls) <= 9
    assert len({c.prompt for c in down.calls}) <= 3

    # state exists from the first second; the stage is pending, not failed
    state = StateStore(output).load()
    assert state is not None and state.extract.status.value == "pending"
    # nothing was journaled as exhausted
    assert Journal(output / ".derive-spec" / "journal.jsonl").stats()["results"] == 0

    status = cli.invoke(app, ["status", str(output), "--json"])
    assert status.exit_code == 0
    assert json.loads(status.output)["stages"]["extract"] == "pending"

    # the resume: the runner is healthy again, the stage completes
    healthy = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: healthy)
    resumed = cli.invoke(
        app, ["extract", str(FIXTURE), "--output", str(output), "-r", "claude", "--resume", "--json"]
    )
    assert resumed.exit_code == 0, resumed.output
    state = StateStore(output).load()
    assert state is not None and state.extract.status.value == "done"
    assert (output / "analysis" / "BUSINESS_RULES.md").is_file()


def test_full_run_reports_the_outage_with_a_resume_hint(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    down = StubRunner({"extract_lens": lambda call: RATE_LIMITED})
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: down)
    output = tmp_path / "derived"

    result = CliRunner().invoke(app, ["run", str(FIXTURE), "--output", str(output), "-r", "claude", "--json"])
    assert result.exit_code == 2, result.output
    payload = json.loads(result.output)
    assert payload["stages"] == {"extract": "pending", "group": "pending", "propose": "pending"}
    report = (output / "PIPELINE_REPORT.md").read_text(encoding="utf-8")
    assert "E_RUNNER_UNAVAILABLE" in report
    assert f"`ds2 resume {output}`" in report


def test_resume_passes_plain_values_for_every_run_parameter(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    # `ds2 resume` calls run() directly, so a run() parameter it omits keeps its
    # typer.Option default object — truthy, copied into the config, and the config
    # dump crashed (the --pattern omission, live 2026-11-08)
    import inspect

    import typer

    from derive_spec_v2 import cli as cli_module

    down = StubRunner({"extract_lens": lambda call: RATE_LIMITED})
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: down)
    output = tmp_path / "derived"
    runner = CliRunner()
    stopped = runner.invoke(app, ["extract", str(FIXTURE), "--output", str(output), "-r", "claude"])
    assert stopped.exit_code == 2, stopped.output

    expected = set(inspect.signature(cli_module._prepare).parameters)
    seen: dict[str, object] = {}

    def capture(**kwargs: object):  # noqa: ANN202
        seen.update(kwargs)
        raise typer.Exit(0)

    monkeypatch.setattr(cli_module, "_prepare", capture)
    result = runner.invoke(app, ["resume", str(output), "-r", "claude"])
    assert result.exit_code == 0, result.output
    assert set(seen) == expected
    leaked = {k: v for k, v in seen.items() if isinstance(v, typer.models.ParameterInfo)}
    assert not leaked, leaked
    assert seen["resume"] is True and seen["pattern"] is None


@pytest.mark.openspec
def test_ds2_resume_finishes_a_run_stopped_by_an_outage(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    down = StubRunner({"extract_lens": lambda call: RATE_LIMITED})
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: down)
    output = tmp_path / "derived"
    cli = CliRunner()
    stopped = cli.invoke(app, ["run", str(FIXTURE), "--output", str(output), "-r", "claude", "--json"])
    assert stopped.exit_code == 2, stopped.output

    # exactly the command the finding and the report tell the operator to run
    healthy = make_full_stub()
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: healthy)
    resumed = cli.invoke(app, ["resume", str(output), "--json"])
    assert resumed.exit_code == 0, resumed.output
    assert json.loads(resumed.output)["stages"] == {"extract": "done", "group": "done", "propose": "done"}


def _stopped_extract(tmp_path: Path, monkeypatch, *flags: str) -> Path:  # type: ignore[no-untyped-def]
    down = StubRunner({"extract_lens": lambda call: RATE_LIMITED})
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: down)
    output = tmp_path / "derived"
    stopped = CliRunner().invoke(app, ["extract", str(FIXTURE), "--output", str(output), *flags])
    assert stopped.exit_code == 2, stopped.output
    return output


def _resume_extract(output: Path, monkeypatch, *flags: str) -> tuple[list[tuple[str, str | None]], dict]:  # type: ignore[no-untyped-def]
    healthy = make_full_stub()
    used: list[tuple[str, str | None]] = []

    def get_runner(cfg):  # noqa: ANN001, ANN202
        used.append((cfg.type, cfg.model))
        return healthy

    monkeypatch.setattr("derive_spec_v2.cli.get_runner", get_runner)
    resumed = CliRunner().invoke(
        app, ["extract", str(FIXTURE), "--output", str(output), "--resume", "--json", *flags]
    )
    assert resumed.exit_code == 0, resumed.output
    return used, json.loads(resumed.output)


def _changed(payload: dict) -> list[str]:
    return [f["message"] for f in payload["findings"] if f["code"] == "W_CONFIG_CHANGED"]


def test_a_bare_resume_continues_on_the_recorded_runner_and_model(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    # the call hash embeds runner + model: falling back to claude + the CLI's default
    # model (the old behavior) re-ran every call and left state.model claiming otherwise
    output = _stopped_extract(tmp_path, monkeypatch, "-r", "codex", "-m", "model-a")
    used, payload = _resume_extract(output, monkeypatch)
    assert set(used) == {("codex", "model-a")}
    assert _changed(payload) == []
    state = StateStore(output).load()
    assert state is not None and (state.runner, state.model) == ("codex", "model-a")


def test_an_explicit_model_on_resume_wins_and_warns(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    output = _stopped_extract(tmp_path, monkeypatch, "-r", "codex", "-m", "model-a")
    used, payload = _resume_extract(output, monkeypatch, "-m", "model-b", "-r", "claude")
    assert set(used) == {("claude", "model-b")}
    assert _changed(payload) == ["runner changed: codex → claude", "model changed: model-a → model-b"]
    state = StateStore(output).load()
    assert state is not None and (state.runner, state.model) == ("claude", "model-b")


def test_a_config_file_counts_as_asked_only_for_what_it_sets(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    output = _stopped_extract(tmp_path, monkeypatch, "-r", "codex", "-m", "model-a")
    budgets_only = tmp_path / "budgets.yaml"
    budgets_only.write_text("budgets: {}\n", encoding="utf-8")
    used, payload = _resume_extract(output, monkeypatch, "--config", str(budgets_only))
    assert set(used) == {("codex", "model-a")} and _changed(payload) == []

    sets_model = tmp_path / "model.yaml"
    sets_model.write_text("runner:\n  model: model-c\n", encoding="utf-8")
    used, payload = _resume_extract(output, monkeypatch, "--config", str(sets_model))
    assert set(used) == {("codex", "model-c")}
    assert _changed(payload) == ["model changed: model-a → model-c"]


def test_an_unscripted_stub_call_gets_the_smallest_valid_reply() -> None:
    from conftest import minimal_reply
    from pydantic import BaseModel, Field

    class Needs(BaseModel):
        items: list[str]
        label: str
        optional: list[str] = Field(default_factory=list)

    assert minimal_reply(Needs) == {"items": [], "label": ""}
    assert Needs.model_validate(minimal_reply(Needs))
    assert minimal_reply(None) == {}
