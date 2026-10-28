"""Doctor — environment checks before a run.

Reports (never fixes): python version, openspec CLI presence, each runner CLI,
and the selected runner's usability. Findings carry the failures; the report
dict carries the details for --json output.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from typing import Any

from derive_spec_v2.config import Config
from derive_spec_v2.findings import Finding, error
from derive_spec_v2.runner import CUSTOM_ENV_VAR

RUNNER_BINARIES = ("claude", "copilot", "codex", "gemini")


def run_doctor(config: Config) -> tuple[list[Finding], dict[str, Any]]:
    findings: list[Finding] = []
    checks: list[dict[str, Any]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    major, minor = sys.version_info[:2]
    check("python", (major, minor) >= (3, 12), sys.version.split()[0])
    if (major, minor) < (3, 12):
        findings.append(error("E_CONFIG", f"python 3.12+ required, running {sys.version.split()[0]}"))

    openspec = shutil.which("openspec")
    if openspec:
        version = ""
        try:
            proc = subprocess.run(["openspec", "--version"], capture_output=True, text=True, timeout=30)
            version = proc.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            version = ""
        check("openspec", True, version or openspec)
    else:
        check("openspec", False, "not on PATH")
        findings.append(error("E_OPENSPEC_MISSING", "the openspec CLI was not found on PATH"))

    for binary in RUNNER_BINARIES:
        path = shutil.which(binary)
        check(f"runner:{binary}", path is not None, path or "not installed")

    runner_type = config.runner.type
    if runner_type in RUNNER_BINARIES and shutil.which(runner_type) is None:
        findings.append(
            error("E_RUNNER_FAILED", f"selected runner '{runner_type}' is not installed", element="doctor")
        )
    if runner_type == "custom" and not (os.environ.get(CUSTOM_ENV_VAR) or config.runner.command):
        findings.append(
            error("E_CONFIG", "custom runner needs runner.command or DS2_RUNNER_CMD", element="doctor")
        )

    return findings, {
        "checks": checks,
        "runner": runner_type,
        "model": config.runner.model,
        "ok": not any(f.level == "error" for f in findings),
    }
