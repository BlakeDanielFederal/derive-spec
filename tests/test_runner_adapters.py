"""Adapter argv construction, reply parsing, get_runner, and run_keyed resume/repair."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import StubRunner, make_call

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import BudgetsConfig, RunnerConfig
from derive_spec_v2.models.grouping import BootstrapSelection, GroupingsChunk
from derive_spec_v2.models.rules import ConsolidateGroups, DataObjectsResult, ExtractorResult, RefereeBatch
from derive_spec_v2.runner import get_runner, run_keyed
from derive_spec_v2.runner.base import READ_ONLY_DENY, RunnerResult, RunnerUnavailable
from derive_spec_v2.runner.claude import ClaudeRunner
from derive_spec_v2.runner.codex import CodexRunner
from derive_spec_v2.runner.copilot import CopilotRunner
from derive_spec_v2.runner.custom import CustomRunner
from derive_spec_v2.runner.gemini import GeminiRunner
from derive_spec_v2.runner.parse import validate_payload
from derive_spec_v2.state import Journal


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
    # this invocation journaled it: the replay is not a second call of the run
    assert budgets.calls == 1 and budgets.run_calls == 1


def test_a_replay_counts_in_the_run_totals_never_against_a_budget(tmp_path: Path) -> None:
    def costly(call):  # noqa: ANN001, ANN202 - one repair, then a reply, at $0.5 each
        return RunnerResult(0, "nope" if len(stub.calls) == 1 else '{"rules": []}', "", 0.0, cost_usd=0.5)

    stub = StubRunner({"t": costly})
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    run_keyed(stub, call, journal=Journal(tmp_path / "j.jsonl"), budgets=Budgets(BudgetsConfig()))
    assert len(stub.calls) == 2

    resumed = Journal(tmp_path / "j.jsonl")  # a later invocation
    budgets = Budgets(BudgetsConfig(max_calls=1))
    for _ in range(2):  # the same key replayed twice counts once
        payload, _ = run_keyed(stub, call, journal=resumed, budgets=budgets)
        assert isinstance(payload, ExtractorResult)
    assert len(stub.calls) == 2  # nothing spawned
    assert (budgets.calls, budgets.cost_usd) == (0, 0.0) and budgets.can_spawn(1)
    assert (budgets.replayed_calls, budgets.run_calls, budgets.run_cost_usd) == (2, 2, 1.0)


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


# -- result shapes require their main field (D5) ------------------------------

_RULE = {
    "name": "Tax",
    "category": "Calculation",
    "priority": "P1",
    "source": "a.py:1-2",
    "plainEnglish": ".",
    "given": "g",
    "when": "w",
    "then": "t",
    "confidence": "High",
}

# (result model, its main field, a payload as journaled before the change: every field present)
_RESULT_SHAPES = [
    (ExtractorResult, "rules", {"rules": [], "coveredAreas": [], "injectionSuspects": []}),
    (RefereeBatch, "verdicts", {"verdicts": []}),
    (DataObjectsResult, "dataObjects", {"dataObjects": []}),
    (ConsolidateGroups, "groups", {"groups": []}),
    (BootstrapSelection, "ruleIds", {"ruleIds": [], "rationale": ""}),
    (GroupingsChunk, "groups", {"groups": []}),
]


@pytest.mark.parametrize(("model", "field", "journaled"), _RESULT_SHAPES)
def test_every_result_shape_requires_its_main_field(model, field, journaled) -> None:  # type: ignore[no-untyped-def]
    payload, findings = validate_payload({"notes": "an unknown key is ignored"}, model, element="x")
    assert payload is None and [f.code for f in findings] == ["E_SCHEMA"]
    assert field in findings[0].message
    # unknown top-level keys stay ignored
    accepted, findings = validate_payload({**journaled, "notes": "harmless"}, model)
    assert isinstance(accepted, model) and not findings


@pytest.mark.parametrize(("model", "field", "journaled"), _RESULT_SHAPES)
def test_a_payload_journaled_before_required_fields_replays_with_no_call(  # type: ignore[no-untyped-def]
    tmp_path: Path, model, field, journaled
) -> None:
    stub = StubRunner()
    call = make_call(tmp_path, template="t", schema_model=model)
    journal = Journal(tmp_path / "journal.jsonl")
    journal.append_result(call.call_hash(stub.name, stub.default_model), journaled, ok=True)
    payload, findings = run_keyed(
        stub, call, journal=Journal(tmp_path / "journal.jsonl"), budgets=Budgets(BudgetsConfig())
    )
    assert isinstance(payload, model) and not findings
    assert stub.calls == []


_WRAPPED = json.dumps({"result": {"rules": [_RULE]}})
_CODEX_EVENTS = "\n".join(
    [
        json.dumps(
            {
                "type": "item.completed",
                "item": {"type": "agent_message", "text": json.dumps({"rules": [_RULE]})},
            }
        ),
        json.dumps({"type": "turn.completed", "usage": {"input_tokens": 10}}),
    ]
)


@pytest.mark.parametrize(
    ("model", "reply", "valid"),
    [
        (ExtractorResult, _WRAPPED, {"rules": [_RULE]}),
        (ExtractorResult, _CODEX_EVENTS, {"rules": [_RULE]}),
        (
            RefereeBatch,
            json.dumps({"verdict": [{"ruleRef": "a.py:1-2 | Tax", "verdict": "confirmed", "reason": "ok"}]}),
            {"verdicts": [{"ruleRef": "a.py:1-2 | Tax", "verdict": "confirmed", "reason": "ok"}]},
        ),
    ],
    ids=["wrapped", "codex-turn-completed", "misspelled-verdict-key"],
)
def test_a_reply_without_the_main_field_gets_a_repair(  # type: ignore[no-untyped-def]
    tmp_path: Path, journal, budgets, model, reply, valid
) -> None:
    replies = iter([reply, json.dumps(valid)])
    stub = StubRunner({"t": lambda call: next(replies)})
    call = make_call(tmp_path, template="t", schema_model=model)
    payload, findings = run_keyed(stub, call, journal=journal, budgets=budgets)
    assert "E_SCHEMA" in {f.code for f in findings}
    assert len(stub.calls) == 2 and "could not be used" in stub.calls[1].prompt
    assert isinstance(payload, model) and payload.model_dump(exclude_defaults=True) == valid


def test_a_misspelled_referee_key_on_every_attempt_is_exhausted(tmp_path: Path, journal, budgets) -> None:
    typo = json.dumps({"verdict": [{"ruleRef": "a.py:1-2 | Tax", "verdict": "confirmed", "reason": "ok"}]})
    stub = StubRunner({"t": lambda call: typo})
    call = make_call(tmp_path, template="t", schema_model=RefereeBatch)
    payload, findings = run_keyed(stub, call, journal=journal, budgets=budgets)
    assert payload is None and len(stub.calls) == 3
    assert "E_RETRY_EXHAUSTED" in {f.code for f in findings}
    key = call.call_hash(stub.name, stub.default_model)
    assert journal.completed(key) and journal.lookup(key) is None


# -- a failed exit is not a model answer (D7) ---------------------------------


def test_a_nonzero_exit_whose_text_does_not_validate_is_silent(tmp_path: Path, journal, budgets) -> None:
    down = RunnerResult(1, "Error: 429 Too Many Requests (session usage limit)", "", 0.0)
    stub = StubRunner({"t": lambda call: down})
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    with pytest.raises(RunnerUnavailable) as caught:
        run_keyed(stub, call, journal=journal, budgets=budgets)
    assert caught.value.code == "E_RUNNER_UNAVAILABLE" and "429" in caught.value.detail
    assert len(stub.calls) == 3 and all(c.prompt == call.prompt for c in stub.calls)  # never a repair
    assert not journal.completed(call.call_hash(stub.name, stub.default_model))
    assert budgets.halted


def test_a_nonzero_exit_whose_text_validates_is_a_reply(tmp_path: Path, journal, budgets) -> None:
    answered = RunnerResult(1, json.dumps({"rules": [], "coveredAreas": ["a.py"]}), "warning: exit 1", 0.0)
    stub = StubRunner({"t": lambda call: answered})
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    payload, _ = run_keyed(stub, call, journal=journal, budgets=budgets)
    assert isinstance(payload, ExtractorResult) and payload.coveredAreas == ["a.py"]
    assert len(stub.calls) == 1 and journal.completed(call.call_hash(stub.name, stub.default_model))


# -- timeouts are reported as timeouts (D7) -----------------------------------


def test_a_call_that_always_times_out_halts_as_a_timeout(tmp_path: Path, journal, budgets) -> None:
    slow = RunnerResult(124, "", "timed out", 45.0, timed_out=True)
    stub = StubRunner({"t": lambda call: slow})
    call = make_call(
        tmp_path, template="t", schema_model=ExtractorResult, label="extract:billing:1", timeout_s=45
    )
    with pytest.raises(RunnerUnavailable) as caught:
        run_keyed(stub, call, journal=journal, budgets=budgets)
    assert caught.value.code == "E_RUNNER_TIMEOUT" and caught.value.label == "extract:billing:1"
    assert "extract:billing:1" in caught.value.detail and "runner.timeout_s 45" in caught.value.detail
    assert len(stub.calls) == 3 and not journal.completed(call.call_hash(stub.name, stub.default_model))
    assert budgets.halted and not budgets.can_spawn()

    # a sibling that sees the halt reports the same stop: the timed-out call, as a timeout
    other = make_call(tmp_path, template="t", inputs={"shard": "other"}, label="extract:payroll:1")
    with pytest.raises(RunnerUnavailable) as sibling:
        run_keyed(stub, other, journal=journal, budgets=budgets)
    assert sibling.value.code == "E_RUNNER_TIMEOUT" and sibling.value.label == "extract:billing:1"
    assert len(stub.calls) == 3


def test_an_outage_mixed_with_timeouts_is_an_outage(tmp_path: Path, journal, budgets) -> None:
    outcomes = iter(
        [
            RunnerResult(124, "", "timed out", 600.0, timed_out=True),
            RunnerResult(1, "", "429 rate limit", 0.0),
        ]
        * 2
    )
    stub = StubRunner({"t": lambda call: next(outcomes)})
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    with pytest.raises(RunnerUnavailable) as caught:
        run_keyed(stub, call, journal=journal, budgets=budgets)
    assert caught.value.code == "E_RUNNER_UNAVAILABLE"


# -- a runner that cannot start is a setup error (D7) -------------------------

TWO_MB = "x" * 2_000_000


def test_an_oversized_argv_is_a_start_failure_not_a_traceback(tmp_path: Path) -> None:
    runner = CustomRunner(["true", "{prompt}"])
    result = runner.run(make_call(tmp_path, prompt=TWO_MB))
    assert result.start_failed and not result.ok
    assert "Argument list too long" in result.stderr


def test_a_permission_error_is_a_start_failure(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    def refuse(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        raise PermissionError(13, "Permission denied", "my-agent")

    monkeypatch.setattr("derive_spec_v2.runner.base.subprocess.run", refuse)
    result = CustomRunner(["my-agent"]).run(make_call(tmp_path))
    assert result.start_failed and "Permission denied" in result.stderr


def test_run_keyed_stops_on_a_start_failure_without_journaling(tmp_path: Path, journal, budgets) -> None:
    runner = CustomRunner(["true", "{prompt}"])
    call = make_call(tmp_path, prompt=TWO_MB, schema_model=ExtractorResult)
    with pytest.raises(RunnerUnavailable) as caught:
        run_keyed(runner, call, journal=journal, budgets=budgets)
    assert caught.value.code == "E_RUNNER_FAILED"
    assert "Argument list too long" in caught.value.detail
    assert not journal.completed(call.call_hash(runner.name, runner.default_model))
    assert budgets.halted and not budgets.can_spawn()


# -- the claude runner reads only (D8) ----------------------------------------


def test_a_read_only_claude_call_is_isolated(tmp_path: Path) -> None:
    argv, _ = ClaudeRunner().build(make_call(tmp_path, read_only=True))
    assert argv[argv.index("--tools") + 1] == "Read,Grep,Glob"
    assert "--safe-mode" in argv and "--strict-mcp-config" in argv
    assert argv[argv.index("--disallowedTools") + 1] == READ_ONLY_DENY  # kept as a second guard
    assert "--bare" not in argv  # it would skip the keychain login real runs use


def test_a_writing_claude_call_gets_no_read_only_flags(tmp_path: Path) -> None:
    argv, _ = ClaudeRunner().build(make_call(tmp_path, read_only=False))
    assert not {"--tools", "--safe-mode", "--strict-mcp-config", "--disallowedTools"} & set(argv)


# -- every validated reply is journaled ---------------------------------------


def test_a_reply_with_a_lone_surrogate_is_journaled_and_replays(tmp_path: Path, budgets) -> None:
    rule = {**_RULE, "name": "Emoji cut \\ud83d"}  # the JSON escape, as a model emits it
    reply = json.dumps({"rules": [rule]}).replace("\\\\ud83d", "\\ud83d")
    stub = StubRunner({"t": lambda call: reply})
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    payload, _ = run_keyed(stub, call, journal=Journal(tmp_path / "journal.jsonl"), budgets=budgets)
    # scrubbed at parse time: every later writer (checkpoint, cards) can encode it
    assert isinstance(payload, ExtractorResult) and payload.rules[0].name == "Emoji cut \ufffd"
    payload.model_dump_json().encode("utf-8")

    # the resume: a fresh journal read from disk replays it with no new runner call
    replayed, _ = run_keyed(stub, call, journal=Journal(tmp_path / "journal.jsonl"), budgets=budgets)
    assert isinstance(replayed, ExtractorResult) and replayed.rules[0].name == "Emoji cut \ufffd"
    assert len(stub.calls) == 1


# ---------------------------------------------------------------------------
# trim-redundant-extraction-checks (D5, D9): repair reasons and replays by template


def test_repairs_are_journaled_with_their_schema_errors(tmp_path: Path, budgets) -> None:  # noqa: ANN001
    import json

    def flaky(call):  # noqa: ANN001, ANN202 - a card with two citations in `source`, then a clean reply
        if len(stub.calls) == 1:
            return {
                "rules": [
                    {
                        "name": "r",
                        "category": "Policy",
                        "priority": "P1",
                        "plainEnglish": "p",
                        "given": "g",
                        "when": "w",
                        "then": "t",
                        "confidence": "High",
                        "source": "the login module",
                    }
                ]
            }
        return {"rules": []}

    stub = StubRunner({"t": flaky})
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    journal_path = tmp_path / "j.jsonl"
    run_keyed(stub, call, journal=Journal(journal_path), budgets=budgets)
    result = next(json.loads(ln) for ln in journal_path.read_text().splitlines() if '"type": "result"' in ln)
    assert result["attempts"] == 2
    assert len(result["repairs"]) == 1 and result["repairs"][0]["attempt"] == 1
    assert result["repairs"][0]["errors"] and result["repairs"][0]["errors"][0].startswith("rules/0/source:")
    # a clean call records an empty list
    clean = StubRunner({"u": lambda call: {"rules": []}})
    run_keyed(
        clean,
        make_call(tmp_path, template="u", schema_model=ExtractorResult),
        journal=Journal(journal_path),
        budgets=budgets,
    )
    results = [json.loads(ln) for ln in journal_path.read_text().splitlines() if '"type": "result"' in ln]
    assert results[-1]["repairs"] == []
    by_template = Journal(journal_path).by_template()
    assert by_template["t"] == {
        "calls": 1,
        "repaired": 1,
        "costUsd": 0.0,
        "topErrors": ["rules/0/source"],
        "phase": "extract",
    }
    assert by_template["u"] == {
        "calls": 1,
        "repaired": 0,
        "costUsd": 0.0,
        "topErrors": [],
        "phase": "extract",
    }


def test_old_result_records_read_as_unrepaired(tmp_path: Path) -> None:
    import json

    path = tmp_path / "j.jsonl"
    path.write_text(
        json.dumps({"type": "call", "key": "k", "template": "extract_lens", "phase": "extract"})
        + "\n"
        + json.dumps(
            {
                "type": "result",
                "key": "k",
                "payload": {"rules": []},
                "ok": True,
                "attempts": 2,
                "cost_usd": 0.3,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    journal = Journal(path)
    assert journal.completed("k")
    assert journal.by_template() == {
        "extract_lens": {"calls": 1, "repaired": 0, "costUsd": 0.3, "topErrors": [], "phase": "extract"}
    }


def test_replays_are_counted_per_template(tmp_path: Path) -> None:
    stub = StubRunner({"t": lambda call: {"rules": []}})
    call = make_call(tmp_path, template="t", schema_model=ExtractorResult)
    run_keyed(stub, call, journal=Journal(tmp_path / "j.jsonl"), budgets=Budgets(BudgetsConfig()))
    budgets = Budgets(BudgetsConfig())
    run_keyed(stub, call, journal=Journal(tmp_path / "j.jsonl"), budgets=budgets)
    assert budgets.replayed_by_template == {"t": 1}


def test_coerced_cards_cost_no_repair(tmp_path: Path, budgets) -> None:  # noqa: ANN001
    # trim-redundant-extraction-checks (D6): two citations in `source` and a Medium card with no
    # smeQuestion used to fail validation and re-spend the whole extractor call
    import json

    reply = {
        "rules": [
            {
                "name": "two cites",
                "category": "Policy",
                "priority": "P1",
                "plainEnglish": "p",
                "given": "g",
                "when": "w",
                "then": "t",
                "confidence": "High",
                "source": "a.py:1-2, b.py:3-4",
            },
            {
                "name": "unsure",
                "category": "Validation",
                "priority": "P2",
                "plainEnglish": "p",
                "given": "g",
                "when": "w",
                "then": "t",
                "confidence": "Medium",
                "source": "c.py:5-6",
            },
        ]
    }
    stub = StubRunner({"t": lambda call: reply})
    journal_path = tmp_path / "j.jsonl"
    payload, findings = run_keyed(
        stub,
        make_call(tmp_path, template="t", schema_model=ExtractorResult),
        journal=Journal(journal_path),
        budgets=budgets,
    )
    assert isinstance(payload, ExtractorResult) and not findings and len(stub.calls) == 1
    assert payload.rules[0].source == "a.py:1-2" and payload.rules[0].alsoCited == ["b.py:3-4"]
    assert payload.rules[1].smeQuestion.startswith("Confirm 'unsure'")
    result = next(json.loads(ln) for ln in journal_path.read_text().splitlines() if '"type": "result"' in ln)
    assert result["attempts"] == 1 and result["repairs"] == []


def test_status_cost_by_template_sums_and_counts_repairs(tmp_path: Path) -> None:
    # trim-redundant-extraction-checks (D9): the status payload's costByTemplate scenario
    import json

    from derive_spec_v2.cli import _cost_by_template
    from derive_spec_v2.models.state import InvocationRecord, RunStateDoc

    path = tmp_path / "j.jsonl"
    rows = [
        {"type": "call", "key": "a", "template": "p0_fidelity", "phase": "extract", "label": "p0:A:j2"},
        {
            "type": "result",
            "key": "a",
            "payload": {},
            "ok": True,
            "attempts": 1,
            "cost_usd": 0.18,
            "repairs": [],
        },
        {"type": "call", "key": "b", "template": "p0_fidelity", "phase": "extract", "label": "p0:B:j2"},
        {
            "type": "result",
            "key": "b",
            "payload": {},
            "ok": True,
            "attempts": 2,
            "cost_usd": 0.20,
            "repairs": [{"attempt": 1, "errors": ["reason: field required"]}],
        },
    ]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    state = RunStateDoc(runId="r", created="t", system="s", source="/s", outputDir="/o")
    state.invocations.append(
        InvocationRecord(command="extract", at="t", calls=2, replayed={"p0_fidelity": 1})
    )
    entry = _cost_by_template(Journal(path).by_template(), state)["p0_fidelity"]
    assert entry == {
        "calls": 2,
        "replayed": 1,
        "repaired": 1,
        "costUsd": 0.38,
        "topErrors": ["reason"],
        "phase": "extract",
    }
