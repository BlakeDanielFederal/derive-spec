"""Shared fixtures: StubRunner, budgets, journal helpers, sample rule cards."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import BudgetsConfig, RunnerConfig
from derive_spec_v2.models.rules import RuleCard
from derive_spec_v2.runner.base import Runner, RunnerCall, RunnerResult
from derive_spec_v2.state import Journal


class StubRunner(Runner):
    """Scripted runner: handlers keyed by template name; counts every call."""

    name = "stub"

    def __init__(
        self,
        scripts: dict[str, Callable[[RunnerCall], object]] | None = None,
        *,
        fail_times: int = 0,
    ) -> None:
        super().__init__()
        self.scripts = dict(scripts or {})
        self.fail_times = fail_times  # first N replies are junk, to exercise repair
        self.replies_given = 0
        self.calls: list[RunnerCall] = []

    def build(self, call: RunnerCall) -> tuple[list[str], str | None]:
        return ["echo", "stub"], None

    def run(self, call: RunnerCall) -> RunnerResult:
        self.calls.append(call)
        self.replies_given += 1
        if self.replies_given <= self.fail_times:
            return RunnerResult(0, "this is not json at all", "", 0.0)
        handler = self.scripts.get(call.template)
        reply = handler(call) if handler else {}
        if isinstance(reply, RunnerResult):
            return reply  # a scripted infrastructure outcome: exit code, stderr, error envelope
        stdout = reply if isinstance(reply, str) else json.dumps(reply)
        return RunnerResult(0, stdout, "", 0.0)

    def reply_text(self, result: RunnerResult) -> str:
        return result.stdout


@pytest.fixture
def journal(tmp_path: Path) -> Journal:
    return Journal(tmp_path / "journal.jsonl")


@pytest.fixture
def budgets() -> Budgets:
    return Budgets(BudgetsConfig())


@pytest.fixture
def runner_config() -> RunnerConfig:
    return RunnerConfig(type="custom", command=["cat"])


def make_call(tmp_path: Path, **overrides: Any) -> RunnerCall:
    base: dict[str, Any] = dict(
        template="t",
        prompt="Reply with {}",
        inputs={"shard": "demo"},
        cwd=tmp_path,
        schema_model=None,
        read_only=True,
        label="extract:demo",
        phase="extract",
    )
    base.update(overrides)
    return RunnerCall(**base)


def sample_card(name: str = "Order total includes tax", **overrides: Any) -> RuleCard:
    data: dict[str, Any] = dict(
        name=name,
        category="Calculation",
        priority="P0",
        source="src/pricing.py:10-22",
        plainEnglish=f"{name}.",
        given="an order exists",
        when="the total is computed",
        then="the total includes tax",
        confidence="High",
    )
    data.update(overrides)
    return RuleCard.model_validate(data)
