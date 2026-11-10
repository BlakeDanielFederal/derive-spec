"""Shared fixtures: StubRunner, budgets, journal helpers, sample rule cards."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from pathlib import Path
from types import UnionType
from typing import Any, Literal, Union, get_args, get_origin

import pytest
from pydantic import BaseModel

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import BudgetsConfig, RunnerConfig
from derive_spec_v2.models.rules import RuleCard
from derive_spec_v2.propose import openspec_cli as osc
from derive_spec_v2.runner.base import Runner, RunnerCall, RunnerResult
from derive_spec_v2.state import Journal

_REAL_RUN = subprocess.run  # bound before any fixture patches subprocess.run


def minimal_reply(model: type[BaseModel] | None) -> dict[str, Any]:
    """The smallest reply a result schema accepts: every required field present and empty.

    The stub's default when no handler is scripted, so a schema that makes a field
    required (D5) does not turn every unscripted call into a repair."""
    if model is None:
        return {}
    reply: dict[str, Any] = {}
    for name, field in model.model_fields.items():
        if field.is_required():
            reply[field.alias or name] = _empty_value(field.annotation)
    return reply


def _empty_value(annotation: Any) -> Any:
    origin = get_origin(annotation) or annotation
    if origin in (list, tuple, set):
        return []
    if origin is dict:
        return {}
    if origin is Literal:
        return get_args(annotation)[0]
    if origin in (UnionType, Union):
        return None if type(None) in get_args(annotation) else _empty_value(get_args(annotation)[0])
    if isinstance(origin, type) and issubclass(origin, BaseModel):
        return minimal_reply(origin)
    return {str: "", int: 0, float: 0.0, bool: False}.get(origin, None)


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
        reply = handler(call) if handler else minimal_reply(call.schema_model)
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


# ---------------------------------------------------------------------------
# the openspec CLI faked at the subprocess boundary (handoff and reconciliation tests)

# what `openspec init` 1.15.0 writes into config.yaml (comments only, plus schema)
INIT_CONFIG = """schema: spec-driven

# Project context (optional)
# Example:
#   context: |
#     Write all artifacts in Spanish

# Per-operation guidance (optional)
# Example:
#   operations:
#     apply:
#       guidance:
#         - Keep test summaries concise
"""


class FakeOpenSpec:
    """`subprocess.run` stand-in for the openspec binary."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []
        self.version = "1.15.0"
        self.schema_valid = True
        self.invalid_changes: set[str] = set()

    def argv(self, first: str) -> list[list[str]]:
        return [call for call in self.calls if call and call[0] == first]

    def __call__(self, argv, cwd=None, **kwargs):  # noqa: ANN001, ANN003
        if Path(str(argv[0])).name != "openspec":  # the fake stands in for openspec only (git etc. run)
            return _REAL_RUN(argv, cwd=cwd, **kwargs)
        args = list(argv[1:])
        self.calls.append(args)
        if args == ["--version"]:
            return subprocess.CompletedProcess(argv, 0, self.version + "\n", "")
        if args[0] == "init":
            target = Path(args[1])
            for rel in ("openspec/specs/.gitkeep", "openspec/changes/archive/.gitkeep"):
                (target / rel).parent.mkdir(parents=True, exist_ok=True)
                (target / rel).write_text("", encoding="utf-8")
            (target / "openspec" / "config.yaml").write_text(INIT_CONFIG, encoding="utf-8")
            if args[args.index("--tools") + 1] == "claude":
                skill = target / ".claude" / "skills" / "openspec-apply-change" / "SKILL.md"
                skill.parent.mkdir(parents=True)
                skill.write_text("skill\n", encoding="utf-8")
            return subprocess.CompletedProcess(argv, 0, "", "")
        if args[:2] == ["schema", "validate"]:
            payload = {"name": args[2], "valid": self.schema_valid, "issues": []}
            if not self.schema_valid:
                payload["issues"] = [{"level": "error", "path": "schema.yaml", "message": "broken"}]
            return subprocess.CompletedProcess(argv, 0 if self.schema_valid else 1, json.dumps(payload), "")
        if args[0] == "validate":
            ok = args[1] not in self.invalid_changes
            item = {
                "id": args[1],
                "valid": ok,
                "issues": [] if ok else [{"level": "ERROR", "message": "bad"}],
            }
            return subprocess.CompletedProcess(argv, 0 if ok else 1, json.dumps({"items": [item]}), "")
        raise AssertionError(f"unexpected openspec call: {args}")


@pytest.fixture
def fake(monkeypatch) -> FakeOpenSpec:  # type: ignore[no-untyped-def]
    recorder = FakeOpenSpec()
    monkeypatch.setattr(osc.shutil, "which", lambda name: "/usr/local/bin/openspec")
    monkeypatch.setattr(osc.subprocess, "run", recorder)
    return recorder


@pytest.fixture(params=["sorted", "reversed"])
def port_order(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> str:
    """Run a test over a target's port changes in directory order, then reversed
    (a target-wide judgment must not depend on which change is read first)."""
    if request.param == "reversed":
        import derive_spec_v2.reconcile as module

        found = module.discover_port_changes
        monkeypatch.setattr(module, "discover_port_changes", lambda target: found(target)[::-1])
    return str(request.param)


@pytest.fixture
def apps(tmp_path, monkeypatch):  # noqa: ANN001, ANN201
    """Two local systems (legacy and modernized) serving the tiny app of
    ``test_acts_harness``, with their URLs in the environment."""
    from test_acts_harness import Apps

    made = Apps(tmp_path)
    monkeypatch.setenv("DS2_PARITY_LEGACY_URL", made.url("legacy"))
    monkeypatch.setenv("DS2_PARITY_MODERN_URL", made.url("modernized"))
    monkeypatch.delenv("DS2_PARITY_LEGACY_SRC", raising=False)
    yield made
    made.close()
