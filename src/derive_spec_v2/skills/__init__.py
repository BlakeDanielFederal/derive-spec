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
from derive_spec_v2.findings import Finding, warning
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


def load_record(into: Path) -> dict[str, str]:
    """The hashes the last install wrote, by workspace-relative path. A missing or
    unreadable record reads as none: each copy is then compared with the shipped text
    only, so an edited copy is still never replaced."""
    try:
        data = json.loads(record_path(into).read_text(encoding="utf-8"))
        written = data.get("written", {})
    except (OSError, ValueError, AttributeError):
        return {}
    return {str(k): str(v) for k, v in written.items()} if isinstance(written, dict) else {}


def _sha(path: Path) -> str | None:
    return sha256_hex(path.read_bytes()) if path.is_file() else None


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


def install(into: Path) -> InstallOutcome:
    """Write every shipped skill under ``<into>/.claude/skills/`` (D2): an absent file is
    written; a file equal to the record (or, with no record, to the shipped text) is
    replaced when the shipped text differs; any other file was edited and is kept
    (``W_SKILLS_KEPT``). The record holds what ds2 last wrote for every file it owns."""
    outcome = InstallOutcome(into=into)
    if is_run_dir(into):
        outcome.findings.append(
            warning(
                "W_SKILLS_RUN_DIR",
                f"{into} is a run directory; skills belong in the workspace that holds the runs",
                where=str(into),
            )
        )
    record = load_record(into)
    new_record: dict[str, str] = {}
    for name, data in bundle().items():
        rel = skill_rel(name)
        path = into / rel
        shipped = sha256_hex(data)
        current = _sha(path)
        baseline = record.get(rel, shipped)
        if current == shipped:
            outcome.unchanged.append(rel)
            new_record[rel] = shipped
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
    if new_record != record or not record_path(into).is_file():
        at = datetime.now(UTC).isoformat(timespec="seconds")
        document = {"written": new_record, "at": at, "version": __version__}
        write_text_atomic(record_path(into), json.dumps(document, indent=1, sort_keys=True) + "\n")
    return outcome


def inventory(into: Path) -> dict[str, str | None]:
    """Each shipped skill's state under ``into`` (D3), or None for every skill when the
    workspace has no ``.claude/skills/``. Writes nothing."""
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
            states[name] = "edited"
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
