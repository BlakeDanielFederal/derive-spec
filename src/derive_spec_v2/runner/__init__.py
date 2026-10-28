"""Runner construction and ``run_keyed`` — the pipeline's ONLY call entry.

``run_keyed`` gives every agentic step its resume semantics: a journal hit
replays the payload without spawning; a miss runs the call with up to two
repair attempts (schema findings fed back); the final payload — or None, for a
call that exhausted its retries — is journaled so a resume never re-spends it.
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
from derive_spec_v2.runner.base import Runner, RunnerCall, RunnerResult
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
    """Run one keyed call with journal replay and bounded repair."""
    key = call.call_hash(runner.name, runner.default_model)
    if journal.completed(key):
        replayed, findings = validate_payload(journal.lookup(key), call.schema_model, element=call.label)
        return replayed, findings

    journal.append_call(key, phase=call.phase, label=call.label, template=call.template, runner=runner.name)

    prompt = call.prompt
    attempts = 0
    payload: BaseModel | dict[str, Any] | None = None
    all_findings: list[Finding] = []
    cost_usd_total = 0.0
    duration_total = 0.0
    for _attempt in range(1 + max(0, retries)):
        attempts += 1
        result = runner.run(call.with_prompt(prompt))
        budgets.tick(calls=1, cost_usd=result.cost_usd)
        cost_usd_total += result.cost_usd or 0.0
        duration_total += result.duration_s
        if not result.ok:
            detail = f"{runner.name} exit {result.exit_code}"
            if result.timed_out:
                detail += " (timed out)"
            all_findings.append(
                error("E_RUNNER_FAILED", detail + f"; stderr: {result.stderr[:300]}", element=call.label)
            )
        text = runner.reply_text(result)
        candidate, findings = parse_reply(text, call.schema_model, element=call.label)
        all_findings.extend(findings)
        if candidate is not None:
            payload = candidate
            break
        if _attempt < retries:  # a repair attempt is left
            prompt = (
                call.prompt
                + "\n\n---\n\n"
                + render("repair_schema.md", findings=render_findings(all_findings[-4:]))
            )
    ok = payload is not None
    if not ok:
        all_findings.append(
            error("E_RETRY_EXHAUSTED", f"no valid reply after {attempts} attempt(s)", element=call.label)
        )
    journal.append_result(
        key,
        _journaled(payload),
        ok=ok,
        attempts=attempts,
        cost_usd=round(cost_usd_total, 4),
        duration_s=round(duration_total, 1),
    )
    return payload, all_findings


__all__ = [
    "CUSTOM_ENV_VAR",
    "Runner",
    "RunnerCall",
    "RunnerResult",
    "get_runner",
    "run_keyed",
]
