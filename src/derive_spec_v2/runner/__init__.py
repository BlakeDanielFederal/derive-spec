"""Runner construction and ``run_keyed`` — the pipeline's ONLY call entry.

``run_keyed`` gives every agentic step its resume semantics: a journal hit
replays the payload without spawning; a miss runs the call with up to two
repair attempts (schema findings fed back); the final payload — or None, for a
call that exhausted its retries — is journaled so a resume never re-spends it.

A null is only ever the MODEL's failure. When the RUNNER never reaches the
model (every attempt silent: rate limit, outage, credits), nothing is journaled
and ``RunnerUnavailable`` stops the run resumable instead.
"""

from __future__ import annotations

import os
import shlex
from typing import Any, Protocol

from pydantic import BaseModel

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import RunnerConfig
from derive_spec_v2.findings import Finding, error, render_findings
from derive_spec_v2.prompts import render
from derive_spec_v2.runner.base import Runner, RunnerCall, RunnerResult, RunnerUnavailable
from derive_spec_v2.runner.claude import ClaudeRunner
from derive_spec_v2.runner.codex import CodexRunner
from derive_spec_v2.runner.copilot import CopilotRunner
from derive_spec_v2.runner.custom import CustomRunner
from derive_spec_v2.runner.gemini import GeminiRunner
from derive_spec_v2.runner.parse import parse_reply, validate_payload

CUSTOM_ENV_VAR = "DS2_RUNNER_CMD"

_ADAPTERS: dict[str, type[Runner]] = {
    "claude": ClaudeRunner,
    "copilot": CopilotRunner,
    "codex": CodexRunner,
    "gemini": GeminiRunner,
}


def get_runner(config: RunnerConfig) -> Runner:
    """Build the configured runner; DS2_RUNNER_CMD overrides a custom prefix."""
    if config.type == "custom":
        env_command = os.environ.get(CUSTOM_ENV_VAR)
        prefix = shlex.split(env_command) if env_command else list(config.command)
        if not prefix:
            raise ValueError("custom runner needs a command (runner.command or DS2_RUNNER_CMD)")
        return CustomRunner(prefix, env=config.env, default_model=config.model, extra_args=config.extra_args)
    adapter = _ADAPTERS[config.type]
    return adapter(env=config.env, default_model=config.model, extra_args=config.extra_args)


class _JournalLike(Protocol):
    def completed(self, key: str) -> bool: ...

    def lookup(self, key: str) -> Any: ...

    def append_call(self, key: str, **meta: Any) -> None: ...

    def append_result(self, key: str, payload: Any, **meta: Any) -> None: ...


def _journaled(payload: BaseModel | dict[str, Any] | None) -> Any:
    """The JSON-ready form stored in (and replayed from) the journal."""
    if isinstance(payload, BaseModel):
        return payload.model_dump(mode="json", by_alias=True)
    return payload


def run_keyed(
    runner: Runner,
    call: RunnerCall,
    *,
    journal: _JournalLike,
    budgets: Budgets,
    retries: int = 2,
) -> tuple[BaseModel | dict[str, Any] | None, list[Finding]]:
    """Run one keyed call with journal replay and bounded repair.

    Two kinds of failed attempt, kept apart on purpose:

    - a REPLY that fails the schema is the model's problem: it gets a repair
      prompt, and after ``1 + retries`` such replies the call is journaled as
      exhausted (``null`` — a coverage gap a resume never re-spends);
    - a SILENT attempt (non-zero exit, timeout, error envelope, empty reply) is
      the runner's problem: it is retried with the SAME prompt (a repair suffix
      cannot fix an outage), and if the model never gets its full repair budget
      nothing is journaled — ``RunnerUnavailable`` halts the budgets so the run
      stops resumable instead of poisoning the journal with nulls.
    """
    key = call.call_hash(runner.name, runner.default_model)
    if journal.completed(key):
        replayed, findings = validate_payload(journal.lookup(key), call.schema_model, element=call.label)
        return replayed, findings

    journal.append_call(key, phase=call.phase, label=call.label, template=call.template, runner=runner.name)

    max_attempts = 1 + max(0, retries)
    prompt = call.prompt
    replies = 0  # attempts the model answered (well or badly)
    silent = 0  # attempts the runner never delivered
    payload: BaseModel | dict[str, Any] | None = None
    all_findings: list[Finding] = []
    cost_usd_total = 0.0
    duration_total = 0.0
    last_silence = "no reply"
    while replies < max_attempts and silent < max_attempts:
        halted = budgets.halted
        if halted:
            raise RunnerUnavailable(call.label, halted)
        result = runner.run(call.with_prompt(prompt))
        budgets.tick(calls=1, cost_usd=result.cost_usd)
        cost_usd_total += result.cost_usd or 0.0
        duration_total += result.duration_s
        text = runner.reply_text(result).strip()
        detail = f"{runner.name} exit {result.exit_code}"
        if result.timed_out:
            detail += " (timed out)"
        detail += f": {runner.error_text(result)}"
        if not result.ok or not text:
            all_findings.append(error("E_RUNNER_FAILED", detail, element=call.label))
        if not text:
            silent += 1
            last_silence = detail
            continue
        replies += 1
        candidate, findings = parse_reply(text, call.schema_model, element=call.label)
        all_findings.extend(findings)
        if candidate is not None:
            payload = candidate
            break
        if replies < max_attempts:  # a repair attempt is left
            prompt = (
                call.prompt
                + "\n\n---\n\n"
                + render("repair_schema.md", findings=render_findings(all_findings[-4:]))
            )

    if payload is None and replies < max_attempts:
        # the runner ran out, not the model: leave the call un-journaled so a
        # resume re-runs it, and stop every sibling before it spawns
        budgets.halt(last_silence)
        raise RunnerUnavailable(call.label, last_silence)

    ok = payload is not None
    if not ok:
        all_findings.append(
            error("E_RETRY_EXHAUSTED", f"no valid reply after {replies} attempt(s)", element=call.label)
        )
    journal.append_result(
        key,
        _journaled(payload),
        ok=ok,
        attempts=replies + silent,
        cost_usd=round(cost_usd_total, 4),
        duration_s=round(duration_total, 1),
    )
    return payload, all_findings


__all__ = [
    "CUSTOM_ENV_VAR",
    "Runner",
    "RunnerCall",
    "RunnerResult",
    "RunnerUnavailable",
    "get_runner",
    "run_keyed",
]
