"""The runner contract: one headless AI-CLI call, hashed for resume.

Every agentic step is a RunnerCall: a prompt (the only channel — no follow-up
turns), the deterministic inputs it was built from, and the pydantic schema the
reply must satisfy. The call hash covers template, inputs, prompt text, runner,
model and schema, so a resume replays exactly the calls that already completed.
"""

from __future__ import annotations

import os
import subprocess
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from derive_spec_v2.textio import canonical_json, sha256_text

# Tools a read-only call denies: writing anything, running shell commands, or
# reaching the network. Reading (Read/Grep/Glob) stays available.
READ_ONLY_DENY = "Write,Edit,MultiEdit,NotebookEdit,Bash,TodoWrite,WebFetch,WebSearch"
# The only tools a read-only claude call is offered (``--tools``, D8).
READ_ONLY_TOOLS = "Read,Grep,Glob"


@dataclass(frozen=True)
class RunnerCall:
    template: str  # prompt template name — part of the hash
    prompt: str  # fully rendered prompt (the only channel to the model)
    inputs: dict[str, Any]  # canonical-JSON hash inputs (shard files, rule ids, ...)
    cwd: Path
    schema_model: type[BaseModel] | None = None
    read_only: bool = True
    label: str = ""  # journal/phase label, e.g. "extract:billing"
    phase: str = ""  # extract | group | propose
    model: str | None = None
    timeout_s: int = 600
    max_turns: int | None = None

    def call_hash(self, runner_name: str, runner_default_model: str | None = None) -> str:
        parts = {
            "template": self.template,
            "runner": runner_name,
            "model": self.model or runner_default_model,
            "schema": self.schema_model.__name__ if self.schema_model is not None else None,
            "inputs": self.inputs,
            "prompt_sha": sha256_text(self.prompt),
        }
        return sha256_text(canonical_json(parts))

    def with_prompt(self, prompt: str) -> RunnerCall:
        """A repair attempt: same key, extended prompt."""
        return replace(self, prompt=prompt)


@dataclass(frozen=True)
class RunnerResult:
    exit_code: int
    stdout: str
    stderr: str
    duration_s: float
    cost_usd: float | None = None
    timed_out: bool = False
    start_failed: bool = False  # the process never started (OSError): stderr names why

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out and not self.start_failed


class RunnerUnavailable(RuntimeError):
    """The runner could not reach its model: every attempt came back silent
    (non-zero exit or timeout without a valid reply, or an error envelope — a
    rate limit, an outage, missing credits). Raised INSTEAD of journaling a null
    payload: the model never had its chance, so a resume must re-run the call
    once the runner is healthy again.

    ``code`` is the finding the CLI records for the stop (exit 2 either way):
    ``E_RUNNER_UNAVAILABLE`` for an outage, ``E_RUNNER_TIMEOUT`` when every
    silent attempt timed out (raise ``runner.timeout_s`` and resume),
    ``E_RUNNER_FAILED`` when the runner process could not start at all."""

    def __init__(self, label: str, detail: str, *, code: str = "E_RUNNER_UNAVAILABLE") -> None:
        super().__init__(f"{label}: {detail}" if label else detail)
        self.label = label
        self.detail = detail
        self.code = code


class Runner(ABC):
    """One AI coding CLI, wrapped as a headless one-shot runner."""

    name: str = "runner"

    def __init__(
        self,
        *,
        env: dict[str, str] | None = None,
        default_model: str | None = None,
        extra_args: list[str] | None = None,
    ) -> None:
        self.env = dict(env or {})
        self.default_model = default_model
        self.extra_args = list(extra_args or [])

    def build(self, call: RunnerCall) -> tuple[list[str], str | None]:
        """(argv, stdin text or None). No shell=True anywhere.

        Adapters place ``extra_args`` themselves inside ``command()``.
        """
        return self.command(call), self.stdin_payload(call)

    def command(self, call: RunnerCall) -> list[str]:
        raise NotImplementedError

    def stdin_payload(self, call: RunnerCall) -> str | None:  # pragma: no cover - default
        return None

    @abstractmethod
    def reply_text(self, result: RunnerResult) -> str:
        """The model's reply text, extracted from the CLI's output."""

    def extract_cost(self, stdout: str) -> float | None:  # pragma: no cover - default
        return None

    def error_text(self, result: RunnerResult) -> str:
        """Why a silent attempt failed, for findings. Adapters whose CLI carries
        the API error inside its output envelope override this."""
        text = result.stderr.strip() or result.stdout.strip()
        return text[:300] if text else "no reply"

    def run(self, call: RunnerCall) -> RunnerResult:
        argv, stdin_text = self.build(call)
        started = time.monotonic()
        env = os.environ | self.env
        try:
            proc = subprocess.run(
                argv,
                input=stdin_text,
                capture_output=True,
                text=True,
                cwd=call.cwd,
                timeout=call.timeout_s,
                env=env,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            out = exc.stdout if isinstance(exc.stdout, str) else ""
            return RunnerResult(124, out, "timed out", call.timeout_s, timed_out=True)
        except OSError as exc:
            # missing or non-executable binary, or an argv past the OS limit (the
            # prompt rides in argv for some adapters): no process, no reply
            return RunnerResult(127, "", str(exc), 0.0, start_failed=True)
        return RunnerResult(
            exit_code=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
            duration_s=round(time.monotonic() - started, 3),
            cost_usd=self.extract_cost(proc.stdout),
        )
