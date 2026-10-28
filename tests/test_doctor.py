"""Doctor checks with a controlled PATH."""

from __future__ import annotations

import sys

from derive_spec_v2.config import Config
from derive_spec_v2.doctor import run_doctor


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
