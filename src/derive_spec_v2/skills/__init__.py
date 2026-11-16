"""The operator skills — `SKILL.md` workflows over the ds2 CLI, shipped as package data
and installed for the agent that runs them: Claude Code reads `.claude/skills/`, GitHub
Copilot CLI reads `.github/skills/` (add-ds2-skills, add-copilot-cli-skills).

The shipped text is the Claude copy; the Copilot copy is the same bytes with its
`allowed-tools` line in Copilot's permission grammar (D1, D2).

Eight chain skills follow the pipeline from setup to handoff, each naming the next;
three companions serve the chain. ``install`` keeps a hash record so an untouched copy
upgrades and an edited one is kept (the rule the handoff schema and the parity harness
already follow); ``inventory`` reports each skill's state and writes nothing.
"""

from __future__ import annotations

import json
import re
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

CLAUDE = "claude"
COPILOT = "copilot"
BOTH = "both"
AGENT_CHOICES = (CLAUDE, COPILOT, BOTH)
AGENTS = (COPILOT, CLAUDE)  # the order install writes and list reports them in (D7)
LOCATIONS: dict[str, Path] = {
    CLAUDE: Path(".claude") / "skills",
    COPILOT: Path(".github") / "skills",  # Copilot CLI's first project location (D3)
}
SKILLS_SUBDIR = LOCATIONS[CLAUDE]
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

# D2: the same grants in Copilot CLI's `Kind(argument)` grammar (shell, read, write).
COPILOT_BASE_TOOLS = ("shell(ds2:*)", "shell(uv run ds2:*)", "read")
_COPILOT_CONFIG_WRITE = ("write(derive-spec.yaml)",)
COPILOT_EXTRA_TOOLS: dict[str, tuple[str, ...]] = {
    "ds2-setup": _COPILOT_CONFIG_WRITE,
    "ds2-sites": _COPILOT_CONFIG_WRITE,
    "ds2-legacy-check": (
        "shell(python .derive-spec/parity/harness.py:*)",
        "shell(python3 .derive-spec/parity/harness.py:*)",
    ),
    "ds2-adapters": ("write(.derive-spec/parity/adapters/*)",),
}

STATES = ("absent", "installed", "outdated", "edited", "not-targeted")


def allowed_tools(name: str, agent: str = CLAUDE) -> tuple[str, ...]:
    """The exact `allowed-tools` a skill's copy for ``agent`` declares."""
    if agent == COPILOT:
        return COPILOT_BASE_TOOLS + COPILOT_EXTRA_TOOLS.get(name, ())
    return BASE_TOOLS + EXTRA_TOOLS.get(name, ())


def targets_of(choice: str) -> tuple[str, ...]:
    """`claude`, `copilot` or `both` as the agents written, in ``AGENTS`` order."""
    return AGENTS if choice == BOTH else (choice,)


def choice_of(targets: tuple[str, ...]) -> str:
    return BOTH if set(targets) == set(AGENTS) else targets[0]


_TOOLS_LINE = re.compile(rb"^allowed-tools:[^\n]*\n", re.MULTILINE)


def render(name: str, agent: str, data: bytes | None = None) -> bytes:
    """A skill's bytes for ``agent`` (D1): the shipped text for Claude; for Copilot the
    same text with only its frontmatter `allowed-tools` line in Copilot's grammar."""
    data = bundle()[name] if data is None else data
    if agent == CLAUDE:
        return data
    line = b"allowed-tools: " + ", ".join(allowed_tools(name, agent)).encode() + b"\n"
    end = data.find(b"\n---\n", 4) if data.startswith(b"---\n") else -1
    if end < 0:
        return data
    head, rest = data[: end + 1], data[end + 1 :]
    if _TOOLS_LINE.search(head):
        head = _TOOLS_LINE.sub(lambda _match: line, head, count=1)
    else:
        head += line
    return head + rest


def bundle() -> dict[str, bytes]:
    """The shipped skills' texts, by skill name, in chain order then the companions."""
    root = files("derive_spec_v2.skills")
    return {name: (root / name / "SKILL.md").read_bytes() for name in SKILL_NAMES}


def skill_rel(name: str, agent: str = CLAUDE) -> str:
    """A skill's path relative to the workspace (the key its record uses)."""
    return (LOCATIONS[agent] / name / "SKILL.md").as_posix()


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


def recorded_agents(record: dict[str, str]) -> tuple[str, ...]:
    """The agents whose locations hold keys of a skills record, in ``AGENTS`` order."""
    return tuple(
        agent for agent in AGENTS if any(rel.startswith(LOCATIONS[agent].as_posix() + "/") for rel in record)
    )


def resolve_agent(
    flag: str | None, key: str | None, record: dict[str, str]
) -> tuple[tuple[str, ...], list[Finding]]:
    """The agents to target (D4): ``--agent``, else ``skills.agent``, else the agents the
    record already holds copies for (warning ``W_SKILLS_AGENT_UNSET``: an existing
    workspace is never switched silently), else Copilot."""
    chosen = flag or key
    if chosen:
        return targets_of(chosen), []
    held = recorded_agents(record)
    if held:
        named = choice_of(held)
        return held, [
            warning(
                "W_SKILLS_AGENT_UNSET",
                f"no skills.agent is set; this workspace already holds {named} copies, so they are the "
                f"ones targeted (set `skills.agent: {named}` in derive-spec.yaml, or `--agent`, to choose)",
                element=named,
            )
        ]
    return (COPILOT,), []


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
    agents: tuple[str, ...] = (CLAUDE,)
    written: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    def payload(self) -> dict[str, object]:
        return {
            "into": str(self.into),
            "agent": choice_of(self.agents),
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


def install(into: Path, targets: tuple[str, ...] = (CLAUDE,)) -> InstallOutcome:
    """Write every shipped skill, rendered for each targeted agent, under that agent's
    location in ``into`` (D2, D3): an absent file is written; a file equal to the record
    (or, with no record, to the rendered text) is replaced when the rendered text differs;
    any other file was edited and is kept (``W_SKILLS_KEPT``). Locations of agents not
    targeted are never written or deleted; their copies are reported once
    (``W_SKILLS_NOT_TARGETED``) and their record entries kept (D6). The record holds what
    ds2 last wrote for every file it owns, and is written even when one file fails, so what
    was written is never mistaken for an edit. A missing directory, an unreadable record,
    or a file that cannot be written is an ``E_CONFIG`` (exit 2), reported per file;
    nothing is written for an unreadable record."""
    outcome = InstallOutcome(into=into, agents=targets)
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
    new_record: dict[str, str] = {
        rel: digest for rel, digest in record.items() if not any(_under(rel, agent) for agent in targets)
    }
    shipped_texts = bundle()
    for agent in targets:
        for name, data in shipped_texts.items():
            _install_one(into, name, agent, render(name, agent, data), record, new_record, outcome)
    for agent in AGENTS:
        if agent not in targets and _holds_copies(into, agent, record):
            outcome.findings.append(
                warning(
                    "W_SKILLS_NOT_TARGETED",
                    f"{LOCATIONS[agent].as_posix()}/ holds {agent} copies; this install targets "
                    f"{choice_of(targets)}, so they are left as they are and no longer upgraded",
                    element=agent,
                    where=str(into / LOCATIONS[agent]),
                )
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


def _under(rel: str, agent: str) -> bool:
    return rel.startswith(LOCATIONS[agent].as_posix() + "/")


def _holds_copies(into: Path, agent: str, record: dict[str, str]) -> bool:
    """Whether an agent's location holds a ds2 skill on disk or in the record."""
    if any(_under(rel, agent) for rel in record):
        return True
    return any((into / skill_rel(name, agent)).exists() for name in SKILL_NAMES)


def _install_one(
    into: Path,
    name: str,
    agent: str,
    data: bytes,
    record: dict[str, str],
    new_record: dict[str, str],
    outcome: InstallOutcome,
) -> None:
    rel = skill_rel(name, agent)
    path = into / rel
    rendered = sha256_hex(data)
    try:
        current = _sha(path)
        baseline = record.get(rel, rendered)
        if current == rendered:
            outcome.unchanged.append(rel)
            new_record[rel] = rendered
        elif current == _NOT_A_FILE:
            raise IsADirectoryError(f"{rel} is not a regular file")
        elif current is None or current == baseline:
            write_bytes_atomic(path, data)
            outcome.written.append(rel)
            new_record[rel] = rendered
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


def inventory(into: Path, agent: str = CLAUDE) -> dict[str, str | None]:
    """Each shipped skill's state in one agent's location under ``into`` (D3), or None for
    every skill when that location does not exist. Writes nothing. Raises
    ``UnreadableRecord``."""
    if not (into / LOCATIONS[agent]).is_dir():
        return dict.fromkeys(SKILL_NAMES)
    record = load_record(into)
    states: dict[str, str | None] = {}
    for name, data in bundle().items():
        rel = skill_rel(name, agent)
        current = _sha(into / rel)
        rendered = sha256_hex(render(name, agent, data))
        if current is None:
            states[name] = "absent"
        elif current == rendered:
            states[name] = "installed"
        elif rel in record and current == record[rel]:
            states[name] = "outdated"
        else:
            states[name] = "edited"  # anything else at the path, a directory included, is not ds2's
    return states


def copies(into: Path, targets: tuple[str, ...]) -> dict[str, list[dict[str, str | None]]]:
    """Per skill, one entry per targeted location and per other location holding a copy
    (D6, D7): ``{agent, path, state}``, a copy outside the targets being ``not-targeted``.
    Writes nothing. Raises ``UnreadableRecord``."""
    found: dict[str, list[dict[str, str | None]]] = {name: [] for name in SKILL_NAMES}
    for agent in AGENTS:
        states = inventory(into, agent)
        for name in SKILL_NAMES:
            state = states[name]
            if agent not in targets:
                if state in (None, "absent"):
                    continue
                state = "not-targeted"
            found[name].append({"agent": agent, "path": skill_rel(name, agent), "state": state})
    return found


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
