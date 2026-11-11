"""Target handoff — deliver a finished run into the modern target repo.

`ds2 handoff export <run> --into <target>` initializes the target's openspec workspace
(tools from the run's runner, profile pinned to ``core``), writes the port
context and apply/archive guidance additively, installs the bundled
``legacy-port`` schema, copies every gate-passed change (re-pinned to that
schema, its acceptance banner re-stamped as editable evidence), exports the
index and the target architecture, upgrades an untouched parity harness set
(writing absent files from the run when its set was edited), records
the handoff in the run, points the target back at the run, and gates the
export on openspec's own validators. Zero runner calls.

Nothing an operator edited in the target is ever overwritten: change
directories are write-once, config keys and guidance are added only where
absent, the index and schema are replaced only while they still match
what the last handoff wrote, and the harness set only while every file in it is
a template ds2 shipped.
"""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from typing import Any

import yaml

from derive_spec_v2.findings import Finding, error, warning
from derive_spec_v2.models.handoff import (
    HandoffEvent,
    HandoffExport,
    HandoffRecord,
    RunPointer,
    load_record,
    pointer_path,
    read_pointer,
    record_path,
)
from derive_spec_v2.models.state import RunStateDoc
from derive_spec_v2.parity import (
    GENERATED_FILENAME,
    INDEX_FILENAME,
    PARITY_DIRNAME,
    PREPARE_BANNER,
    RunContext,
    edited_harness_files,
    gate_passed_changes,
    generated_files,
    install_harness,
    load_run,
    resolve_interface,
)
from derive_spec_v2.parity.templates import SHIPPED_DIGESTS
from derive_spec_v2.propose import openspec_cli as osc
from derive_spec_v2.state import STATE_DIRNAME
from derive_spec_v2.textio import sha256_hex, write_bytes_atomic, write_text_atomic
from derive_spec_v2.yamltext import TOP_LEVEL_KEY, block_end, child_indent, child_line, empty_value, indent_of

SCHEMA_NAME = "legacy-port"
SCHEMA_VERSION = 2
DEFAULT_SCHEMA = "spec-driven"

ARCHITECTURE_FILENAME = "target-architecture.md"
GITIGNORE_ENTRY = f"{STATE_DIRNAME}/run.json"

# the openspec tool matching each runner type (openspec `init --tools` ids)
TOOLS_BY_RUNNER = {
    "claude": "claude",
    "codex": "codex",
    "gemini": "gemini",
    "copilot": "github-copilot",
    "custom": "none",
}

APPLY_GUIDANCE = [
    "Work port changes in openspec/INDEX.md order: start a change only when the changes it "
    "depends on are complete.",
    "For a legacy-port change, run the parity harness from the repository root: "
    "python .derive-spec/parity/harness.py openspec/changes/<change-id>",
    "Pipe the harness output to ds2 parity record --stdin . and fix every rejected or failed "
    "verdict before moving on.",
    "Before running the harness, fill in .derive-spec/parity/adapters/: an action in act.py for "
    "every key, align.py and read_db.py to seed and read each system, deliberate.py for each key "
    "with a change disposition, checks.py for each accepted difference. Never edit harness.py.",
    "Under parity.interface: http, set DS2_PARITY_LEGACY_URL and DS2_PARITY_MODERN_URL first. "
    "Harness exit 2 is a setup error with no verdicts: fix what it names, then run it again.",
    # add-test-first-port-closure (D2, D5): tests before code, proven rows
    "For each key of a legacy-port change, before writing implementation code, write the tests its "
    "tests/test-plan.md rows name and run them red; after implementing, record each row green with the "
    "exact command that passed. A row counts only as green or n/a with a proof command.",
    # add-drafted-acts-and-extraction-guards (D7, D14): drafted acts need no action in act.py
    "A key with a drafted act in the parity/acts.json of its change needs no action in act.py: the harness "
    "performs the drafted steps itself. To act by hand for such a key, list it in OVERRIDES in act.py. "
    "Correct a wrong drafted act in parity/acts.json, then run the harness again.",
    # (D22): check the rules against legacy alone before implementing
    "For a change with drafted acts, before implementing a key, run "
    "python .derive-spec/parity/harness.py openspec/changes/<change-id> --legacy-only and pipe its "
    "output to ds2 acts record --stdin . On contradicts, do not implement to the rule: correct the "
    "acceptance entry and the requirement to what the legacy system does, or record a not-sure "
    "disposition with ds2 packet set. On broken or missed, correct the act first.",
]
ARCHIVE_GUIDANCE = [
    "Archive a legacy-port change only when ds2 parity status . reports no missing verdict for it.",
    # add-test-first-port-closure (D5, D6)
    "A legacy-port change also needs every tests/test-plan.md row proven: archive only when "
    "ds2 parity status . reports closed: true for it (no missing verdict and no open row).",
]
GUIDANCE = {"apply": APPLY_GUIDANCE, "archive": ARCHIVE_GUIDANCE}

_ARCHIVED = re.compile(r"^\d{4}-\d{2}-\d{2}-(.+)$")
_DOCUMENT_END = re.compile(r"^\.\.\.\s*(?:#.*)?$")
_SKIP_NAMES = {".DS_Store", "__pycache__"}


def schema_bundle() -> dict[str, bytes]:
    """The bundled schema's files, keyed by path relative to the schema dir."""
    root = files("derive_spec_v2.handoff") / "schemas" / SCHEMA_NAME
    bundle: dict[str, bytes] = {"schema.yaml": (root / "schema.yaml").read_bytes()}
    for entry in sorted((root / "templates").iterdir(), key=lambda e: e.name):
        if entry.name.endswith(".md"):
            bundle[f"templates/{entry.name}"] = entry.read_bytes()
    return bundle


def default_tools(runner: str) -> str:
    return TOOLS_BY_RUNNER.get(runner, "none")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# outcome


@dataclass
class HandoffOutcome:
    target: Path
    run_id: str = ""
    exported: list[str] = field(default_factory=list)
    adopted: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    unexported: list[str] = field(default_factory=list)
    written: list[Path] = field(default_factory=list)
    kept_files: list[str] = field(default_factory=list)
    initialized: bool = False
    tools: str = ""
    openspec_version: str = ""
    findings: list[Finding] = field(default_factory=list)
    refused: bool = False

    @property
    def exit_code(self) -> int:
        if self.refused:
            return 2
        return 1 if any(f.level == "error" for f in self.findings) else 0

    def payload(self) -> dict[str, Any]:
        return {
            "target": str(self.target),
            "runId": self.run_id,
            "exported": self.exported,
            "adopted": self.adopted,
            "kept": self.kept,
            "unexported": self.unexported,
            "written": [str(p) for p in self.written],
            "keptFiles": self.kept_files,
            "initialized": self.initialized,
            "tools": self.tools,
            "openspec": self.openspec_version,
        }


# ---------------------------------------------------------------------------
# refusals (each writes nothing)


def _change_dir(root: Path, change_id: str) -> Path:
    return root / "openspec" / "changes" / change_id


def load_ready_run(run: Path) -> tuple[RunContext | None, list[Finding]]:
    """The run, when it is finished and prepared for parity."""
    ctx, findings = load_run(run)
    if ctx is None:
        return None, findings
    hint = f"run `ds2 parity prepare {run}` first"
    passed = gate_passed_changes(ctx)
    if not passed:
        return None, [error("E_HANDOFF_UNPREPARED", f"the run has no gate-passed change to hand off; {hint}")]
    unprepared = [
        error(
            "E_HANDOFF_UNPREPARED",
            f"{change.changeId} lacks {', '.join(missing)}; {hint}",
            element=change.changeId,
        )
        for change in passed
        if (
            missing := [
                rel
                for rel in ("tests/acceptance.md", "parity/scenarios.json")
                if not (_change_dir(run, change.changeId) / rel).is_file()
            ]
        )
    ]
    return (None, unprepared) if unprepared else (ctx, [])


def check_target(run: Path, target: Path, run_id: str, record: HandoffRecord | None) -> list[Finding]:
    """Refusals for a target handoff cannot use."""

    def refuse(message: str) -> list[Finding]:
        return [error("E_HANDOFF_TARGET", message, where=str(target))]

    if not target.is_dir():
        return refuse("the target is not an existing directory (handoff never creates the target repo)")
    run_r, target_r = run.resolve(), target.resolve()
    if target_r == run_r:
        return refuse("the target is the run directory itself")
    if run_r in target_r.parents:
        return refuse(f"the target lies inside the run {run_r}")
    if target_r in run_r.parents:
        return refuse(f"the target contains the run {run_r}")
    try:
        pointer = read_pointer(target)
    except (OSError, ValueError) as exc:
        return refuse(f"the target's {pointer_path(target).name} does not parse: {exc}")
    if pointer is not None and pointer.runId != run_id:
        return refuse(f"the target is linked to run {pointer.runId}, not {run_id}")
    if record is not None and Path(record.target).resolve() != target_r and pointer is None:
        # a moved target keeps its pointer; a second, unlinked target is a second port
        return refuse(f"run {run_id} was handed off to {record.target}; one target per run")
    return []


def check_openspec(cwd: Path) -> tuple[str, list[Finding]]:
    """The installed CLI's version, or the refusal."""
    if osc.available() is None:
        return "", [
            error("E_OPENSPEC_MISSING", "the openspec CLI is not on PATH; install @fission-ai/openspec")
        ]
    try:
        version = osc.cli_version(cwd)
    except osc.OpenSpecError as exc:
        return "", [error("E_OPENSPEC_MISSING", f"openspec --version failed: {exc}")]
    floor = osc.HANDOFF_MIN_VERSION
    if version is None or not osc.version_at_least(version, floor):
        shown = version or "an unreadable version"
        return "", [
            error(
                "E_OPENSPEC_VERSION",
                f"openspec {shown} is older than {floor}; handoff needs {floor} or newer",
            )
        ]
    return version, []


# ---------------------------------------------------------------------------
# the target config (additive; init's comments survive)


def port_context(state: RunStateDoc, architecture: bool) -> str:
    stack = (state.target.stack if state.target else None) or "still open (not chosen yet)"
    lines = [
        f"Port of the legacy system {state.system} to a modern stack, handed off by derive-spec "
        f"(ds2) from run {state.runId}.",
        f"Target stack: {stack}.",
    ]
    if architecture:
        lines.append("Target architecture: openspec/target-architecture.md.")
    lines += [
        "Port changes use the legacy-port schema: every requirement name ends with its evidence "
        "key, (RULE-NNN) for a behavior ds2 derived or (<change-id>/h<N>) for one added by hand, "
        "matching one entry in the change's tests/acceptance.md, which records what the legacy "
        "system does. Work with no legacy counterpart uses the default spec-driven schema.",
        "The legacy source root is recorded as legacyRoot in .derive-spec/run.json "
        "(machine-local, gitignored); citations are path:start-end ranges relative to it. Read "
        "legacy code; never modify it.",
        "A port change closes on parity, not on ticked tasks: every key needs a verdict of same, "
        "meets, or expected_diff (expected_diff only with a recorded change disposition), and "
        "ds2 parity status . reports what is still missing.",
    ]
    return "\n".join(lines) + "\n"


class _LiteralDumper(yaml.SafeDumper):
    """Multi-line strings as literal blocks; everything else as safe_dump does."""


def _represent_str(dumper: yaml.SafeDumper, data: str) -> yaml.Node:
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_LiteralDumper.add_representer(str, _represent_str)


def _dump(key: str, value: object) -> str:
    return yaml.dump({key: value}, Dumper=_LiteralDumper, sort_keys=False, allow_unicode=True, width=1000)


def _set_block(text: str, key: str, block: str) -> str:
    """Replace the top-level ``key`` block, or append it, leaving every other
    line (init's comment examples included) as it was. An appended block goes
    before a closing document-end marker (``...``), which ends the mapping."""
    lines = text.splitlines(keepends=True)
    start = next(
        (i for i, ln in enumerate(lines) if (m := TOP_LEVEL_KEY.match(ln)) and m.group(1) == key), None
    )
    if start is None:
        tail = len(lines)
        while tail and (not lines[tail - 1].strip() or lines[tail - 1].lstrip().startswith("#")):
            tail -= 1
        if tail and _DOCUMENT_END.match(lines[tail - 1]):
            return _set_block("".join(lines[: tail - 1]), key, block) + "".join(lines[tail - 1 :])
        prefix = text if not text or text.endswith("\n") else text + "\n"
        return prefix + ("\n" if prefix.strip() else "") + block
    end = next(
        (
            i
            for i in range(start + 1, len(lines))
            if lines[i][:1] not in ("", " ", "\t", "#", "-", "\n", "\r")
        ),
        len(lines),
    )
    while end > start + 1 and (not lines[end - 1].strip() or lines[end - 1].lstrip().startswith("#")):
        end -= 1  # comments and blanks before the next key stay with it
    return "".join(lines[:start]) + block + "".join(lines[end:])


def _list_items(items: list[str], indent: int) -> list[str]:
    return [" " * indent + yaml.safe_dump([item], allow_unicode=True, width=1000) for item in items]


def _append_guidance_text(text: str, missing: dict[str, list[str]]) -> str | None:
    """Insert only the missing guidance items into an existing ``operations:`` block,
    as text at the indent its items use, so every existing line — the operator's
    wrapping and comments included — stays as it was. None when the block's shape
    (inline or flow-style values) is not one this edits."""
    lines = text.splitlines(keepends=True)
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    for op_id, items in missing.items():
        top = next(
            (
                i
                for i, ln in enumerate(lines)
                if (m := TOP_LEVEL_KEY.match(ln)) and m.group(1) == "operations"
            ),
            None,
        )
        if top is None or not empty_value(lines[top]):
            return None
        top_end = block_end(lines, top, 0)
        op = child_line(lines, top, top_end, op_id)
        if op is None:
            indent = child_indent(lines, top, top_end, 2)
            block = [f"{' ' * indent}{op_id}:\n", f"{' ' * (indent + 2)}guidance:\n"]
            lines[top_end:top_end] = block + _list_items(items, indent + 2)
            continue
        if not empty_value(lines[op]):
            return None
        op_end = block_end(lines, op, indent_of(lines[op]))
        guidance = child_line(lines, op, op_end, "guidance")
        if guidance is None:
            indent = child_indent(lines, op, op_end, indent_of(lines[op]) + 2)
            lines[op_end:op_end] = [f"{' ' * indent}guidance:\n", *_list_items(items, indent)]
            continue
        if not empty_value(lines[guidance]):
            return None
        guidance_end = block_end(lines, guidance, indent_of(lines[guidance]))
        indent = next(
            (
                indent_of(lines[i])
                for i in range(guidance + 1, guidance_end)
                if lines[i].lstrip().startswith("- ")
            ),
            indent_of(lines[guidance]) + 2,
        )
        lines[guidance_end:guidance_end] = _list_items(items, indent)
    return "".join(lines)


def _config_file(target: Path) -> Path:
    yml = target / "openspec" / "config.yml"
    yaml_path = target / "openspec" / osc.CONFIG_FILENAME
    return yml if yml.is_file() and not yaml_path.is_file() else yaml_path


def write_target_config(target: Path, state: RunStateDoc, architecture: bool) -> tuple[bool, list[Finding]]:
    """Ensure schema, the port context, and the guidance; returns (written, findings)."""
    path = _config_file(target)
    rel = path.relative_to(target).as_posix()
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    try:
        data = yaml.safe_load(text) if text.strip() else {}
    except yaml.YAMLError as exc:
        return False, [
            warning("W_HANDOFF_KEPT", f"{rel} does not parse ({exc}); nothing written", element=rel)
        ]
    if not isinstance(data, dict):
        return False, [warning("W_HANDOFF_KEPT", f"{rel} is not a mapping; nothing written", element=rel)]
    findings: list[Finding] = []
    updated = text
    intended: dict[str, Any] = dict(data)  # what the edited file must parse to, exactly

    def kept(key: str, why: str) -> None:
        findings.append(warning("W_HANDOFF_KEPT", f"{rel}: {key} {why}; kept as it is", element=key))

    schema = data.get("schema")
    if not schema:
        updated = _set_block(updated, "schema", _dump("schema", DEFAULT_SCHEMA))
        intended["schema"] = DEFAULT_SCHEMA
    elif schema != DEFAULT_SCHEMA:
        kept("schema", f"is {schema!r}, not {DEFAULT_SCHEMA!r}")

    ours = port_context(state, architecture)
    context = data.get("context")
    if context is None or (isinstance(context, str) and not context.strip()):
        updated = _set_block(updated, "context", _dump("context", ours))
        intended["context"] = ours
    elif context != ours:
        kept("context", "already has a value")

    operations = data.get("operations")
    if operations is not None and not isinstance(operations, dict):
        kept("operations", "is not a mapping")
    else:
        merged: dict[str, Any] = dict(operations or {})
        changed = False
        missing_by_op: dict[str, list[str]] = {}
        for op_id, entries in GUIDANCE.items():
            op = merged.get(op_id) if merged.get(op_id) is not None else {}
            if not isinstance(op, dict):
                kept(f"operations.{op_id}", "is not a mapping")
                continue
            guidance = op.get("guidance") if op.get("guidance") is not None else []
            if not isinstance(guidance, list):
                kept(f"operations.{op_id}.guidance", "is not a list")
                continue
            missing = [entry for entry in entries if entry not in guidance]
            if missing:
                merged[op_id] = {**op, "guidance": [*guidance, *missing]}
                missing_by_op[op_id] = missing
                changed = True
        if changed:
            # append as text when the block exists, so its lines stay as written; the
            # result must parse to exactly the merge, or the block is re-dumped instead
            textual = _append_guidance_text(updated, missing_by_op) if operations is not None else None
            try:
                parsed = yaml.safe_load(textual) if textual is not None else None
            except yaml.YAMLError:
                parsed = None
            if isinstance(parsed, dict) and parsed.get("operations") == merged:
                updated = textual  # type: ignore[assignment]
            else:
                updated = _set_block(updated, "operations", _dump("operations", merged))
            intended["operations"] = merged

    if updated == text:
        return False, findings
    # every edit path ends here: the file must parse to exactly the intended merge, or
    # nothing is written (a flow-style mapping or block, for one, is not edited as text)
    try:
        result = yaml.safe_load(updated)
    except yaml.YAMLError:
        result = None
    if result != intended:
        findings.extend(
            warning(
                "W_HANDOFF_KEPT",
                f"{rel}: adding {key} as text would not leave valid YAML holding the merge "
                f"(flow style?); the file is kept as it is — add {key} by hand",
                element=key,
            )
            for key in intended
            if key not in data or intended[key] != data[key]
        )
        return False, findings
    write_text_atomic(path, updated)
    return True, findings


# ---------------------------------------------------------------------------
# file helpers


def _sha(path: Path) -> str | None:
    return sha256_hex(path.read_bytes()) if path.is_file() else None


def _tree_files(root: Path) -> list[Path]:
    """Every file under ``root``, sorted, minus caches and atomic-write leftovers."""
    if not root.is_dir():
        return []
    return sorted(
        p
        for p in root.rglob("*")
        if p.is_file()
        and not any(part in _SKIP_NAMES for part in p.relative_to(root).parts)
        and not p.name.endswith((".tmp", ".pyc"))
    )


# ---------------------------------------------------------------------------
# the schema (replaced only while unedited)


def install_schema(
    target: Path, record: HandoffRecord | None
) -> tuple[dict[str, str], list[Path], list[Finding]]:
    """Returns (target-relative hashes to record, written paths, findings)."""
    schema_dir = target / "openspec" / "schemas" / SCHEMA_NAME
    bundle = schema_bundle()
    rel_of = {name: (schema_dir / name).relative_to(target).as_posix() for name in bundle}
    bundled = {name: sha256_hex(data) for name, data in bundle.items()}
    if (schema_dir / "schema.yaml").is_file():
        current = {name: _sha(schema_dir / name) for name in bundle}
        last = {name: (record.files.get(rel_of[name]) if record else None) for name in bundle}
        baseline = last if any(last.values()) else bundled  # never exported by us: compare with ours
        # a bundle file the target never had and no export recorded is NEW (a later schema
        # version added it), not an edit: it must not keep an untouched copy from upgrading
        edited = [
            name
            for name in bundle
            if current[name] != baseline[name] and not (current[name] is None and last[name] is None)
        ]
        if edited:
            findings = [
                warning(
                    "W_HANDOFF_KEPT",
                    f"{rel_of[name]} was edited in the target; the schema copy is kept as it is",
                    element=rel_of[name],
                )
                for name in edited
            ]
            return {}, [], findings
    written: list[Path] = []
    for name, data in bundle.items():
        path = schema_dir / name
        if _sha(path) != bundled[name]:
            write_bytes_atomic(path, data)
            written.append(path)
    return {rel_of[name]: bundled[name] for name in bundle}, written, []


# ---------------------------------------------------------------------------
# changes (write-once)


def _target_change_dir(target: Path, change_id: str) -> Path | None:
    """The change's directory in the target, active or archived; None when absent."""
    changes = target / "openspec" / "changes"
    if (changes / change_id).exists():
        return changes / change_id
    archive = changes / "archive"
    if archive.is_dir():
        for entry in sorted(archive.iterdir()):
            if (m := _ARCHIVED.match(entry.name)) and m.group(1) == change_id:
                return entry
    return None


def _pin_schema(text: str) -> str:
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.startswith("schema:"):
            lines[index] = f"schema: {SCHEMA_NAME}"
            return "\n".join(lines) + "\n"
    return "\n".join([f"schema: {SCHEMA_NAME}", *lines]) + "\n"


def _restamp(text: str, run_id: str, at: str) -> str:
    banner = (
        f"<!-- exported by ds2 handoff from run {run_id} at {at}\n"
        "     Legacy evidence for this change: edit an entry only to correct what the legacy\n"
        "     system does, and correct its requirement with it. -->"
    )
    if text.startswith("<!--") and (end := text.find("-->")) != -1:
        return banner + text[end + 3 :]
    return banner + "\n\n" + text


def adopt_change(change_dir: Path, change_id: str, run_id: str, at: str) -> tuple[HandoffExport, list[Path]]:
    """Adopt a derived change found already in the target (a port copied in by
    hand): rewrite only the schema line of its .openspec.yaml and a leading
    prepare banner of its acceptance file (re-stamped as an export's, D28), and
    record the hashes of its files as they stand after that. Returns (export,
    written paths)."""
    written: list[Path] = []
    meta = change_dir / ".openspec.yaml"
    old = meta.read_text(encoding="utf-8") if meta.is_file() else ""
    new = _pin_schema(old)
    if new != old:
        write_text_atomic(meta, new)
        written.append(meta)
    acceptance = change_dir / "tests" / "acceptance.md"
    data = acceptance.read_bytes() if acceptance.is_file() else b""
    if data.startswith(PREPARE_BANNER.encode("utf-8")) and b"-->" in data:
        # surrogateescape: every byte after the banner is written back exactly as it was
        text = data.decode("utf-8", "surrogateescape")
        write_bytes_atomic(acceptance, _restamp(text, run_id, at).encode("utf-8", "surrogateescape"))
        written.append(acceptance)
    hashes = {
        path.relative_to(change_dir).as_posix(): sha256_hex(path.read_bytes())
        for path in _tree_files(change_dir)
    }
    return HandoffExport(changeId=change_id, at=at, files=hashes, adopted=True), written


def export_change(run: Path, target: Path, change_id: str, run_id: str, at: str) -> HandoffExport:
    """Copy one change whole, via a staging directory, so a crash never leaves
    a half-written change that a later handoff would count as kept."""
    source = _change_dir(run, change_id)
    final = _change_dir(target, change_id)
    staging = final.with_name(f".{change_id}.handoff-tmp")
    shutil.rmtree(staging, ignore_errors=True)
    hashes: dict[str, str] = {}
    contents: dict[str, bytes] = {}
    for path in _tree_files(source):
        rel = path.relative_to(source).as_posix()
        if rel == ".openspec.yaml":
            contents[rel] = _pin_schema(path.read_text(encoding="utf-8")).encode("utf-8")
        elif rel == "tests/acceptance.md":
            contents[rel] = _restamp(path.read_text(encoding="utf-8"), run_id, at).encode("utf-8")
        else:
            contents[rel] = path.read_bytes()
    contents.setdefault(".openspec.yaml", f"schema: {SCHEMA_NAME}\n".encode())
    for rel, data in sorted(contents.items()):
        dest = staging / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        hashes[rel] = sha256_hex(data)
    os.replace(staging, final)
    return HandoffExport(changeId=change_id, at=at, files=hashes)


# ---------------------------------------------------------------------------
# index, architecture, harness


def _export_replaceable(
    target: Path, rel: str, data: bytes, record: HandoffRecord | None, outcome: HandoffOutcome
) -> str | None:
    """Write when absent or unedited since the last handoff; keep (warn) otherwise.
    Returns the hash to record, or None when the target copy was kept."""
    path = target / rel
    new_sha = sha256_hex(data)
    current = _sha(path)
    if current == new_sha:
        return new_sha
    if current is None or (record is not None and record.files.get(rel) == current):
        write_bytes_atomic(path, data)
        outcome.written.append(path)
        return new_sha
    outcome.kept_files.append(rel)
    outcome.findings.append(
        warning("W_HANDOFF_KEPT", f"{rel} was edited in the target; kept as it is", element=rel)
    )
    return None


def _export_once(target: Path, rel: str, data: bytes, outcome: HandoffOutcome) -> str | None:
    path = target / rel
    if path.exists():
        outcome.kept_files.append(rel)
        return None
    write_bytes_atomic(path, data)
    outcome.written.append(path)
    return sha256_hex(data)


# ---------------------------------------------------------------------------
# the link


def _ensure_gitignored(target: Path) -> Path | None:
    path = target / ".gitignore"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    entries = {line.strip().lstrip("/") for line in text.splitlines()}
    if GITIGNORE_ENTRY in entries:
        return None
    prefix = text if not text or text.endswith("\n") else text + "\n"
    write_text_atomic(path, prefix + GITIGNORE_ENTRY + "\n")
    return path


def _write_pointer(target: Path, run: Path, state: RunStateDoc) -> Path | None:
    pointer = RunPointer(
        runId=state.runId,
        run=str(run.resolve()),
        legacyRoot=state.source,
        legacyCommit=state.sourceSnapshot.commit,
    )
    path = pointer_path(target)
    text = pointer.model_dump_json(indent=1) + "\n"
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return None
    write_text_atomic(path, text)  # a moved run (same id) refreshes the pointer
    return path


# ---------------------------------------------------------------------------
# the command


def run_handoff(run: Path, target: Path, *, tools: str | None = None) -> HandoffOutcome:
    run, target = Path(run).expanduser(), Path(target).expanduser()
    outcome = HandoffOutcome(target=target)

    def refuse(findings: list[Finding]) -> HandoffOutcome:
        outcome.findings.extend(findings)
        outcome.refused = True
        return outcome

    ctx, findings = load_ready_run(run)
    if ctx is None:
        return refuse(findings)
    state = ctx.state
    outcome.run_id = state.runId
    try:
        record = load_record(run)
    except ValueError as exc:
        return refuse([error("E_CONFIG", f"unreadable handoff record: {exc}", where=str(record_path(run)))])
    if findings := check_target(run, target, state.runId, record):
        return refuse(findings)
    version, findings = check_openspec(target)
    if findings:
        return refuse(findings)
    outcome.openspec_version = version
    outcome.tools = tools or default_tools(state.runner)
    target = target.resolve()
    outcome.target = target
    at = _now()

    # -- the workspace: init once, then the config (additive)
    if not (target / "openspec").is_dir():
        try:
            osc.init_target(target, outcome.tools)
        except osc.OpenSpecError as exc:
            return refuse([error("E_CONFIG", f"openspec init failed in the target: {exc}")])
        outcome.initialized = True
    has_architecture = (
        bool(state.target and state.target.architectureMd)
        or (target / "openspec" / ARCHITECTURE_FILENAME).is_file()
    )
    config_written, findings = write_target_config(target, state, has_architecture)
    outcome.findings.extend(findings)
    if config_written:
        outcome.written.append(_config_file(target))

    files_record: dict[str, str] = {}
    schema_hashes, written, findings = install_schema(target, record)
    files_record.update(schema_hashes)
    outcome.written.extend(written)
    outcome.findings.extend(findings)
    outcome.kept_files.extend(f.element or "" for f in findings)

    # -- changes: gate-passed ones once each (adopted when already there); the rest reported
    exports: list[HandoffExport] = []
    recorded = set(record.exported_ids()) if record else set()
    for change in state.propose.changes:
        if change.status != "gate-passed":
            outcome.unexported.append(change.changeId)
            outcome.findings.append(
                warning(
                    "W_HANDOFF_UNEXPORTED",
                    f"{change.changeId} is {change.status}, not gate-passed; repair it, "
                    f"`ds2 parity prepare {run}`, then hand off again",
                    element=change.changeId,
                )
            )
            continue
        if (present := _target_change_dir(target, change.changeId)) is not None:
            if change.changeId in recorded:
                outcome.kept.append(change.changeId)
                continue
            # derived, but copied in before any handoff recorded it: adopt it
            adopted, adopted_files = adopt_change(present, change.changeId, state.runId, at)
            exports.append(adopted)
            outcome.adopted.append(change.changeId)
            outcome.written.extend(adopted_files)
            continue
        export = export_change(run, target, change.changeId, state.runId, at)
        exports.append(export)
        outcome.exported.append(change.changeId)
        outcome.written.extend(_change_dir(target, change.changeId) / rel for rel in export.files)

    # -- index (replaced while unedited), architecture (write-once), the harness set
    index = run / "openspec" / INDEX_FILENAME
    if index.is_file():
        rel = f"openspec/{INDEX_FILENAME}"
        if (sha := _export_replaceable(target, rel, index.read_bytes(), record, outcome)) is not None:
            files_record[rel] = sha
    if state.target and state.target.architectureMd:
        rel = f"openspec/{ARCHITECTURE_FILENAME}"
        if (
            sha := _export_once(target, rel, state.target.architectureMd.encode("utf-8"), outcome)
        ) is not None:
            files_record[rel] = sha
    # the harness set follows the upgrade rule (replaced while untouched, for the target's
    # interface); absent files come from the run only when the run's set was edited (an
    # all-shipped set gets the target's templates), other run files stay write-once
    harness_home = run / STATE_DIRNAME / PARITY_DIRNAME
    prefix = f"{STATE_DIRNAME}/{PARITY_DIRNAME}"
    # a generated adapter is the run's, built for the run's declaration: the target generates
    # its own on `parity prepare <target>` (add-database-reset-and-act-checks D7)
    generated = generated_files(harness_home)
    run_files = {
        rel: data
        for rel, data in (
            (path.relative_to(harness_home).as_posix(), path.read_bytes())
            for path in _tree_files(harness_home)
        )
        if rel != GENERATED_FILENAME and sha256_hex(data) not in generated.get(rel, set())
    }
    interface, interface_findings = resolve_interface(target, None, inherit_from=run)
    outcome.findings.extend(interface_findings)
    if interface is not None:
        absent_from = run_files if edited_harness_files(harness_home) else None
        harness = install_harness(target / prefix, interface, absent_from=absent_from)
        outcome.written.extend(harness.written)
        outcome.kept_files.extend(
            f"{prefix}/{path.relative_to(target / prefix).as_posix()}" for path in harness.kept
        )
        outcome.findings.extend(harness.findings)
        files_record.update({f"{prefix}/{rel}": sha for rel, sha in harness.hashes.items()})
    for rel, data in run_files.items():
        if rel in SHIPPED_DIGESTS:
            continue  # part of the set, handled above
        if (sha := _export_once(target, f"{prefix}/{rel}", data, outcome)) is not None:
            files_record[f"{prefix}/{rel}"] = sha

    # -- the link: the run's record (extended, never truncated) and the pointer
    record = record or HandoffRecord(runId=state.runId, target=str(target))
    record.target = str(target)
    record.schemaName, record.schemaVersion = SCHEMA_NAME, SCHEMA_VERSION
    record.openspecVersion, record.tools, record.at = version, outcome.tools, at
    record.exports.extend(exports)
    record.files.update(files_record)
    record.history.append(
        HandoffEvent(
            at=at,
            exported=outcome.exported,
            adopted=outcome.adopted,
            kept=outcome.kept,
            unexported=outcome.unexported,
            tools=outcome.tools,
            openspecVersion=version,
        )
    )
    write_text_atomic(record_path(run), record.model_dump_json(indent=1))
    outcome.written.append(record_path(run))
    for path in (_write_pointer(target, run, state), _ensure_gitignored(target)):
        if path is not None:
            outcome.written.append(path)

    # -- the gate: openspec's own validators, in the target
    outcome.findings.extend(gate(target, outcome.exported))
    return outcome


def gate(target: Path, exported: list[str]) -> list[Finding]:
    findings: list[Finding] = []
    try:
        ok, issues = osc.schema_validate_result(osc.schema_validate(target, SCHEMA_NAME))
    except osc.OpenSpecError as exc:
        ok, issues = False, [str(exc)]
    if not ok:
        findings.append(
            error("E_GATE_FAILED", f"openspec schema validate: {'; '.join(issues[:5])}", element=SCHEMA_NAME)
        )
    for change_id in exported:
        try:
            ok, issues, _ = osc.validate_result(osc.validate(target, change_id))
        except osc.OpenSpecError as exc:
            ok, issues = False, [str(exc)]
        if not ok:
            findings.append(
                error(
                    "E_GATE_FAILED",
                    f"openspec validate --strict in the target: {'; '.join(issues[:5])}",
                    element=change_id,
                )
            )
    return findings


__all__ = [
    "APPLY_GUIDANCE",
    "ARCHIVE_GUIDANCE",
    "SCHEMA_NAME",
    "SCHEMA_VERSION",
    "TOOLS_BY_RUNNER",
    "HandoffOutcome",
    "adopt_change",
    "check_openspec",
    "check_target",
    "default_tools",
    "export_change",
    "install_schema",
    "load_ready_run",
    "port_context",
    "run_handoff",
    "schema_bundle",
    "write_target_config",
]
