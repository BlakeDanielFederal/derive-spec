"""Adapter argv construction, reply parsing, get_runner, and run_keyed resume/repair."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import StubRunner, make_call

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import BudgetsConfig, RunnerConfig
from derive_spec_v2.models.rules import ExtractorResult
from derive_spec_v2.runner import get_runner, run_keyed
from derive_spec_v2.runner.base import READ_ONLY_DENY, RunnerResult, RunnerUnavailable
from derive_spec_v2.runner.claude import ClaudeRunner
from derive_spec_v2.runner.codex import CodexRunner
from derive_spec_v2.runner.copilot import CopilotRunner
from derive_spec_v2.runner.custom import CustomRunner
from derive_spec_v2.runner.gemini import GeminiRunner


def test_claude_argv_read_only(tmp_path: Path) -> None:
    runner = ClaudeRunner(default_model="opus")
    call = make_call(tmp_path, prompt="mine rules")
    argv, stdin = runner.build(call)
    assert argv[0] == "claude" and "-p" in argv
    assert "--output-format" in argv and argv[argv.index("--output-format") + 1] == "json"
    assert "--model" in argv and argv[argv.index("--model") + 1] == "opus"
    assert READ_ONLY_DENY in argv
    assert stdin == "mine rules"


def test_claude_reply_envelope_and_cost() -> None:
    runner = ClaudeRunner()
    envelope = json.dumps(
        {"type": "result", "is_error": False, "result": '{"rules": []}', "total_cost_usd": 0.42}
    )
    result = RunnerResult(0, envelope, "", 1.0)
    assert runner.reply_text(result) == '{"rules": []}'
    assert runner.extract_cost(envelope) == 0.42
    assert runner.reply_text(RunnerResult(0, json.dumps({"is_error": True}), "", 1.0)) == ""
    assert runner.reply_text(RunnerResult(0, "raw text", "", 1.0)) == "raw text"


def test_claude_envelope_after_stdout_noise() -> None:
    """claude can print warnings and model notices to stdout BEFORE the JSON
    envelope (observed live with a custom ANTHROPIC_MODEL)."""
    runner = ClaudeRunner()
    noisy = (
        "⚠ claude.ai connectors are disabled because ANTHROPIC_API_KEY is set\n"
        '[claude-code:unrecognized_model] {"model":"kimi-k3:cloud","query_source":"sdk"}\n'
        + json.dumps({"type": "result", "is_error": False, "result": '{"rules": []}', "total_cost_usd": 0.1})
    )
    result = RunnerResult(0, noisy, "", 9.0)
    assert runner.reply_text(result) == '{"rules": []}'
    assert runner.extract_cost(noisy) == pytest.approx(0.1)


def test_claude_error_text_carries_the_api_error() -> None:
    """Observed live: an Ollama-cloud session limit comes back as an is_error
    envelope whose `result` is the API error — that text, not an empty stderr,
    is what the finding must say."""
    runner = ClaudeRunner()
    envelope = json.dumps(
        {
            "type": "result",
            "is_error": True,
            "result": "API Error: Request rejected (429) · you have reached your session usage limit",
        }
    )
    result = RunnerResult(1, envelope, "", 2.0)
    assert runner.reply_text(result) == ""
    assert "429" in runner.error_text(result)
    assert runner.error_text(RunnerResult(1, "", "boom", 0.1)) == "boom"
    assert runner.error_text(RunnerResult(1, "", "", 0.1)) == "no reply"


def test_copilot_codex_gemini_argv(tmp_path: Path) -> None:
    call = make_call(tmp_path, prompt="PROMPT")
    argv, stdin = CopilotRunner().build(call)
    assert argv[0] == "copilot" and argv[-1] == "--silent" and argv[argv.index("-p") + 1] == "PROMPT"
    assert stdin is None

    argv, _ = CodexRunner().build(call)
    assert argv[0] == "codex" and argv[1] == "exec" and argv[-1] == "PROMPT"
    assert argv[argv.index("--sandbox") + 1] == "read-only"

    argv, _ = GeminiRunner(default_model="flash").build(call)
    assert argv[0] == "gemini" and argv[-1] == "PROMPT"
    assert argv[argv.index("--model") + 1] == "flash"


def test_custom_runner_placeholder_vs_stdin(tmp_path: Path) -> None:
    call = make_call(tmp_path, prompt="the prompt")
    substituted = CustomRunner(["zsh", "-i", "-c", 'ollamacode "$@"', "ollamacode", "{prompt}"])
    argv, stdin = substituted.build(call)
    assert argv[-1] == "the prompt" and stdin is None

    piped = CustomRunner(["my-agent", "--stdin"])
    argv, stdin = piped.build(call)
    assert argv == ["my-agent", "--stdin"] and stdin == "the prompt"


def test_get_runner_types() -> None:
    assert isinstance(get_runner(RunnerConfig(type="claude")), ClaudeRunner)
    assert isinstance(get_runner(RunnerConfig(type="custom", command=["x"])), CustomRunner)


def test_get_runner_env_overrides_custom(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("DS2_RUNNER_CMD", "env-agent --flag")
    runner = get_runner(RunnerConfig(type="custom", command=["config-agent"]))
    assert isinstance(runner, CustomRunner) and runner.command_prefix == ["env-agent", "--flag"]


def test_call_hash_stability(tmp_path: Path) -> None:
    a = make_call(tmp_path, inputs={"shard": "x"}, prompt="p")
    b = make_call(tmp_path, inputs={"shard": "x"}, prompt="p")
    assert a.call_hash("claude") == b.call_hash("claude")
    assert a.call_hash("claude") != a.call_hash("codex")
    assert a.call_hash("claude") != make_call(tmp_path, inputs={"shard": "y"}).call_hash("claude")
    assert a.call_hash("claude") != make_call(tmp_path, prompt="other").call_hash("claude")
    # a different model is a different call
    assert a.call_hash("claude") != a.call_hash("claude", runner_default_model="opus")


def test_run_keyed_journal_replay(tmp_path: Path, journal, budgets) -> None:
    stub = StubRunner({"t": lambda call: {"rules": []}})
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    payload, findings = run_keyed(stub, call, journal=journal, budgets=budgets)
    assert isinstance(payload, ExtractorResult) and not findings
    assert len(stub.calls) == 1
    # a second identical call is a pure replay: no new runner invocation
    payload2, _ = run_keyed(stub, call, journal=journal, budgets=budgets)
    assert len(stub.calls) == 1
    assert isinstance(payload2, ExtractorResult)


def test_run_keyed_repairs_then_succeeds(tmp_path: Path, journal, budgets) -> None:
    stub = StubRunner({"t": lambda call: {"rules": []}}, fail_times=1)
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    payload, findings = run_keyed(stub, call, journal=journal, budgets=budgets)
    assert isinstance(payload, ExtractorResult)
    assert len(stub.calls) == 2  # junk, then repaired
    assert stub.calls[1].prompt != call.prompt  # the repair suffix was appended
    assert "could not be used" in stub.calls[1].prompt
    assert budgets.calls == 2


def test_run_keyed_exhausts_and_records_null(tmp_path: Path, journal, budgets) -> None:
    stub = StubRunner({"t": lambda call: {"rules": []}}, fail_times=99)
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    payload, findings = run_keyed(stub, call, journal=journal, budgets=budgets)
    assert payload is None
    assert len(stub.calls) == 3  # 1 + 2 repairs
    assert any(f.code == "E_RETRY_EXHAUSTED" for f in findings)
    # the exhausted call is recorded: a resume must not re-spend it
    payload2, findings2 = run_keyed(stub, call, journal=journal, budgets=budgets)
    assert payload2 is None and len(stub.calls) == 3


def test_run_keyed_silent_runner_raises_and_journals_nothing(tmp_path: Path, journal, budgets) -> None:
    """A runner that never reaches its model (429, outage) is NOT the model
    exhausting its repairs: no null is journaled, the budgets halt so siblings
    stop before spawning, and a healthy resume re-runs the very same call."""
    down = RunnerResult(1, "", "429 rate_limit_error: session usage limit", 0.0)
    stub = StubRunner({"t": lambda call: down})
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    with pytest.raises(RunnerUnavailable) as caught:
        run_keyed(stub, call, journal=journal, budgets=budgets)
    assert "429" in str(caught.value) and caught.value.label == call.label
    assert len(stub.calls) == 3  # 1 + 2 silent retries
    assert all(c.prompt == call.prompt for c in stub.calls)  # no repair suffix: a prompt cannot fix an outage
    key = call.call_hash(stub.name, stub.default_model)
    assert not journal.completed(key)  # not a null — a resume must re-run it
    assert budgets.halted and not budgets.can_spawn()

    # every later call in this run stops before spawning
    other = make_call(tmp_path, template="t", inputs={"shard": "other"}, schema_model=ExtractorResult)
    with pytest.raises(RunnerUnavailable):
        run_keyed(stub, other, journal=journal, budgets=budgets)
    assert len(stub.calls) == 3

    # the resume: same key, healthy runner, fresh budgets — the call simply runs
    healthy = StubRunner({"t": lambda call: {"rules": []}})
    payload, findings = run_keyed(healthy, call, journal=journal, budgets=Budgets(BudgetsConfig()))
    assert isinstance(payload, ExtractorResult) and not findings
    assert journal.completed(key)


def test_run_keyed_silence_after_a_junk_reply_is_not_exhaustion(tmp_path: Path, journal, budgets) -> None:
    """One junk reply, then the runner goes dark: the model never got its full
    repair budget, so the call must not be recorded as exhausted."""
    outcomes = iter(
        [RunnerResult(0, "this is not json", "", 0.0)]
        + [RunnerResult(124, "", "timed out", 600.0, timed_out=True)] * 5
    )
    stub = StubRunner({"t": lambda call: next(outcomes)})
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    with pytest.raises(RunnerUnavailable) as caught:
        run_keyed(stub, call, journal=journal, budgets=budgets)
    assert "timed out" in str(caught.value)
    assert len(stub.calls) == 4  # 1 reply + 3 silent
    assert not journal.completed(call.call_hash(stub.name, stub.default_model))


def test_run_keyed_repair_prompt_includes_findings(tmp_path: Path, journal, budgets) -> None:
    stub = StubRunner({"t": lambda call: {"rules": "not-a-list"}}, fail_times=0)
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    payload, findings = run_keyed(stub, call, journal=journal, budgets=budgets, retries=1)
    assert payload is None
    assert any(f.code == "E_SCHEMA" for f in findings)
    assert len(stub.calls) == 2  # 1 + 1 repair
    assert stub.calls[0].prompt == call.prompt  # first attempt is the plain prompt
    assert "rules" in stub.calls[1].prompt  # the repair names the offending field
