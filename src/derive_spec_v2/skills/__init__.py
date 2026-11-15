"""The operator skills — Claude Code `SKILL.md` workflows over the ds2 CLI, shipped as
package data and installed into a workspace's `.claude/skills/` (add-ds2-skills).

Eight chain skills follow the pipeline from setup to handoff, each naming the next;
three companions serve the chain. ``install`` keeps a hash record so an untouched copy
upgrades and an edited one is kept (the rule the handoff schema and the parity harness
already follow); ``inventory`` reports each skill's state and writes nothing.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path

from derive_spec_v2 import __version__
from derive_spec_v2.findings import Finding, error, warning
from derive_spec_v2.state import STATE_DIRNAME, STATE_FILENAME
from derive_spec_v2.textio import sha256_hex, write_bytes_atomic, write_text_atomic

# the pipeline, in order: each chain skill's hand-off names the next (D10, D11)
CHAIN = (
    "ds2-setup",
    "ds2-extract",
    "ds2-sites",
    "ds2-legacy-check",
    "ds2-review",
    "ds2-draft",
    "ds2-prepare",
    "ds2-handoff",
)
COMPANIONS = ("ds2-adapters", "ds2-status", "ds2-tracker")
SKILL_NAMES = CHAIN + COMPANIONS

SKILLS_SUBDIR = Path(".claude") / "skills"
RECORD_FILENAME = "skills.json"

# D5: every skill may call the CLI and read; a few may do one thing more, and only those.
# Claude Code checks the Write tool against Edit(path) rules (a Write(path) rule never
# matches), so one Edit rule covers creating and changing a file.
BASE_TOOLS = ("Bash(ds2:*)", "Bash(uv run ds2:*)", "Read")
_CONFIG_WRITE = ("Edit(**/derive-spec.yaml)",)
_HARNESS = (
    "Bash(python .derive-spec/parity/harness.py:*)",
    "Bash(python3 .derive-spec/parity/harness.py:*)",
)
_ADAPTERS = ("Edit(**/.derive-spec/parity/adapters/**)",)
EXTRA_TOOLS: dict[str, tuple[str, ...]] = {
    "ds2-setup": _CONFIG_WRITE,
    "ds2-sites": ("Edit(**/derive-spec.yaml)",),
    "ds2-legacy-check": _HARNESS,
    "ds2-adapters": _ADAPTERS,
}

STATES = ("absent", "installed", "outdated", "edited")


def allowed_tools(name: str) -> tuple[str, ...]:
    """The exact `allowed-tools` a shipped skill declares."""
    return BASE_TOOLS + EXTRA_TOOLS.get(name, ())


def bundle() -> dict[str, bytes]:
    """The shipped skills' texts, by skill name, in chain order then the companions."""
    root = files("derive_spec_v2.skills")
    return {name: (root / name / "SKILL.md").read_bytes() for name in SKILL_NAMES}


def skill_rel(name: str) -> str:
    """A skill's path relative to the workspace (the key its record uses)."""
    return (SKILLS_SUBDIR / name / "SKILL.md").as_posix()


def record_path(into: Path) -> Path:
    return into / STATE_DIRNAME / RECORD_FILENAME


class UnreadableRecord(Exception):
    """``skills.json`` exists but cannot be read as a record: reported, never read as
    empty (an empty record would blame every installed copy as edited)."""

    def __init__(self, path: Path, reason: str) -> None:
        super().__init__(f"{path}: {reason}")
        self.path = path
        self.finding = error(
            "E_CONFIG",
            f"{path} is not a readable skills record ({reason}); move it aside and install again",
            where=str(path),
        )


def load_record(into: Path) -> dict[str, str]:
    """The hashes the last install wrote, by workspace-relative path; {} when there is no
    record. Raises ``UnreadableRecord`` for a record that exists but cannot be read."""
    path = record_path(into)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise UnreadableRecord(path, getattr(exc, "strerror", None) or str(exc)) from exc
    written = data.get("written") if isinstance(data, dict) else None
    if not isinstance(written, dict):
        raise UnreadableRecord(path, "no `written` table")
    return {str(k): str(v) for k, v in written.items()}


_NOT_A_FILE = "not-a-file"


def _sha(path: Path) -> str | None:
    """The file's sha256; None when nothing is there; ``_NOT_A_FILE`` for a directory or
    anything else that is not a regular file."""
    if path.is_file():
        return sha256_hex(path.read_bytes())
    return _NOT_A_FILE if path.exists() or path.is_symlink() else None


def is_run_dir(path: Path) -> bool:
    return (path / STATE_DIRNAME / STATE_FILENAME).is_file()


@dataclass
class InstallOutcome:
    into: Path
    written: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    def payload(self) -> dict[str, object]:
        return {
            "into": str(self.into),
            "written": self.written,
            "kept": self.kept,
            "unchanged": self.unchanged,
            "record": str(record_path(self.into)),
        }

    @property
    def exit_code(self) -> int:
        if any(f.level == "error" for f in self.findings):
            return 2
        return 1 if self.findings else 0


def install(into: Path) -> InstallOutcome:
    """Write every shipped skill under ``<into>/.claude/skills/`` (D2): an absent file is
    written; a file equal to the record (or, with no record, to the shipped text) is
    replaced when the shipped text differs; any other file was edited and is kept
    (``W_SKILLS_KEPT``). The record holds what ds2 last wrote for every file it owns, and
    is written even when one file fails, so what was written is never mistaken for an edit.
    A missing directory, an unreadable record, or a file that cannot be written is an
    ``E_CONFIG`` (exit 2), reported per file; nothing is written for an unreadable record."""
    outcome = InstallOutcome(into=into)
    if not into.is_dir():
        outcome.findings.append(error("E_CONFIG", f"{into} is not a directory", where=str(into)))
        return outcome
    try:
        record = load_record(into)
    except UnreadableRecord as exc:
        outcome.findings.append(exc.finding)
        return outcome
    if is_run_dir(into):
        outcome.findings.append(
            warning(
                "W_SKILLS_RUN_DIR",
                f"{into} is a run directory; skills belong in the workspace that holds the runs",
                where=str(into),
            )
        )
    new_record: dict[str, str] = {}
    for name, data in bundle().items():
        rel = skill_rel(name)
        path = into / rel
        shipped = sha256_hex(data)
        try:
            current = _sha(path)
            baseline = record.get(rel, shipped)
            if current == shipped:
                outcome.unchanged.append(rel)
                new_record[rel] = shipped
            elif current == _NOT_A_FILE:
                raise IsADirectoryError(f"{rel} is not a regular file")
            elif current is None or current == baseline:
                write_bytes_atomic(path, data)
                outcome.written.append(rel)
                new_record[rel] = shipped
            else:
                outcome.kept.append(rel)
                outcome.findings.append(
                    warning(
                        "W_SKILLS_KEPT",
                        f"{rel} was edited after it was installed; it is kept as it is",
                        element=name,
                        where=str(path),
                    )
                )
                if rel in record:
                    new_record[rel] = record[rel]
        except OSError as exc:
            if rel in record:
                new_record[rel] = record[rel]
            reason = exc.strerror or str(exc)
            outcome.findings.append(
                error("E_CONFIG", f"{rel} could not be written: {reason}", element=name, where=str(path))
            )
    if new_record != record or not record_path(into).is_file():
        at = datetime.now(UTC).isoformat(timespec="seconds")
        document = {"written": new_record, "at": at, "version": __version__}
        try:
            write_text_atomic(record_path(into), json.dumps(document, indent=1, sort_keys=True) + "\n")
        except OSError as exc:
            outcome.findings.append(
                error(
                    "E_CONFIG",
                    f"the skills record could not be written: {exc.strerror or exc}",
                    where=str(record_path(into)),
                )
            )
    return outcome


def inventory(into: Path) -> dict[str, str | None]:
    """Each shipped skill's state under ``into`` (D3), or None for every skill when the
    workspace has no ``.claude/skills/``. Writes nothing. Raises ``UnreadableRecord``."""
    if not (into / SKILLS_SUBDIR).is_dir():
        return dict.fromkeys(SKILL_NAMES)
    record = load_record(into)
    states: dict[str, str | None] = {}
    for name, data in bundle().items():
        rel = skill_rel(name)
        current = _sha(into / rel)
        shipped = sha256_hex(data)
        if current is None:
            states[name] = "absent"
        elif current == shipped:
            states[name] = "installed"
        elif rel in record and current == record[rel]:
            states[name] = "outdated"
        else:
            states[name] = "edited"  # anything else at the path, a directory included, is not ds2's
    return states


def frontmatter(text: str) -> dict[str, str]:
    """A skill's YAML frontmatter as flat strings (the lint and `skills list` read it)."""
    import yaml

    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---\n", 4)
    if end < 0:
        return {}
    data = yaml.safe_load(text[4:end]) or {}
    if not isinstance(data, dict):
        return {}
    return {str(k): v if isinstance(v, str) else str(v) for k, v in data.items()}


def descriptions() -> dict[str, str]:
    """Each shipped skill's description, for `ds2 skills list`."""
    return {name: frontmatter(data.decode("utf-8")).get("description", "") for name, data in bundle().items()}
