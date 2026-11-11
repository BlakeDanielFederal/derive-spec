"""The openspec CLI as a deterministic driver.

Stage C's scaffolding is plain subprocess calls (verified against openspec
1.14.0): ``init <dir> --tools none`` → ``new change <name> --json`` →
``status --change <name> --json`` (artifact DAG) → per-artifact
``instructions <id> --change <name> --json`` → ``validate <name> --strict
--json``. The runner only ever drafts artifact CONTENT; this module owns every
filesystem and CLI action.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import yaml

from derive_spec_v2.findings import Finding, error
from derive_spec_v2.textio import write_text_atomic

OPENSPEC_BINARY = "openspec"
DEFAULT_TIMEOUT_S = 120

CONFIG_FILENAME = "config.yaml"

# Per-artifact rules written into the workspace config.yaml at every propose
# (``write_config``), beside ``context``. ``openspec instructions --json``
# reports both back, and ``artifact_call`` renders them into every drafting and
# gate-repair prompt as trusted (unfenced) "Project context" and "Artifact
# rules" blocks (D25).
DEFAULT_RULES: dict[str, list[str]] = {
    "proposal": [
        "State what is out of scope (plumbing, infrastructure, UI chrome) explicitly",
        "Every capability listed under Capabilities gets a delta spec",
        "Cite the derived rule ids (RULE-NNN) the change implements",
    ],
    "specs": [
        "One Requirement per business rule; every requirement name ENDS with its rule keys in "
        "parentheses: (RULE-017), or (RULE-017, RULE-039) when one requirement covers several",
        "Requirements use SHALL or MUST and describe one behavior",
        "Every requirement has at least one Scenario with WHEN/THEN bullets",
        "Suspected defects and open questions never appear in requirement text",
    ],
    "design": [
        "Include a Rule Details section mapping each RULE-NNN to its requirement and citation",
        "Suspected defects and below-High-confidence questions go under Open Questions",
    ],
    "tasks": [
        "Numbered task groups with checkbox items (- [ ] N.M)",
        "One group per rule key, tests first: write the key's tests from tests/test-plan.md and see them "
        "fail, implement, then record the rows green with the command that passed and run the parity "
        "harness",
        "Every task states its verification inline",
    ],
}


class OpenSpecError(RuntimeError):
    """An openspec CLI invocation failed or produced an unusable reply."""


def available() -> str | None:
    return shutil.which(OPENSPEC_BINARY)


def _run(args: list[str], cwd: Path, timeout: int = DEFAULT_TIMEOUT_S) -> str:
    binary = available()
    if binary is None:
        raise OpenSpecError(f"{OPENSPEC_BINARY} is not on PATH; install @fission-ai/openspec")
    try:
        proc = subprocess.run(
            [binary, *args], cwd=str(cwd), capture_output=True, text=True, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired as exc:
        raise OpenSpecError(f"openspec {' '.join(args)} timed out after {timeout}s") from exc
    if proc.returncode != 0 and "--json" in args:
        # JSON commands report failures in-band (exit 1 + issues); parse anyway
        if not proc.stdout.strip():
            raise OpenSpecError(f"openspec {' '.join(args)} exited {proc.returncode}: {proc.stderr[:300]}")
    elif proc.returncode != 0:
        raise OpenSpecError(f"openspec {' '.join(args)} exited {proc.returncode}: {proc.stderr[:300]}")
    return proc.stdout


def _run_json(args: list[str], cwd: Path, timeout: int = DEFAULT_TIMEOUT_S) -> dict[str, Any]:
    stdout = _run([*args, "--json"], cwd, timeout)
    try:
        loaded = json.loads(stdout)
    except ValueError as exc:
        raise OpenSpecError(f"openspec {' '.join(args)} printed non-JSON output: {stdout[:200]}") from exc
    if not isinstance(loaded, dict):
        raise OpenSpecError(f"openspec {' '.join(args)} returned a non-object reply")
    return loaded


def workspace_config_path(output_dir: Path) -> Path:
    return output_dir / "openspec" / CONFIG_FILENAME


def init_workspace(output_dir: Path, context: str, rules: dict[str, list[str]] | None = None) -> None:
    """Explicit, idempotent workspace setup: ``openspec init`` + our config."""
    config = workspace_config_path(output_dir)
    # keyed on changes/, not openspec/: `ds2 acts draft --legacy-database` may have written a
    # config holding only a parity block before propose; `openspec init` keeps an existing
    # config and adds the scaffold (checked against openspec 1.15+, add-database-reset D11)
    if not (config.parent / "changes").is_dir():
        output_dir.mkdir(parents=True, exist_ok=True)
        _run(
            ["init", str(output_dir), "--tools", "none", "--no-animation", "--no-copilot-cloud"],
            cwd=output_dir.parent,
            timeout=180,
        )
    write_config(output_dir, context, rules or DEFAULT_RULES)


def write_config(output_dir: Path, context: str, rules: dict[str, list[str]]) -> None:
    """Patch openspec/config.yaml with the pipeline's context and rules.

    Only ``schema``, ``context``, and ``rules`` are propose's; every other
    top-level key (a ``parity`` declaration, say) keeps its value (D21)."""
    config = workspace_config_path(output_dir)
    existing: dict[str, Any] = {}
    if config.is_file():
        try:
            loaded = yaml.safe_load(config.read_text(encoding="utf-8"))
            existing = loaded if isinstance(loaded, dict) else {}
        except yaml.YAMLError:
            existing = {}
    merged_rules = {**DEFAULT_RULES, **(existing.get("rules") or {}), **(rules or {})}
    doc = {
        **existing,
        "schema": existing.get("schema") or "spec-driven",
        "context": context,
        "rules": merged_rules,
    }
    write_text_atomic(config, yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100))


# -- the handoff target (change 6): init with tools + a pinned profile, the
# -- version floor, and project-schema validation

HANDOFF_MIN_VERSION = "1.15.0"
_VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)")


def init_target(target: Path, tools: str) -> None:
    """``openspec init`` a target repo for an operator's AI tool.

    The profile is pinned to ``core`` (``custom`` reads the machine's global
    selection, so two exports of one run could ship different skills).
    """
    _run(
        [
            "init",
            str(target),
            "--tools",
            tools,
            "--profile",
            "core",
            "--no-animation",
            "--no-copilot-cloud",
        ],
        cwd=target.parent,
        timeout=180,
    )


def parse_version(text: str) -> tuple[int, int, int] | None:
    """The first ``x.y.z`` in ``openspec --version`` output."""
    match = _VERSION.search(text or "")
    if match is None:
        return None
    return int(match.group(1)), int(match.group(2)), int(match.group(3))


def cli_version(cwd: Path) -> str | None:
    """The installed CLI's version as ``x.y.z`` (None when unparseable).

    Raises OpenSpecError when the binary is missing or the probe fails.
    """
    parsed = parse_version(_run(["--version"], cwd, timeout=30))
    return ".".join(str(part) for part in parsed) if parsed else None


def version_at_least(version: str, floor: str = HANDOFF_MIN_VERSION) -> bool:
    have, need = parse_version(version), parse_version(floor)
    return have is not None and need is not None and have >= need


def schema_validate(project: Path, name: str) -> dict[str, Any]:
    return _run_json(["schema", "validate", name], project)


def schema_validate_result(payload: dict[str, Any]) -> tuple[bool, list[str]]:
    """(valid, issues) from ``schema validate --json`` — an unknown schema
    reports ``error`` instead of ``issues``."""
    issues = [
        f"[{str(i.get('level', 'error')).upper()}] {i.get('path', '')}: {i.get('message', '')}"
        for i in payload.get("issues") or []
    ]
    if payload.get("error"):
        issues.append(str(payload["error"]))
    return payload.get("valid") is True and not issues, issues


def new_change(output_dir: Path, name: str) -> dict[str, Any]:
    return _run_json(["new", "change", name], output_dir)


def status(output_dir: Path, change: str) -> dict[str, Any]:
    return _run_json(["status", "--change", change], output_dir)


def instructions(output_dir: Path, change: str, artifact: str) -> dict[str, Any]:
    return _run_json(["instructions", artifact, "--change", change], output_dir)


def validate(output_dir: Path, change: str) -> dict[str, Any]:
    return _run_json(["validate", change, "--strict", "--no-interactive"], output_dir)


def validate_result(payload: dict[str, Any]) -> tuple[bool, list[str], list[Finding]]:
    """The gate: every item valid, and at least one item — no vacuous pass."""
    items = payload.get("items")
    if not isinstance(items, list) or not items:
        findings = [error("E_GATE_FAILED", "validate returned no items — a vacuous pass is a failure")]
        return False, ["validate returned no items"], findings
    issues: list[str] = []
    ok = True
    for item in items:
        if item.get("valid") is not True:
            ok = False
        for issue in item.get("issues") or []:
            level = str(issue.get("level", "ERROR")).upper()
            path = issue.get("path", "")
            line = f":{issue['line']}" if issue.get("line") else ""
            message = issue.get("message", "")
            issues.append(f"[{level}] {path}{line}: {message}")
    findings = [] if ok else [error("E_GATE_FAILED", f"{len(issues)} validation issue(s)")]
    return ok, issues, findings


_CANONICAL_ORDER = {"proposal": 0, "specs": 1, "design": 2, "tasks": 3}
_CAPABILITY_ITEM = re.compile(r"^-\s+`?([A-Za-z0-9][A-Za-z0-9/_-]*)`?\s*:")


def capability_coverage(change_dir: Path) -> list[str]:
    """Capabilities the proposal lists that have no delta spec.

    openspec 1.14's strict validate does NOT check this (verified: a change
    with one delta and two listed capabilities passes) — but the propose
    contract requires every listed capability to get a delta spec, so the
    Stage C gate checks it deterministically here.
    """
    proposal = change_dir / "proposal.md"
    if not proposal.is_file():
        return []
    listed: list[str] = []
    in_capabilities = False
    for line in proposal.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            in_capabilities = line.lstrip("#").strip().lower().startswith("capabilit")
            continue
        if in_capabilities:
            match = _CAPABILITY_ITEM.match(line.strip())
            if match:
                listed.append(match.group(1))
    return [c for c in listed if not (change_dir / "specs" / c / "spec.md").is_file()]


def artifact_dag(status_payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Artifacts in dependency order; ties break by the canonical propose
    order (proposal → specs → design → tasks)."""
    artifacts = status_payload.get("artifacts")
    if not isinstance(artifacts, list) or not artifacts:
        raise OpenSpecError("status --json returned no artifacts list")
    remaining = {str(a.get("id")): a for a in artifacts}
    requires = {aid: [str(d) for d in (a.get("requires") or [])] for aid, a in remaining.items()}
    ordered: list[dict[str, Any]] = []
    while remaining:
        ready = [aid for aid in remaining if not requires[aid]]
        if not ready:
            raise OpenSpecError(f"artifact DAG has a cycle among: {', '.join(remaining)}")
        ready.sort(key=lambda aid: (_CANONICAL_ORDER.get(aid, 99), aid))
        take = ready[0]
        ordered.append(remaining.pop(take))
        for other in remaining:
            requires[other] = [dep for dep in requires[other] if dep != take]
    return ordered
