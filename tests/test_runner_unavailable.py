"""A runner outage stops a run resumable, end to end through the CLI.

Observed live on the Flask RealWorld run: the Ollama-cloud session limit made
every `claude -p` call return a 429 error envelope; the old behavior journaled
each call as exhausted (null) and marched on. Now: exit 2 with
E_RUNNER_UNAVAILABLE, state written, nothing journaled for the call, and a
resume with a healthy runner finishes the stage.
"""

from __future__ import annotations

import json
import shlex
from pathlib import Path

import pytest
from conftest import StubRunner
from test_e2e_stub import make_full_stub
from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.runner.base import RunnerResult
from derive_spec_v2.runner.custom import CustomRunner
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


# exit 1 with the error on STDOUT: not an answer, so silent like the envelope above
ERROR_ON_STDOUT = RunnerResult(1, "Error: 429 Too Many Requests", "", 0.0)


@pytest.mark.openspec
@pytest.mark.parametrize("outage", [RATE_LIMITED, ERROR_ON_STDOUT], ids=["stderr", "stdout"])
def test_ds2_resume_finishes_a_run_stopped_by_an_outage(tmp_path: Path, monkeypatch, outage) -> None:  # type: ignore[no-untyped-def]
    down = StubRunner({"extract_lens": lambda call: outage})
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: down)
    output = tmp_path / "derived"
    cli = CliRunner()
    stopped = cli.invoke(app, ["run", str(FIXTURE), "--output", str(output), "-r", "claude", "--json"])
    assert stopped.exit_code == 2, stopped.output
    assert "E_RUNNER_UNAVAILABLE" in {f["code"] for f in json.loads(stopped.output)["findings"]}
    assert Journal(output / ".derive-spec" / "journal.jsonl").stats()["results"] == 0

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


def test_an_error_printed_on_stdout_with_a_failed_exit_is_an_outage(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    # a custom runner that exits 1 and prints its error on STDOUT: the old rule counted
    # the text as the model's reply, spent the repairs on it, and journaled a null
    attempts = tmp_path / "attempts.log"
    script = f"echo attempt >> '{attempts}'; echo 'Error: 429 Too Many Requests'; exit 1"
    monkeypatch.setenv("DS2_RUNNER_CMD", shlex.join(["sh", "-c", script]))
    output = tmp_path / "derived"
    cli = CliRunner()

    stopped = cli.invoke(app, ["extract", str(FIXTURE), "--output", str(output), "-r", "custom", "--json"])
    assert stopped.exit_code == 2, stopped.output
    payload = json.loads(stopped.output)
    unavailable = [f for f in payload["findings"] if f["code"] == "E_RUNNER_UNAVAILABLE"]
    assert unavailable and "429 Too Many Requests" in unavailable[0]["message"]
    assert 3 <= len(attempts.read_text(encoding="utf-8").splitlines()) <= 9

    journal_text = (output / ".derive-spec" / "journal.jsonl").read_text(encoding="utf-8")
    lines = [json.loads(line) for line in journal_text.splitlines()]
    called = {line["key"] for line in lines if line["type"] == "call"}
    assert called and not [line for line in lines if line["type"] == "result"]

    # the resume runs those very calls: same runner name, same keys, now answered
    healthy = make_full_stub()
    healthy.name = "custom"
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: healthy)
    resumed = cli.invoke(
        app, ["extract", str(FIXTURE), "--output", str(output), "-r", "custom", "--resume", "--json"]
    )
    assert resumed.exit_code == 0, resumed.output
    journal = Journal(output / ".derive-spec" / "journal.jsonl")
    assert all(journal.completed(key) for key in called)


TIMED_OUT = RunnerResult(124, "", "timed out", 45.0, timed_out=True)


@pytest.mark.parametrize("command", ["extract", "run"])
def test_a_call_that_always_times_out_stops_with_e_runner_timeout(  # type: ignore[no-untyped-def]
    tmp_path: Path, monkeypatch, command: str
) -> None:
    slow = StubRunner({"extract_lens": lambda call: TIMED_OUT})
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: slow)
    config = tmp_path / "ds2.yaml"
    config.write_text("runner:\n  timeout_s: 45\n", encoding="utf-8")
    output = tmp_path / "derived"
    argv = [command, str(FIXTURE), "--output", str(output), "-r", "claude", "--config", str(config), "--json"]

    result = CliRunner().invoke(app, argv)
    assert result.exit_code == 2, result.output
    findings = json.loads(result.output)["findings"]
    timeouts = [f for f in findings if f["code"] == "E_RUNNER_TIMEOUT"]
    assert timeouts and not [f for f in findings if f["code"] == "E_RUNNER_UNAVAILABLE"]
    message = timeouts[0]["message"]
    assert timeouts[0]["element"] in message and timeouts[0]["element"].startswith("extract:")
    assert "runner.timeout_s 45" in message and f"ds2 resume {output}" in message
    assert Journal(output / ".derive-spec" / "journal.jsonl").stats()["results"] == 0
    state = StateStore(output).load()
    assert state is not None and state.extract.status.value == "pending"


def _cannot_start(kind: str, monkeypatch) -> CustomRunner:  # type: ignore[no-untyped-def]
    if kind == "argv":  # the prompt rides in argv: past the OS limit exec fails with E2BIG
        return CustomRunner(["true", "{prompt}" + "x" * 2_000_000])

    def refuse(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        raise PermissionError(13, "Permission denied", "my-agent")

    monkeypatch.setattr("derive_spec_v2.runner.base.subprocess.run", refuse)
    return CustomRunner(["my-agent"])


@pytest.mark.parametrize(
    ("kind", "command", "named"),
    [("argv", "extract", "Argument list too long"), ("permission", "run", "Permission denied")],
)
def test_a_runner_that_cannot_start_exits_2_with_e_runner_failed(  # type: ignore[no-untyped-def]
    tmp_path: Path, monkeypatch, kind: str, command: str, named: str
) -> None:
    runner = _cannot_start(kind, monkeypatch)
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: runner)
    output = tmp_path / "derived"

    result = CliRunner().invoke(app, [command, str(FIXTURE), "--output", str(output), "--json"])
    assert result.exit_code == 2, result.output
    assert result.exception is None or isinstance(result.exception, SystemExit)  # no traceback
    failed = [f for f in json.loads(result.output)["findings"] if f["code"] == "E_RUNNER_FAILED"]
    assert failed and named in failed[0]["message"]
    assert Journal(output / ".derive-spec" / "journal.jsonl").stats()["results"] == 0


def test_an_extract_whose_reply_holds_a_lone_surrogate_completes(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    # a reply carrying "\ud83d" (half an emoji): journaled, checkpointed, and rendered —
    # scrubbed to U+FFFD at parse time, so no writer downstream can fail to encode it
    from test_e2e_stub import FIXTURE, _lens

    stub = make_full_stub()

    def lens_with_surrogate(call):  # noqa: ANN001, ANN202
        reply = json.dumps(_lens(call))
        return reply.replace('"name": "', '"name": "\\ud83d ', 1)

    stub.scripts["extract_lens"] = lens_with_surrogate
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    output = tmp_path / "out"
    result = CliRunner().invoke(app, ["extract", str(FIXTURE), "--output", str(output), "--json"])
    assert result.exit_code == 0, result.output
    cards = (output / "analysis" / "BUSINESS_RULES.md").read_text(encoding="utf-8")
    assert "�" in cards
    assert "\\ud83d" not in (output / "analysis" / "rules_result.json").read_text(encoding="utf-8")


def test_a_runner_switch_without_a_model_drops_the_recorded_model(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    # D12: `opus` belongs to claude; resumed on codex without -m, codex gets its own default
    output = _stopped_extract(tmp_path, monkeypatch, "-r", "claude", "-m", "opus")
    used, payload = _resume_extract(output, monkeypatch, "-r", "codex")
    assert set(used) == {("codex", None)}
    assert _changed(payload) == [
        "runner changed: claude → codex",
        "model changed: opus → the runner's default",
    ]
    state = StateStore(output).load()
    assert state is not None and (state.runner, state.model) == ("codex", None)


# ---------------------------------------------------------------------------
# D27: the module pattern is recorded


def _sliced_estate(tmp_path: Path) -> Path:
    estate = tmp_path / "estate"
    for module in ("payroll", "billing"):
        (estate / module).mkdir(parents=True)
        (estate / module / f"{module}.py").write_text(
            "".join(f"def {module}_{n}(x):\n    return x + {n}\n" for n in range(5)), encoding="utf-8"
        )
    return estate


def _extract_prompts(stub: StubRunner) -> list[str]:
    return [call.prompt for call in stub.calls if call.phase == "extract"]


def _sliced_run(tmp_path: Path, monkeypatch) -> tuple[Path, Path]:  # type: ignore[no-untyped-def]
    estate = _sliced_estate(tmp_path)
    down = StubRunner({"extract_lens": lambda call: RATE_LIMITED})
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: down)
    output = tmp_path / "derived"
    argv = ["run", str(estate), "--output", str(output), "--pattern", "payroll/*", "--json"]
    stopped = CliRunner().invoke(app, argv)
    assert stopped.exit_code == 2, stopped.output
    prompts = _extract_prompts(down)
    assert prompts and all("payroll/payroll.py" in p and "billing" not in p for p in prompts)
    return estate, output


def test_a_sliced_run_resumed_bare_stays_on_its_slice(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _estate, output = _sliced_run(tmp_path, monkeypatch)
    state = StateStore(output).load()
    assert state is not None and state.modulePattern == "payroll/*"

    still_down = StubRunner({"extract_lens": lambda call: RATE_LIMITED})
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: still_down)
    resumed = CliRunner().invoke(app, ["resume", str(output), "--json"])
    assert resumed.exit_code == 2, resumed.output
    assert _changed(json.loads(resumed.stdout)) == []
    prompts = _extract_prompts(still_down)
    assert prompts and all("payroll/payroll.py" in p and "billing" not in p for p in prompts)


def test_another_slice_asked_for_on_resume_warns_and_is_recorded(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    estate, output = _sliced_run(tmp_path, monkeypatch)
    down = StubRunner({"extract_lens": lambda call: RATE_LIMITED})
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: down)
    argv = ["run", str(estate), "--output", str(output), "--pattern", "billing/*", "--resume", "--json"]
    resumed = CliRunner().invoke(app, argv)
    assert resumed.exit_code == 2, resumed.output
    assert _changed(json.loads(resumed.stdout)) == ["module pattern changed: 'payroll/*' → 'billing/*'"]
    state = StateStore(output).load()
    assert state is not None and state.modulePattern == "billing/*"
    prompts = _extract_prompts(down)
    assert prompts and all("billing/billing.py" in p and "payroll" not in p for p in prompts)

    # the config file's extract.module_pattern asks too
    config = tmp_path / "slice.yaml"
    config.write_text("extract:\n  module_pattern: payroll/*\n", encoding="utf-8")
    argv = ["run", str(estate), "--output", str(output), "--config", str(config), "--resume", "--json"]
    again = CliRunner().invoke(app, argv)
    assert _changed(json.loads(again.stdout)) == ["module pattern changed: 'billing/*' → 'payroll/*'"]


def test_a_state_recorded_before_the_pattern_field_resumes_over_the_whole_estate(  # type: ignore[no-untyped-def]
    tmp_path: Path, monkeypatch
) -> None:
    estate = _sliced_estate(tmp_path)
    output = tmp_path / "derived"
    down = StubRunner({"extract_lens": lambda call: RATE_LIMITED})
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: down)
    assert CliRunner().invoke(app, ["run", str(estate), "--output", str(output)]).exit_code == 2
    state_file = output / ".derive-spec" / "state.json"
    recorded = json.loads(state_file.read_text(encoding="utf-8"))
    recorded.pop("modulePattern", None)  # what a state written before D27 holds
    state_file.write_text(json.dumps(recorded), encoding="utf-8")
    state = StateStore(output).load()
    assert state is not None and state.modulePattern is None

    still_down = StubRunner({"extract_lens": lambda call: RATE_LIMITED})
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: still_down)
    resumed = CliRunner().invoke(app, ["resume", str(output), "--json"])
    assert resumed.exit_code == 2, resumed.output
    assert _changed(json.loads(resumed.stdout)) == []
    prompts = _extract_prompts(still_down)
    assert prompts and all("payroll/payroll.py" in p and "billing/billing.py" in p for p in prompts)
