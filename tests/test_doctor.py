"""Doctor checks with a controlled PATH."""

from __future__ import annotations

import sys

import pytest

from derive_spec_v2.config import Config
from derive_spec_v2.doctor import run_doctor


@pytest.fixture(autouse=True)
def _no_real_claude_help(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    # the claude isolation check reads `claude --help`: never the real binary in tests
    monkeypatch.setattr("derive_spec_v2.doctor._claude_help", lambda: CLAUDE_HELP)


def test_doctor_reports_missing_binaries(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("derive_spec_v2.doctor.shutil.which", lambda name: None)
    findings, report = run_doctor(Config())
    codes = {f.code for f in findings}
    assert "E_OPENSPEC_MISSING" in codes
    assert report["ok"] is False
    details = {c["check"]: c for c in report["checks"]}
    assert details["runner:claude"]["ok"] is False
    assert details["runner:copilot"]["ok"] is False


def test_doctor_flags_selected_but_missing_runner(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("derive_spec_v2.doctor.shutil.which", lambda name: None)
    findings, _ = run_doctor(Config.model_validate({"runner": {"type": "gemini"}}))
    assert any(f.code == "E_RUNNER_FAILED" and "gemini" in f.message for f in findings)


def test_doctor_flags_custom_runner_without_command(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("derive_spec_v2.doctor.shutil.which", lambda name: None)
    monkeypatch.delenv("DS2_RUNNER_CMD", raising=False)
    findings, _ = run_doctor(Config.model_validate({"runner": {"type": "custom"}}))
    assert any(f.code == "E_CONFIG" for f in findings)


def test_doctor_python_check_reflects_runtime() -> None:
    findings, report = run_doctor(Config())
    python = next(c for c in report["checks"] if c["check"] == "python")
    assert python["ok"] == (sys.version_info >= (3, 12))


CLAUDE_HELP = """Usage: claude [options] [command] [prompt]
  --disallowedTools, --disallowed-tools <tools...>
  --safe-mode                           Start with all customizations disabled
  --strict-mcp-config                   Only use MCP servers from --mcp-config
  --tools <tools...>                    Specify the list of available tools
"""


def _claude_installed(monkeypatch, help_text: str | None) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(
        "derive_spec_v2.doctor.shutil.which",
        lambda name: f"/usr/local/bin/{name}" if name == "claude" else None,
    )
    monkeypatch.setattr("derive_spec_v2.doctor._claude_help", lambda: help_text)


def test_doctor_accepts_a_claude_that_can_isolate_read_only_calls(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _claude_installed(monkeypatch, CLAUDE_HELP)
    findings, report = run_doctor(Config())
    assert "W_RUNNER_ISOLATION" not in {f.code for f in findings}
    assert next(c for c in report["checks"] if c["check"] == "claude:isolation")["ok"] is True


def test_doctor_warns_when_claude_help_lacks_tools_or_safe_mode(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    old = CLAUDE_HELP.replace("  --safe-mode ", "  --verbose ").replace("  --tools <tools...>", "  --debug")
    _claude_installed(monkeypatch, old)
    findings, report = run_doctor(Config())
    warned = [f for f in findings if f.code == "W_RUNNER_ISOLATION"]
    assert warned and warned[0].level == "warning"
    assert "--tools" in warned[0].message and "--safe-mode" in warned[0].message
    assert next(c for c in report["checks"] if c["check"] == "claude:isolation")["ok"] is False

    only_tools = CLAUDE_HELP.replace("  --safe-mode ", "  --verbose ")
    _claude_installed(monkeypatch, only_tools)
    findings, _ = run_doctor(Config())
    message = next(f.message for f in findings if f.code == "W_RUNNER_ISOLATION")
    assert "--safe-mode" in message and "--tools" not in message.split("lacks")[1].split(":")[0]


def test_doctor_warns_when_claude_help_cannot_be_read(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _claude_installed(monkeypatch, None)
    findings, _ = run_doctor(Config())
    assert "W_RUNNER_ISOLATION" in {f.code for f in findings}


def test_doctor_skips_the_claude_check_for_another_runner(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _claude_installed(monkeypatch, "")
    findings, report = run_doctor(Config.model_validate({"runner": {"type": "custom", "command": ["x"]}}))
    assert "W_RUNNER_ISOLATION" not in {f.code for f in findings}
    assert "claude:isolation" not in {c["check"] for c in report["checks"]}
