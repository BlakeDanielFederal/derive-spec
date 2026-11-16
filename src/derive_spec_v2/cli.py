"""Command line interface for derive-spec v2.

Every command takes ``--json`` and exits 0 (clean), 1 (findings or failed
gates — the run still produced everything it could), or 2 (usage or setup
error). The autonomous ``run`` command composes extract → group → propose →
report, honoring stage state so a stopped run resumes with
``ds2 run <source> --output <dir> --resume``.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from types import SimpleNamespace
from typing import Any, NoReturn, get_args

import typer

from derive_spec_v2 import __version__
from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import (
    POSITIVE_KEYS,
    POSITIVE_MESSAGE,
    Config,
    RunnerType,
    config_value,
    find_config,
    load_config,
)
from derive_spec_v2.doctor import run_doctor
from derive_spec_v2.findings import Finding, error, render_findings, warning
from derive_spec_v2.models.grouping import GroupingsFile
from derive_spec_v2.models.handoff import is_handed_off, resolve_run_dir
from derive_spec_v2.models.rules import RuleCatalog, folded_still_confirmed
from derive_spec_v2.models.state import (
    InvocationRecord,
    RunStateDoc,
    SourceSnapshot,
    StageStatus,
    TargetInput,
)
from derive_spec_v2.parity.templates import INTERFACES
from derive_spec_v2.report import REPORT_FILENAME, render_report, write_report
from derive_spec_v2.runner import RunnerUnavailable, get_runner
from derive_spec_v2.state import Journal, StateStore, state_dir
from derive_spec_v2.tracker import TrackerConfig

app = typer.Typer(
    name="ds2",
    help="Autonomous legacy-to-OpenSpec pipeline: extract business rules, group them, "
    "and create OpenSpec proposal packages through any AI coding CLI.",
    no_args_is_help=True,
)

RunnerOpt = typer.Option(
    None,
    "--runner",
    "-r",
    help="AI coding CLI adapter: claude|copilot|codex|gemini|custom "
    "(default: claude; an existing run keeps its recorded runner)",
)
ModelOpt = typer.Option(
    None, "--model", "-m", help="model override for the runner (an existing run keeps its recorded model)"
)
JsonOpt = typer.Option(
    None,
    "--json/--no-json",
    help="machine-readable output (default: output.json in derive-spec.yaml, else off)",
)
ConfigOpt = typer.Option(
    None,
    "--config",
    help="path to derive-spec.yaml (default: the nearest one at or above the working directory)",
)
OutputOpt = typer.Option(
    None, "--output", "-o", help="output workspace dir (default: output_dir, else ./derived-specs/<system>)"
)
ResumeOpt = typer.Option(None, "--resume", help="continue the existing run (default: run.resume)")


# ---------------------------------------------------------------------------
# shared plumbing


def _emit(payload: dict, findings: list[Finding], *, as_json: bool, exit_code: int = 0) -> None:
    if as_json:
        typer.echo(json.dumps(payload | {"findings": [f.to_dict() for f in findings]}, indent=1))
    else:
        if findings:
            typer.echo(render_findings(findings))
            typer.echo("")
        typer.echo(json.dumps(payload, indent=1, default=str))
    raise typer.Exit(exit_code)


def _setup_error(code: str, message: str, *, as_json: bool, payload: dict | None = None) -> NoReturn:
    """A setup error: exit 2 — under --json a payload on stdout whose findings name it."""
    if as_json:
        _emit(payload or {}, [error(code, message)], as_json=True, exit_code=2)
    typer.echo(f"ERROR {code}: {message}", err=True)
    raise typer.Exit(2)


def _load_config(config_path: Path | None) -> Config:
    if config_path is not None:
        return load_config(config_path)
    found = find_config(Path.cwd())
    return load_config(found) if found else Config()


# add-config-for-every-cli-option (D2): (command, parameter) -> the derive-spec.yaml key its
# flag or argument sets; "*" is every command. `settings` resolves these; the runner, model,
# target, pattern, source and output of the stage commands go through `_prepare`, which
# applies the same flag > file > default rule plus a recorded run's own values (D12, D27).
_STAGES = ("run", "extract", "group", "propose", "resume", "acts draft")
_RUN_DIR_COMMANDS = (
    "group",
    "propose",
    "report",
    "status",
    "resume",
    "parity prepare",
    "parity record",
    "parity status",
    "acts draft",
    "acts record",
    "acts status",
    "sites build",
    "sites status",
    "sites parsers list",
    "sites parsers install",
    "packet build",
    "packet items",
    "packet ingest",
    "packet status",
)
CONFIG_KEYS: dict[tuple[str, str], str] = {
    ("*", "json_output"): "output.json",
    ("run", "source"): "source",
    ("extract", "source"): "source",
    ("tracker init", "source"): "source",
    ("run", "output"): "output_dir",
    ("extract", "output"): "output_dir",
    **{(command, "output"): "output_dir" for command in _RUN_DIR_COMMANDS},
    ("handoff export", "run"): "output_dir",
    ("handoff check", "path"): "output_dir",
    **{(command, "runner"): "runner.type" for command in _STAGES},
    **{(command, "model"): "runner.model" for command in _STAGES},
    ("run", "target_stack"): "target.stack",
    ("run", "target_architecture"): "target.architecture",
    ("run", "pattern"): "extract.module_pattern",
    **{(command, "resume"): "run.resume" for command in ("run", "extract", "group", "propose")},
    ("propose", "only"): "propose.only",
    ("parity prepare", "interface"): "parity.interface",
    **{
        (command, "legacy_database"): "parity.legacy_database" for command in ("parity prepare", "acts draft")
    },
    **{
        (command, "modern_database"): "parity.modern_database" for command in ("parity prepare", "acts draft")
    },
    **{(command, "group"): "packet.group" for command in ("packet build", "packet items")},
    **{(command, "carry_from"): "packet.carry_from" for command in ("packet build", "packet items")},
    ("handoff export", "into"): "handoff.into",
    ("handoff export", "tools"): "handoff.tools",
    ("handoff check", "change"): "handoff.change",
    **{(command, "into"): "skills.into" for command in ("skills install", "skills list")},
    **{(command, "agent"): "skills.agent" for command in ("skills install", "skills list")},
    ("sites status", "file"): "sites.file",
    ("sites status", "show_all"): "sites.all",
    **{(f"tracker {name}", "home"): "tracker.home" for name in ("init", "build", "health", "watch")},
    **{
        (f"tracker {name}", "stall_minutes"): "tracker.stall_minutes" for name in ("build", "health", "watch")
    },
    ("tracker watch", "interval"): "tracker.interval",
    ("tracker watch", "once"): "tracker.once",
    ("tracker watch", "until_done"): "tracker.until_done",
}

_DESTRUCTIVE = "a file would repeat it on every invocation, and the harm is done before a warning is read"
_ONE_ITEM = "names one action on one item; a file value would give the same answer to whatever item is next"
_REQUIRED_FIRST = "required: the required arguments after it cannot follow an optional one"
# D6: the arguments with no config key, and why (the README prints this list); a key for one
# of them is an unknown key (D7)
COMMAND_LINE_ONLY: dict[tuple[str, str], str] = {
    ("*", "config"): "selects the config file itself",
    **{
        (command, "force"): f"moves an existing run aside (refused on one stage); {_DESTRUCTIVE}"
        for command in ("run", "extract", "group", "propose")
    },
    ("propose", "redraft"): f"deletes a drafted change; {_DESTRUCTIVE}",
    **{
        (command, "stdin"): "a no-op flag: the input is always stdin"
        for command in ("acts record", "parity record", "packet ingest")
    },
    ("packet set", "path"): _REQUIRED_FIRST,
    ("packet set", "key"): _ONE_ITEM,
    ("packet set", "disposition"): _ONE_ITEM,
    ("packet set", "note"): _ONE_ITEM,
    ("sites set", "output"): _REQUIRED_FIRST,
    ("sites set", "selector"): _ONE_ITEM,
    ("sites set", "disposition"): _ONE_ITEM,
    ("sites set", "note"): _ONE_ITEM,
}


def config_key(command: str, param: str) -> str | None:
    """The config key a command's parameter maps to (D2), or None."""
    return CONFIG_KEYS.get((command, param)) or CONFIG_KEYS.get(("*", param))


def settings(command: str, flags: dict[str, Any], cfg: Config) -> dict[str, Any]:
    """Flag over file over default (D1): a flag given on the command line wins; otherwise
    the config's value at the parameter's key, which is the file's when the file sets it
    and the built-in default otherwise (the config models carry the defaults the options
    used to). A flag not given is None, so "not given" is never mistaken for a value."""
    resolved: dict[str, Any] = {}
    for name, value in flags.items():
        if value is None:
            key = config_key(command, name)
            if key is None:
                raise KeyError(f"{command} {name} has no config key")
            value = config_value(cfg, key)
        resolved[name] = value
    return resolved


RUN_DIR = {"output": "OUTPUT"}
RUN_DIR_HELP = " (default: output_dir in derive-spec.yaml)"


def _invocation(
    command: str,
    config_path: Path | None,
    json_flag: bool | None,
    *,
    require: dict[str, str] | None = None,
    **flags: Any,
) -> tuple[Config, bool, SimpleNamespace]:
    """Every command's start (D3): read the config (``--config``, else the nearest
    derive-spec.yaml, else defaults), resolve ``--json`` and the given flags, and refuse a
    required value neither the command line nor the file gives (D4) — all before anything
    is written. ``require`` maps a parameter to the name the command line shows."""
    try:
        cfg = _load_config(config_path)
    except (OSError, ValueError) as exc:
        _setup_error("E_CONFIG", str(exc), as_json=bool(json_flag))
    as_json = bool(settings(command, {"json_output": json_flag}, cfg)["json_output"])
    for name, value in flags.items():  # a flag gets the rule its key has in the file (D10)
        if value is not None and config_key(command, name) in POSITIVE_KEYS and value <= 0:
            _setup_error(
                "E_CONFIG", f"--{name.replace('_', '-')} {POSITIVE_MESSAGE} (got {value})", as_json=as_json
            )
    values = settings(command, flags, cfg)
    for name, shown in (require or {}).items():
        if values[name] is None:
            _setup_error(
                "E_CONFIG",
                f"`ds2 {command}` needs {shown}: give it on the command line, or set "
                f"`{config_key(command, name)}` in derive-spec.yaml",
                as_json=as_json,
            )
    return cfg, as_json, SimpleNamespace(**values)


def _resume_with(force: bool, typed: bool | None, resolved: object) -> bool:
    """`run`/`extract`: a typed --force wins over the file's run.resume (D10) — the file can
    never cancel a start-over typed on the command line. --resume typed beside --force keeps
    the rule it always had (resume)."""
    return bool(typed) if force else bool(resolved)


def _default_output(source: Path) -> Path:
    return Path.cwd() / "derived-specs" / source.name


def _load_state(output: Path, *, as_json: bool) -> RunStateDoc | None:
    """The run's state, or None when it has none; an unreadable one is a setup error."""
    try:
        return StateStore(output).load()
    except (OSError, ValueError) as exc:
        _setup_error("E_CONFIG", f"unreadable run state in {output}: {exc}", as_json=as_json)


def _require_state(output: Path, *, as_json: bool) -> RunStateDoc:
    state = _load_state(output, as_json=as_json)
    if state is None:
        _setup_error(
            "E_CONFIG", f"no run state in {output}", as_json=as_json, payload={"output": str(output)}
        )
    return state


RUNNER_TYPES: tuple[str, ...] = get_args(RunnerType)

# What `ds2 run|extract --force` moves aside (D11): everything the earlier run generated
# or recorded. The filled parity adapters (.derive-spec/parity/) and openspec/config.yaml
# stay where they are; openspec/changes/derive-* is added by glob.
MOVED_ASIDE = (
    ".derive-spec/state.json",
    ".derive-spec/journal.jsonl",
    ".derive-spec/dispositions.json",
    ".derive-spec/carry.json",
    ".derive-spec/parity.json",
    "PIPELINE_REPORT.md",
    "DISPOSITION_PACKET.md",
    "openspec/INDEX.md",
)
PREVIOUS_DIRNAME = "previous"
# the operator's own inputs under analysis/ stay where the new run reads them (like the
# parity adapters): the module map sharding reads, and the authored dependency edges
KEPT_ANALYSIS_INPUTS = frozenset({"topology.json", "depends.json"})


def _move_aside(output: Path, run_id: str) -> Path | None:
    """Move the earlier run's files into ``.derive-spec/previous/<runId>/`` (``-2``,
    ``-3`` when that directory exists), keeping their relative paths, so a forced
    restart starts clean and loses no recorded answer. None when nothing was there."""
    present = [output / rel for rel in MOVED_ASIDE if (output / rel).exists()]
    analysis = output / "analysis"
    if analysis.is_dir():
        present += sorted(p for p in analysis.iterdir() if p.name not in KEPT_ANALYSIS_INPUTS)
    present += sorted((output / "openspec" / "changes").glob("derive-*"))
    if not present:
        return None
    name = re.sub(r"[^A-Za-z0-9._-]", "_", run_id).strip(".") or "run"
    base = state_dir(output) / PREVIOUS_DIRNAME
    dest, suffix = base / name, 1
    while dest.exists():
        suffix += 1
        dest = base / f"{name}-{suffix}"
    for path in present:
        target = dest / path.relative_to(output)
        target.parent.mkdir(parents=True, exist_ok=True)
        path.replace(target)
    return dest


def _frozen_message(output: Path) -> str:
    return (
        f"{output} was handed off (.derive-spec/handoff.json); its changes are frozen as the "
        "handoff baseline and nothing was discarded — re-derive into a new output directory "
        "(--output <new-dir>), or continue with --resume"
    )


def _refuse_stage_force(output: Path, *, as_json: bool) -> NoReturn:
    """`ds2 group|propose --force` (D11): one stage cannot be reset — its journal lines
    stay (the journal is append-only). Refused with nothing discarded; a handed-off
    run keeps its E_HANDOFF_FROZEN."""
    out = Path(output).expanduser().resolve()
    if is_handed_off(out):
        _setup_error("E_HANDOFF_FROZEN", _frozen_message(out), as_json=as_json)
    state = _load_state(out, as_json=as_json)
    source = state.source if state is not None else "<src>"
    _setup_error(
        "E_CONFIG",
        "--force cannot reset one stage (the journal is append-only); nothing was discarded. "
        f"`ds2 run {source} --output {out} --force` starts the whole run over (the earlier run "
        f"moves aside under .derive-spec/{PREVIOUS_DIRNAME}/), and `ds2 propose {out} --only <slug> "
        "--redraft` re-drafts one change",
        as_json=as_json,
    )


def _model_name(model: str | None) -> str:
    return model or "the runner's default"


def _pattern_name(pattern: str | None) -> str:
    return repr(pattern) if pattern else "the whole estate"


def _prepare(
    *,
    cfg: Config,
    source: Path | None,
    output: Path | None,
    runner: str | None,
    model: str | None,
    target_stack: str | None,
    target_architecture: Path | None,
    pattern: str | None = None,
    resume: bool,
    force: bool,
    json_output: bool = False,
) -> tuple[Config, Path, Path, Journal, Budgets, RunStateDoc, list[Finding], Path | None]:
    """Resolve runner, state, journal, budgets over the command's loaded config. Setup
    errors exit 2 (a JSON payload under --json) before any run state is written. The last
    element is where `--force` moved an earlier run aside (D11), or None."""
    findings: list[Finding] = []
    # asked for = a flag, or a value the config file itself sets (not a model default);
    # an existing run keeps its recorded runner, model, target inputs, and module
    # pattern unless one is asked for (D12, D27)
    runner_asked = bool(runner) or "type" in cfg.runner.model_fields_set
    model_asked = bool(model) or "model" in cfg.runner.model_fields_set
    pattern_asked = bool(pattern) or "module_pattern" in cfg.extract.model_fields_set
    stack_asked = bool(target_stack) or "stack" in cfg.target.model_fields_set
    architecture_asked = target_architecture is not None or "architecture" in cfg.target.model_fields_set
    if runner:
        if runner not in RUNNER_TYPES:
            _setup_error(
                "E_CONFIG",
                f"unknown runner '{runner}' (one of {'|'.join(RUNNER_TYPES)})",
                as_json=json_output,
            )
        cfg.runner.type = runner  # type: ignore[assignment]
    if model:
        cfg.runner.model = model
    if pattern:
        cfg.extract.module_pattern = pattern
    if target_stack:
        cfg.target.stack = target_stack
    if target_architecture is not None:
        cfg.target.architecture = target_architecture

    if source is None:
        source = cfg.source
    if source is None and output is not None:
        # a stage command over an existing run: the run remembers its source
        remembered = _load_state(Path(output).expanduser().resolve(), as_json=json_output)
        if remembered is not None:
            source = Path(remembered.source)
    if source is None:
        _setup_error("E_CONFIG", "no source repository given (argument or config)", as_json=json_output)
    source = Path(source).expanduser().resolve()
    if output is None:
        output = cfg.output_dir or _default_output(source)
    output = Path(output).expanduser().resolve()

    architecture_md = None
    if cfg.target.architecture is not None:
        try:
            architecture_md = Path(cfg.target.architecture).expanduser().read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            _setup_error("E_CONFIG", f"cannot read --target-architecture: {exc}", as_json=json_output)

    store = StateStore(output)
    existing = _load_state(output, as_json=json_output)
    moved: Path | None = None
    if existing is not None and not resume:
        if force and is_handed_off(output):
            _setup_error("E_HANDOFF_FROZEN", _frozen_message(output), as_json=json_output)
        if not force:
            _setup_error(
                "E_CONFIG",
                f"{output} already holds a run ({existing.runId}); pass --resume to continue it or "
                f"--force to start over (the earlier run moves aside under .derive-spec/{PREVIOUS_DIRNAME}/)",
                as_json=json_output,
            )
        # every check passed: only now does the earlier run move (D11)
        moved = _move_aside(output, existing.runId)
        existing = None

    if existing is None:
        state = RunStateDoc(
            runId=f"run-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}",
            created=datetime.now(UTC).isoformat(timespec="seconds"),
            system=source.name,
            source=str(source),
            outputDir=str(output),
            configSha256="",
            runner=cfg.runner.type,
            model=cfg.runner.model,
            target=TargetInput(stack=cfg.target.stack, architectureMd=architecture_md),
            modulePattern=cfg.extract.module_pattern,
            sourceSnapshot=SourceSnapshot(),
        )
    else:
        state = existing
        # the call hash embeds runner + model: continuing on the recorded pair is what lets
        # the journal replay (a bare `ds2 resume <out>` used to fall back to claude + the
        # CLI's default model, silently re-running every call)
        switched = runner_asked and bool(state.runner) and cfg.runner.type != state.runner
        if not runner_asked and state.runner:
            cfg.runner.type = state.runner  # type: ignore[assignment]
        elif switched:
            findings.append(
                warning("W_CONFIG_CHANGED", f"runner changed: {state.runner} → {cfg.runner.type}")
            )
            state.runner = cfg.runner.type
        if model_asked or switched:
            # a runner switch without a model drops the recorded one: it names the old
            # runner's model, so the new runner gets its own default (D12)
            if cfg.runner.model != state.model:
                findings.append(
                    warning(
                        "W_CONFIG_CHANGED",
                        f"model changed: {_model_name(state.model)} → {_model_name(cfg.runner.model)}",
                    )
                )
                state.model = cfg.runner.model
        else:
            cfg.runner.model = state.model
        # target inputs asked for on an existing run replace the recorded ones; changes
        # already drafted keep their drafts (D12)
        target = state.target or TargetInput()
        if stack_asked and cfg.target.stack != target.stack:
            findings.append(
                warning(
                    "W_CONFIG_CHANGED",
                    f"target stack changed: {target.stack or 'none'} → {cfg.target.stack or 'none'}",
                )
            )
            state.target = target
            target.stack = cfg.target.stack
        if architecture_asked and architecture_md != target.architectureMd:
            given = "a different document" if target.architectureMd else "none"
            findings.append(
                warning(
                    "W_CONFIG_CHANGED",
                    f"target architecture changed: {given} → {cfg.target.architecture or 'none'}",
                )
            )
            state.target = target
            target.architectureMd = architecture_md
        recorded = state.modulePattern or ""
        if pattern_asked:
            if cfg.extract.module_pattern != recorded:
                findings.append(
                    warning(
                        "W_CONFIG_CHANGED",
                        f"module pattern changed: {_pattern_name(recorded)} → "
                        f"{_pattern_name(cfg.extract.module_pattern)}",
                    )
                )
            state.modulePattern = cfg.extract.module_pattern
        else:
            cfg.extract.module_pattern = recorded

    state.configSha256 = cfg.recorded()  # run settings only: the command sections are left out (D9)

    output.mkdir(parents=True, exist_ok=True)
    if existing is None:
        store.save(state)  # resumable from its first second: state exists before any call
    journal = Journal(state_dir(output) / "journal.jsonl")
    budgets = Budgets(cfg.budgets)
    return cfg, source, output, journal, budgets, state, findings, moved


def _runner_for(cfg: Config, *, as_json: bool = False):
    try:
        return get_runner(cfg.runner)
    except ValueError as exc:
        _setup_error("E_CONFIG", str(exc), as_json=as_json)
    except KeyError:  # a runner type outside the vocabulary (a hand-edited state.json)
        _setup_error(
            "E_CONFIG",
            f"unknown runner '{cfg.runner.type}' (one of {'|'.join(RUNNER_TYPES)})",
            as_json=as_json,
        )


def _stage_done(state: RunStateDoc, stage: str, resume: bool) -> bool:
    if not resume:
        return False
    if stage == "extract":
        return state.extract.status is StageStatus.DONE
    if stage == "group":
        return state.group.status is StageStatus.DONE
    return state.propose.status is StageStatus.DONE


def _stopped_by_runner(
    exc: RunnerUnavailable, findings: list[Finding], store: StateStore, state: RunStateDoc
) -> None:
    """The runner could not reach its model: record why (the stop's own code),
    persist the state the stage got to, and leave the stage pending — `ds2
    resume` picks it up."""
    remedy = "raise runner.timeout_s" if exc.code == "E_RUNNER_TIMEOUT" else "fix the runner"
    findings.append(
        error(
            exc.code,
            f"{exc.detail} — stopped with nothing journaled for this call; "
            f"{remedy}, then `ds2 resume {state.outputDir}`",
            element=exc.label or None,
        )
    )
    store.save(state)


def _run_all_stages(
    cfg: Config,
    source: Path,
    output: Path,
    journal: Journal,
    budgets: Budgets,
    state: RunStateDoc,
    resume: bool,
    findings: list[Finding],
    as_json: bool = False,
) -> bool:
    """Run every stage not yet done; True when the runner stopped the run (exit 2)."""
    runner = _runner_for(cfg, as_json=as_json)
    from derive_spec_v2.extract.pipeline import run_extract
    from derive_spec_v2.group import run_group
    from derive_spec_v2.propose.pipeline import run_propose

    store = StateStore(output)
    try:
        if not _stage_done(state, "extract", resume):
            outcome = run_extract(
                source=source,
                output_dir=output,
                cfg=cfg,
                runner=runner,
                journal=journal,
                budgets=budgets,
                state=state,
            )
            findings.extend(outcome.findings)
            store.save(state)
            if outcome.catalog is None and not state.extract.counts:
                state.extract.status = StageStatus.FAILED
                store.save(state)
                return False  # nothing to group
        if not _stage_done(state, "group", resume):
            outcome = run_group(
                source=source,
                output_dir=output,
                cfg=cfg,
                runner=runner,
                journal=journal,
                budgets=budgets,
                state=state,
            )
            findings.extend(outcome.findings)
            store.save(state)
            if outcome.groupings is None:
                state.group.status = StageStatus.FAILED
                store.save(state)
                return False
        if not _stage_done(state, "propose", resume):
            outcome = run_propose(
                source=source,
                output_dir=output,
                cfg=cfg,
                runner=runner,
                journal=journal,
                budgets=budgets,
                state=state,
            )
            findings.extend(outcome.findings)
            store.save(state)
    except RunnerUnavailable as exc:
        _stopped_by_runner(exc, findings, store, state)
        return True
    return False


def _record_invocation(
    state: RunStateDoc, command: str, budgets: Budgets, findings: list[Finding], store: StateStore
) -> None:
    """Persist what this stage invocation spent and reported (additive state fields), so
    PIPELINE_REPORT.md shows every invocation's findings and the run's call total
    whenever it is rendered — at the end of a run, by `ds2 report`, or by a resume."""
    state.calls += budgets.calls
    state.invocations.append(
        InvocationRecord(
            command=command,
            at=datetime.now(UTC).isoformat(timespec="seconds"),
            calls=budgets.calls,
            findings=[finding.to_dict() for finding in findings],
            replayed=dict(budgets.replayed_by_template),
        )
    )
    store.save(state)


def _command_line(
    command: str, *, resume: bool = False, only: str | None = None, redraft: bool = False
) -> str:
    return (
        command
        + (f" --only {only}" if only else "")
        + (" --redraft" if redraft else "")
        + (" --resume" if resume and not redraft else "")
    )


def _cost_by_template(
    by_template: dict[str, dict[str, Any]], state: RunStateDoc
) -> dict[str, dict[str, Any]]:
    """The journal's per-template calls/repairs/cost joined with the replays every
    invocation recorded (D9): what `ds2 status --json` and the report show."""
    replayed: dict[str, int] = {}
    for invocation in state.invocations:
        for template, count in invocation.replayed.items():
            replayed[template] = replayed.get(template, 0) + count
    out: dict[str, dict[str, Any]] = {}
    for template in sorted(set(by_template) | set(replayed)):
        stats = by_template.get(template, {})
        out[template] = {
            "calls": int(stats.get("calls", 0)),
            "replayed": replayed.get(template, 0),
            "repaired": int(stats.get("repaired", 0)),
            "costUsd": round(float(stats.get("costUsd", 0.0)), 4),
            "topErrors": list(stats.get("topErrors", [])),
            "phase": str(stats.get("phase", "")),
        }
    return out


def _report_for(output: Path, state: RunStateDoc) -> str:
    from derive_spec_v2.extract.pipeline import ANALYSIS_SUBDIR
    from derive_spec_v2.group import GROUPINGS_FILENAME, load_catalog

    catalog: RuleCatalog | None = None
    groupings: GroupingsFile | None = None
    try:
        catalog = load_catalog(output)
    except (OSError, ValueError):
        pass
    try:
        groupings = GroupingsFile.model_validate(
            json.loads((output / ANALYSIS_SUBDIR / GROUPINGS_FILENAME).read_text(encoding="utf-8"))
        )
    except (OSError, ValueError):
        pass
    by_template = Journal(state_dir(output) / "journal.jsonl").by_template()
    acts, sites, _findings = _stores_summary(output)
    return render_report(
        state=state,
        catalog=catalog,
        groupings=groupings,
        by_template=_cost_by_template(by_template, state),
        acts=acts,
        sites=sites,
    )


def _stores_summary(output: Path) -> tuple[dict[str, Any] | None, dict[str, Any] | None, list[Finding]]:
    """The acts-and-evidence and decision-site summaries the report and `ds2 status`
    show (D20), read from the stores at render time: None for a store the run does not
    have. An unreadable store is returned as its finding, never as zero counts."""
    from derive_spec_v2.acts.evidence import acts_summary
    from derive_spec_v2.models.disposition import UnreadableStoreError
    from derive_spec_v2.sites import load_sites_run, sites_summary

    out = Path(output).expanduser().resolve()
    acts, findings = acts_summary(out)
    sites = None
    ctx, _refused = load_sites_run(out)
    if ctx is not None:
        try:
            sites = sites_summary(ctx)
        except UnreadableStoreError as exc:
            findings.append(exc.finding)
    return acts, sites, findings


def _exit_code(state: RunStateDoc, findings: list[Finding]) -> int:
    setup_errors = {
        "E_SOURCE_MISSING",
        "E_NO_SHARDS",
        "E_SHARD_CAP",
        "E_OPENSPEC_MISSING",
        "E_CONFIG",
        "E_RUNNER_UNAVAILABLE",
        "E_RUNNER_TIMEOUT",
        "E_EXTRACT_PARTIAL",
    }
    if any(f.level == "error" and f.code in setup_errors for f in findings):
        return 2
    if any(c.status == "gate-failed" for c in state.propose.changes):
        return 1
    if any(f.level == "error" for f in findings):
        return 1
    return 0


# ---------------------------------------------------------------------------
# commands


@app.command()
def version() -> None:
    """Print the derive-spec v2 version."""
    typer.echo(f"ds2 {__version__}")


# -- the parity command group (deterministic skeletons + recorded verdicts) --


parity_app = typer.Typer(help="Parity skeletons, recorded verdicts, and the implementation index.")
app.add_typer(parity_app, name="parity")


# the --interface choices: the harness templates' interfaces, one list (state, http)
ParityInterface = StrEnum("ParityInterface", [(name, name) for name in INTERFACES])


LegacyDatabaseOpt = typer.Option(
    None,
    "--legacy-database",
    help="declare the database name a generated reset may truncate on the legacy side "
    "(parity.legacyDatabase); its URL comes from DS2_PARITY_LEGACY_DB at run time, never from ds2",
)
ModernDatabaseOpt = typer.Option(
    None,
    "--modern-database",
    help="declare the database name a generated reset may truncate on the modernized side "
    "(parity.modernDatabase); its URL comes from DS2_PARITY_MODERN_DB at run time",
)


@parity_app.command("prepare")
def parity_prepare(
    output: Path | None = typer.Argument(
        None, help="run output directory, or a handed-off target" + RUN_DIR_HELP
    ),
    interface: ParityInterface | None = typer.Option(
        None,
        "--interface",
        help="declare what the harness compares: state (the database) or http (responses and the "
        "database); recorded in the workspace's openspec/config.yaml. Default: the recorded "
        "declaration, else the run's (for a target), else state",
    ),
    legacy_database: str | None = LegacyDatabaseOpt,
    modern_database: str | None = ModernDatabaseOpt,
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Generate harness, adapters, per-change skeletons, and the INDEX (zero runner calls).

    Over a handed-off target: rewrite only each active port change's
    parity/scenarios.json from its acceptance entries. An untouched harness set is
    upgraded; an edited one is kept. Exit 0 clean, 1 warnings, 2 errors."""
    from derive_spec_v2.parity import prepare, prepare_target

    # a declaration from the file goes the flag's way: recorded, or refused on a contradiction (D5)
    _cfg, json_output, s = _invocation(
        "parity prepare",
        config,
        json_output,
        require=RUN_DIR,
        output=output,
        interface=interface,
        legacy_database=legacy_database,
        modern_database=modern_database,
    )
    output = s.output
    ctx, findings = _load_parity_run(output)
    if ctx is None:
        _emit({"output": str(output)}, findings, as_json=json_output, exit_code=2)
        return
    declared = str(s.interface) if s.interface is not None else None
    databases = {"legacy": s.legacy_database, "modernized": s.modern_database}
    if ctx.target is not None:
        result = prepare_target(ctx, declared, databases)
    else:
        result = prepare(ctx, declared, databases)
    payload = {
        "interface": result.interface,
        "written": [str(p) for p in result.written],
        "kept": result.kept,
        "findings": [f.to_dict() for f in result.findings],
    }
    if any(f.level == "error" for f in result.findings):
        exit_code = 2
    else:
        exit_code = 1 if result.findings else 0
    _emit(payload, result.findings, as_json=json_output, exit_code=exit_code)


def _load_parity_run(path: Path):
    """The run for a parity command: the directory itself, or the run a
    handed-off target's .derive-spec/run.json names."""
    from derive_spec_v2.parity import load_run

    run_dir, findings = resolve_run_dir(path)
    if run_dir is None:
        return None, findings
    ctx, findings = load_run(run_dir)
    if ctx is not None and run_dir != path:
        ctx.target = path  # pointed at the target: reconcile against it, even if moved
    return ctx, findings


StdinOpt = typer.Option(
    False, "--stdin", help="read the input from stdin (the only input; the documented form)"
)


@parity_app.command("record")
def parity_record(
    output: Path | None = typer.Argument(None, help="run output directory" + RUN_DIR_HELP),
    stdin: bool = StdinOpt,
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Validate harness verdicts from stdin and record them (a handed-off target records into its run)."""
    import sys

    from derive_spec_v2.parity import record_verdicts

    _cfg, json_output, s = _invocation("parity record", config, json_output, require=RUN_DIR, output=output)
    output = s.output
    ctx, findings = _load_parity_run(output)
    if ctx is None:
        _emit({"output": str(output)}, findings, as_json=json_output, exit_code=2)
        return
    recorded, findings = record_verdicts(ctx, sys.stdin.read())
    rejects = [f for f in findings if f.level == "error"]
    _emit(
        {"recorded": recorded, "rejected": len(rejects)},
        findings,
        as_json=json_output,
        exit_code=2 if rejects else (1 if findings else 0),
    )


@parity_app.command("status")
def parity_status_cmd(
    output: Path | None = typer.Argument(None, help="run output directory" + RUN_DIR_HELP),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Verdict coverage per change and the first implementable change (a run or its handed-off target)."""
    from derive_spec_v2.parity import parity_status

    _cfg, json_output, s = _invocation("parity status", config, json_output, require=RUN_DIR, output=output)
    output = s.output
    ctx, findings = _load_parity_run(output)
    if ctx is None:
        _emit({"output": str(output)}, findings, as_json=json_output, exit_code=2)
        return
    status, status_findings = parity_status(ctx)
    if status is None:
        _emit({"output": str(output)}, status_findings, as_json=json_output, exit_code=2)
        return
    _emit(status, status_findings, as_json=json_output, exit_code=1 if status_findings else 0)


# -- target handoff (deterministic; zero runner calls) ------------------------


handoff_app = typer.Typer(
    help="Hand a finished run off into the target repo, and reconcile the target with its run.",
    no_args_is_help=True,
)
app.add_typer(handoff_app, name="handoff")


@handoff_app.command("export")
def handoff_export(
    run: Path | None = typer.Argument(
        None, help="finished, parity-prepared run output directory" + RUN_DIR_HELP
    ),
    into: Path | None = typer.Option(
        None, "--into", help="existing target repo directory to hand off into (default: handoff.into)"
    ),
    tools: str | None = typer.Option(
        None,
        "--tools",
        help="openspec init tool ids (default from the run's runner: claude, codex, gemini, "
        "github-copilot; none for a custom runner)",
    ),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Export a finished run into the target repo as a configured openspec workspace."""
    from derive_spec_v2.handoff import run_handoff

    _cfg, json_output, s = _invocation(
        "handoff export",
        config,
        json_output,
        require={"run": "RUN", "into": "--into"},
        run=run,
        into=into,
        tools=tools,
    )
    outcome = run_handoff(s.run, s.into, tools=s.tools)
    _emit(outcome.payload(), outcome.findings, as_json=json_output, exit_code=outcome.exit_code)


@handoff_app.command("check")
def handoff_check(
    path: Path | None = typer.Argument(
        None, help="a handed-off run, or the target its .derive-spec/run.json links" + RUN_DIR_HELP
    ),
    change: str | None = typer.Option(None, "--change", help="report one port change id only"),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Classify every edit in the target's port changes against the run's frozen copies (writes nothing)."""
    from derive_spec_v2.models.disposition import UnreadableStoreError
    from derive_spec_v2.reconcile import reconcile, resolve_pair

    _cfg, json_output, s = _invocation(
        "handoff check", config, json_output, require={"path": "PATH"}, path=path, change=change
    )
    path, change = s.path, s.change
    pair, findings = resolve_pair(path)
    if pair is None:
        _emit({"path": str(path)}, findings, as_json=json_output, exit_code=2)
        return
    try:
        result = reconcile(pair)
    except UnreadableStoreError as exc:
        _emit({"path": str(path)}, [exc.finding], as_json=json_output, exit_code=2)
        return
    if change is not None and not any(c.change_id == change for c in result.changes):
        _emit(
            {"path": str(path)},
            [error("E_CONFIG", f"no legacy-port change '{change}' in {pair.target}")],
            as_json=json_output,
            exit_code=2,
        )
        return
    findings = [
        finding
        for port in result.changes
        if change is None or port.change_id == change
        for finding in port.findings
    ]
    _emit(result.payload(change), findings, as_json=json_output, exit_code=1 if findings else 0)


# -- the packet command group (optional steering; zero runner calls) --------

acts_app = typer.Typer(help="Drafted acts and legacy evidence: a rule's act as data, run on legacy alone.")
app.add_typer(acts_app, name="acts")


@acts_app.command("draft")
def acts_draft(
    output: Path | None = typer.Argument(
        None, help="run output directory with a completed extraction" + RUN_DIR_HELP
    ),
    runner: str | None = RunnerOpt,
    model: str | None = ModelOpt,
    config: Path | None = ConfigOpt,
    legacy_database: str | None = LegacyDatabaseOpt,
    modern_database: str | None = ModernDatabaseOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Draft each confirmed rule's act as data (optional; never part of `ds2 run`)."""
    from derive_spec_v2.acts.pipeline import run_draft
    from derive_spec_v2.group import partial_finding
    from derive_spec_v2.parity import declare_databases, resolve_databases

    cfg, json_output, s = _invocation(
        "acts draft",
        config,
        json_output,
        require=RUN_DIR,
        output=output,
        legacy_database=legacy_database,
        modern_database=modern_database,
    )
    legacy_database, modern_database = s.legacy_database, s.modern_database
    out = Path(s.output).expanduser().resolve()
    _require_state(out, as_json=json_output)
    catalog = _run_catalog(out)
    if catalog is None:
        _setup_error(
            "E_CONFIG",
            f"no readable catalog in {out}; `ds2 acts draft` needs a completed extraction",
            as_json=json_output,
        )
    if (partial := partial_finding(catalog, out)) is not None:  # before any call, before any write
        _emit({"output": str(out)}, [partial], as_json=json_output, exit_code=2)
    databases, refused = resolve_databases(out, {"legacy": legacy_database, "modernized": modern_database})
    if databases is None:  # a contradicting or malformed declaration: before any call, before any write
        _emit({"output": str(out)}, refused, as_json=json_output, exit_code=2)
    cfg, _src, out, journal, budgets, state, findings, _moved = _prepare(
        cfg=cfg,
        source=None,
        output=out,
        runner=runner,
        model=model,
        target_stack=None,
        target_architecture=None,
        resume=True,
        force=False,
        json_output=json_output,
    )
    runner_obj = _runner_for(cfg, as_json=json_output)
    store = StateStore(out)
    if legacy_database or modern_database:
        declare_databases(out, databases)
    outcome = run_draft(
        source=Path(state.source),
        output_dir=out,
        cfg=cfg,
        runner=runner_obj,
        journal=journal,
        budgets=budgets,
        state=state,
        catalog=catalog,
    )
    findings.extend(outcome.findings)
    payload: dict[str, Any] = {**outcome.counts, "written": [str(path) for path in outcome.written]}
    exit_code = 1 if findings else 0
    if (stop := outcome.stopped) is not None:
        remedy = "raise runner.timeout_s" if stop.code == "E_RUNNER_TIMEOUT" else "fix the runner"
        findings.append(
            error(
                stop.code,
                f"{stop.detail} — stopped with nothing journaled for this call; the acts already "
                f"answered were written; {remedy}, then `ds2 acts draft {out}`",
                element=stop.label or None,
            )
        )
        payload["stopped"] = "runner unavailable"
        exit_code = 2
    _record_invocation(state, "acts draft", budgets, findings, store)
    _emit(payload, findings, as_json=json_output, exit_code=exit_code)


@acts_app.command("record")
def acts_record(
    output: Path | None = typer.Argument(
        None, help="run output directory, or its handed-off target" + RUN_DIR_HELP
    ),
    stdin: bool = StdinOpt,
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Validate harness evidence from stdin and record it (ds2 never runs the harness or legacy)."""
    import sys

    from derive_spec_v2.acts.evidence import load_context, record_evidence

    _cfg, json_output, s = _invocation("acts record", config, json_output, require=RUN_DIR, output=output)
    output = s.output
    ctx, findings = load_context(Path(output).expanduser().resolve())
    if ctx is None:
        _emit({"output": str(output)}, findings, as_json=json_output, exit_code=2)
        return
    recorded, findings = record_evidence(ctx, sys.stdin.read())
    rejects = [f for f in findings if f.level == "error"]
    _emit(
        {"recorded": recorded, "rejected": len(rejects)},
        findings,
        as_json=json_output,
        exit_code=2 if rejects else (1 if findings else 0),
    )


@acts_app.command("status")
def acts_status_cmd(
    output: Path | None = typer.Argument(
        None, help="run output directory, or its handed-off target" + RUN_DIR_HELP
    ),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Per rule: its act and its current legacy, coverage and mutation evidence (writes nothing)."""
    from derive_spec_v2.acts.evidence import acts_status, load_context

    _cfg, json_output, s = _invocation("acts status", config, json_output, require=RUN_DIR, output=output)
    output = s.output
    ctx, findings = load_context(Path(output).expanduser().resolve())
    if ctx is None:
        _emit({"output": str(output)}, findings, as_json=json_output, exit_code=2)
        return
    status, status_findings = acts_status(ctx)
    if status is None:
        _emit({"output": str(output)}, status_findings, as_json=json_output, exit_code=2)
        return
    _emit(status, status_findings, as_json=json_output, exit_code=1 if status_findings else 0)


sites_app = typer.Typer(
    help="The decision-site inventory: every branch, raise and route in the mined code, cited or not."
)
app.add_typer(sites_app, name="sites")


def _load_sites_run(output: Path, *, as_json: bool):  # noqa: ANN202
    from derive_spec_v2.sites import load_sites_run

    out = Path(output).expanduser().resolve()
    ctx, findings = load_sites_run(out)
    if ctx is None:
        _emit({"output": str(out)}, findings, as_json=as_json, exit_code=2)
    return ctx


@sites_app.command("build")
def sites_build(
    output: Path | None = typer.Argument(
        None, help="run output directory with a completed extraction" + RUN_DIR_HELP
    ),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """List every decision site in the files the run mined (deterministic; zero runner calls)."""
    from derive_spec_v2.sites import build_sites

    cfg, json_output, s = _invocation("sites build", config, json_output, require=RUN_DIR, output=output)
    ctx = _load_sites_run(s.output, as_json=json_output)
    inventory, findings = build_sites(ctx, cfg)
    if inventory is None:
        _emit({"output": str(ctx.output_dir)}, findings, as_json=json_output, exit_code=2)
        return
    payload = {
        "sites": len(inventory.sites),
        "files": inventory.files,
        "uninventoried": inventory.uninventoried,
        "byFinder": inventory.byFinder,
        "parsers": {language: record.model_dump() for language, record in (inventory.parsers or {}).items()},
        "written": [str(ctx.output_dir / "analysis" / "sites.json")],
    }
    _emit(payload, findings, as_json=json_output, exit_code=1 if findings else 0)


@sites_app.command("set")
def sites_set(
    output: Path = typer.Argument(..., help="run output directory"),
    selector: str = typer.Argument(..., help="a site id, a file path, or file:first-last"),
    disposition: str = typer.Argument(..., help="not-a-rule (needs --note) or open (withdraws it)"),
    note: str | None = typer.Option(None, "--note", help="why these sites are not business rules"),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Mark the sites a selector covers as not rules, or withdraw that."""
    from derive_spec_v2.sites import set_site_disposition

    _cfg, json_output, _s = _invocation("sites set", config, json_output)
    ctx = _load_sites_run(output, as_json=json_output)
    payload, findings = set_site_disposition(ctx, selector, disposition, note)
    if payload is None:
        _emit({"selector": selector}, findings, as_json=json_output, exit_code=2)
        return
    _emit(payload, findings, as_json=json_output, exit_code=1 if findings else 0)


@sites_app.command("status")
def sites_status_cmd(
    output: Path | None = typer.Argument(None, help="run output directory" + RUN_DIR_HELP),
    file: str | None = typer.Option(None, "--file", help="report only files matching this glob"),
    show_all: bool | None = typer.Option(None, "--all", help="list every open site (default: the first 50)"),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """What extraction has not accounted for: cited, not-a-rule and open sites (writes nothing)."""
    from derive_spec_v2.sites import sites_status

    _cfg, json_output, s = _invocation(
        "sites status", config, json_output, require=RUN_DIR, output=output, file=file, show_all=show_all
    )
    ctx = _load_sites_run(s.output, as_json=json_output)
    payload, findings = sites_status(ctx, file_glob=s.file, show_all=bool(s.show_all))
    if payload is None:
        _emit({"output": str(ctx.output_dir)}, findings, as_json=json_output, exit_code=2)
        return
    # exit 1 only while a site is open; a stale selector or an uninventoried file still warns
    _emit(payload, findings, as_json=json_output, exit_code=1 if payload["open"] else 0)


class _ListByDefault(typer.core.TyperGroup):
    """`ds2 sites parsers <run>` means `ds2 sites parsers list <run>`."""

    def parse_args(self, ctx: Any, args: list[str]) -> list[str]:
        if not args or (args[0] not in self.commands and args[0] not in ("--help", "-h")):
            args = ["list", *args]
        return super().parse_args(ctx, args)


parsers_app = typer.Typer(
    cls=_ListByDefault,
    help="The tree-sitter grammars a run's languages use: list them (default) or install the missing ones.",
)
sites_app.add_typer(parsers_app, name="parsers")


@parsers_app.command("list")
def sites_parsers_list(
    output: Path | None = typer.Argument(None, help="run output directory" + RUN_DIR_HELP),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Each language the run mined: its finder, its grammar and whether it is installed (writes nothing)."""
    from derive_spec_v2.sites.parsers import parsers_report

    _cfg, json_output, s = _invocation(
        "sites parsers list", config, json_output, require=RUN_DIR, output=output
    )
    ctx = _load_sites_run(s.output, as_json=json_output)
    payload, findings = parsers_report(ctx)
    _emit(payload, findings, as_json=json_output, exit_code=1 if findings else 0)


@parsers_app.command("install")
def sites_parsers_install(
    output: Path | None = typer.Argument(None, help="run output directory" + RUN_DIR_HELP),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Install the missing pinned grammars of the run's on-demand languages into ds2's interpreter."""
    from derive_spec_v2.sites.parsers import install_parsers

    _cfg, json_output, s = _invocation(
        "sites parsers install", config, json_output, require=RUN_DIR, output=output
    )
    ctx = _load_sites_run(s.output, as_json=json_output)
    payload, findings = install_parsers(ctx)
    _emit(payload, findings, as_json=json_output, exit_code=1 if findings else 0)


packet_app = typer.Typer(help="Optional product steering: keep/change/skip per rule, recorded and followed.")
app.add_typer(packet_app, name="packet")


@packet_app.command("build")
def packet_build(
    output: Path | None = typer.Argument(None, help="run output directory" + RUN_DIR_HELP),
    group: str | None = typer.Option(None, "--group", help="limit the packet to one group slug"),
    carry_from: Path | None = typer.Option(
        None,
        "--carry-from",
        help="a prior run of the same legacy code: offer its answers back, matched by citation",
    ),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Generate the disposition packet for a grouped run (after group, before propose)."""
    from derive_spec_v2.models.carry import CarryPlan, load_carry, write_carry
    from derive_spec_v2.packet import PACKET_FILENAME, build_packet, prefill
    from derive_spec_v2.packet.carry import after_propose_findings, build_carry
    from derive_spec_v2.textio import write_text_atomic

    _cfg, json_output, s = _invocation(
        "packet build",
        config,
        json_output,
        require=RUN_DIR,
        output=output,
        group=group,
        carry_from=carry_from,
    )
    output, group, carry_from = Path(s.output), s.group, s.carry_from

    carry_findings: list[Finding] = []
    plan: CarryPlan | None = None
    if carry_from is not None:
        plan, carry_findings = build_carry(Path(carry_from).expanduser(), output)
        if plan is None:
            _emit({"output": str(output)}, carry_findings, as_json=json_output, exit_code=2)
            return
    markdown, findings = build_packet(output, group, plan)
    if markdown is None:  # the match table is recorded only with the packet it was built for
        _emit({"output": str(output)}, carry_findings + findings, as_json=json_output, exit_code=2)
        return
    if plan is not None:
        write_carry(output, plan)
        carry_findings += after_propose_findings(output, {i.ruleId for i in plan.items if i.answers()})
    path = output / PACKET_FILENAME
    write_text_atomic(path, markdown)
    payload: dict = {"packet": str(path), "groups": None if group else "all"}
    if plan is None:
        plan = load_carry(output)
    if plan is not None:
        payload["carry"] = {
            "from": plan.fromRun,
            "fromRunId": plan.fromRunId,
            "items": len(plan.items),
            "agreed": sum(1 for item in plan.items if prefill(item)[0]),
            "conflicting": sum(1 for item in plan.items if len({s.disposition for s in item.answers()}) > 1),
            "flagged": sum(1 for item in plan.items if any(s.judgment for s in item.sources)),
            "unmatched": len(plan.unmatched),
        }
    all_findings = carry_findings + findings
    _emit(payload, all_findings, as_json=json_output, exit_code=1 if all_findings else 0)


@packet_app.command("items")
def packet_items_command(
    output: Path | None = typer.Argument(None, help="run output directory" + RUN_DIR_HELP),
    group: str | None = typer.Option(None, "--group", help="limit the items to one group slug"),
    carry_from: Path | None = typer.Option(
        None,
        "--carry-from",
        help="a prior run of the same legacy code: offer its answers back, matched by citation",
    ),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """The packet's questions as data (what `packet build` would list); writes no packet."""
    from derive_spec_v2.models.carry import CarryPlan, write_carry
    from derive_spec_v2.packet import packet_items
    from derive_spec_v2.packet.carry import after_propose_findings, build_carry

    _cfg, json_output, s = _invocation(
        "packet items",
        config,
        json_output,
        require=RUN_DIR,
        output=output,
        group=group,
        carry_from=carry_from,
    )
    output, group, carry_from = Path(s.output), s.group, s.carry_from

    carry_findings: list[Finding] = []
    plan: CarryPlan | None = None
    if carry_from is not None:
        plan, carry_findings = build_carry(Path(carry_from).expanduser(), output)
        if plan is None:
            _emit({"output": str(output)}, carry_findings, as_json=json_output, exit_code=2)
            return
    payload, findings = packet_items(output, group, plan)
    if payload is None:
        _emit({"output": str(output)}, carry_findings + findings, as_json=json_output, exit_code=2)
        return
    if plan is not None:  # the match table is the product of --carry-from, as with packet build
        write_carry(output, plan)
        carry_findings += after_propose_findings(output, {i.ruleId for i in plan.items if i.answers()})
    all_findings = carry_findings + findings
    if json_output:
        _emit(payload, all_findings, as_json=True, exit_code=1 if all_findings else 0)
        return
    lines = [f"{payload['counts']['items']} item(s) in {payload['scope']}:"]
    for item in payload["items"]:
        answer = item["disposition"]["disposition"] if item["disposition"] else "unanswered"
        lines.append(f"  {item['key']} [{item['group']}] {item['name']} — {answer}")
        lines.extend(f"      {label}" for label in item["labels"])
        if item["evidence"] and item["evidence"].get("legacy"):
            lines.append(f"      legacy check: {item['evidence']['legacy']}")
    lines.append(f"{payload['counts']['clean']} clean rule(s) share each group's bulk question.")
    if all_findings:
        lines += ["", render_findings(all_findings)]
    typer.echo("\n".join(lines))
    raise typer.Exit(1 if all_findings else 0)


@packet_app.command("ingest")
def packet_ingest(
    output: Path | None = typer.Argument(None, help="run output directory" + RUN_DIR_HELP),
    stdin: bool = StdinOpt,
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Validate an answered packet from stdin and record the dispositions."""
    import sys

    from derive_spec_v2.group import load_catalog, partial_finding
    from derive_spec_v2.models.disposition import UnreadableStoreError, append_entries, load_store
    from derive_spec_v2.packet import attach_carried_from, parse_packet

    _cfg, json_output, s = _invocation("packet ingest", config, json_output, require=RUN_DIR, output=output)
    output = Path(s.output)

    try:
        catalog = load_catalog(output)
    except (OSError, ValueError) as exc:
        _emit(
            {"output": str(output)},
            [error("E_CONFIG", f"no readable catalog: {exc}")],
            as_json=json_output,
            exit_code=2,
        )
        return
    if (partial := partial_finding(catalog, output)) is not None:  # no ids to answer yet
        _emit({"recorded": 0}, [partial], as_json=json_output, exit_code=2)
        return
    try:
        load_store(output)  # never append over a store that cannot be read (D15)
    except UnreadableStoreError as exc:
        _emit({"recorded": 0}, [exc.finding], as_json=json_output, exit_code=2)
        return
    known = {rule.ruleId or "" for rule in catalog.confirmed}
    text = sys.stdin.read()
    entries, findings = parse_packet(text, known)
    stamped = attach_carried_from(output, entries)  # lineage from the stored match table, not packet text
    if entries:
        append_entries(output, entries)
    from derive_spec_v2.packet.carry import after_propose_findings

    late = after_propose_findings(output, {entry.ruleId for entry in stamped})
    _emit(
        {"recorded": len(entries), "rejected": len(findings)},
        findings + late,
        as_json=json_output,
        exit_code=2 if findings else (1 if late else 0),
    )


@packet_app.command("set")
def packet_set(
    path: Path = typer.Argument(..., help="run output directory, or its handed-off target"),
    key: str = typer.Argument(..., help="rule id or hand key (<change-id>/hN)"),
    disposition: str = typer.Argument(..., help="keep | change | skip | not-sure"),
    note: str = typer.Option("", "--note", help="recorded word for word; required for change and skip"),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Record one disposition without a packet round-trip (provenance: set)."""
    from derive_spec_v2.packet import set_disposition

    _cfg, json_output, _s = _invocation("packet set", config, json_output)

    run_dir, findings = resolve_run_dir(path)
    if run_dir is None:
        _emit({"path": str(path)}, findings, as_json=json_output, exit_code=2)
        return
    entry, findings = set_disposition(
        run_dir, key, disposition, note, target=path if run_dir != path else None
    )
    if entry is None:
        _emit({"recorded": 0}, findings, as_json=json_output, exit_code=2)
        return
    _emit({"recorded": 1, "entry": entry.model_dump()}, [], as_json=json_output)


@packet_app.command("status")
def packet_status_cli(
    output: Path | None = typer.Argument(None, help="run output directory" + RUN_DIR_HELP),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Calls needed, decided, open, and stale ids — per group."""
    from derive_spec_v2.packet import packet_status

    _cfg, json_output, s = _invocation("packet status", config, json_output, require=RUN_DIR, output=output)
    output = Path(s.output)
    status, findings = packet_status(output)
    if status is None:
        _emit({"output": str(output)}, findings, as_json=json_output, exit_code=2)
        return
    _emit(status, findings, as_json=json_output)


# -- the skills command group (operator skills over this CLI; add-ds2-skills, add-copilot-cli-skills) --

skills_app = typer.Typer(
    help="Install and list the operator skills that walk the pipeline (Claude Code, GitHub Copilot CLI)."
)
app.add_typer(skills_app, name="skills")

IntoSkillsOpt = typer.Option(
    None,
    "--into",
    help="the workspace that holds the skills (default: skills.into, else the working dir)",
)
AgentSkillsOpt = typer.Option(
    None,
    "--agent",
    help="which agent runs the skills: claude (.claude/skills), copilot (.github/skills) or both "
    "(default: skills.agent, else the agents the workspace already holds copies for, else copilot)",
)


def _skills_targets(command: str, config: Path | None, json_output: bool | None, into, agent):  # noqa: ANN001, ANN202
    """(json, workspace, targets, findings) for a skills command; exits 2 on a bad agent or
    an unreadable record."""
    from derive_spec_v2.skills import AGENT_CHOICES, UnreadableRecord, load_record, resolve_agent

    _cfg, json_output, s = _invocation(command, config, json_output, into=into, agent=agent)
    target = Path(s.into) if s.into is not None else Path.cwd()
    if s.agent is not None and s.agent not in AGENT_CHOICES:
        _setup_error(
            "E_CONFIG", f"unknown agent '{s.agent}' (one of {'|'.join(AGENT_CHOICES)})", as_json=json_output
        )
    try:
        record = load_record(target) if target.is_dir() else {}
    except UnreadableRecord as exc:
        _emit({"into": str(target)}, [exc.finding], as_json=json_output, exit_code=2)
        raise typer.Exit(2) from None
    targets, findings = resolve_agent(agent, s.agent, record)
    return json_output, target, targets, findings


@skills_app.command("install")
def skills_install(
    into: Path | None = IntoSkillsOpt,
    agent: str | None = AgentSkillsOpt,
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Write the ds2 skills for the chosen agent (.claude/skills, .github/skills); an edited copy is kept."""
    from derive_spec_v2.skills import LOCATIONS, install

    json_output, target, targets, chosen = _skills_targets("skills install", config, json_output, into, agent)
    outcome = install(target, targets)
    outcome.findings[:0] = chosen if target.is_dir() else []
    code = outcome.exit_code
    if json_output:
        _emit(outcome.payload(), outcome.findings, as_json=True, exit_code=code)
        return
    lines = [f"skills in {', '.join(str(target / LOCATIONS[a]) for a in targets)}:"]
    lines += [f"  wrote     {rel}" for rel in outcome.written]
    lines += [f"  kept      {rel} (edited)" for rel in outcome.kept]
    lines += [f"  unchanged {rel}" for rel in outcome.unchanged]
    if outcome.findings:
        lines += ["", render_findings(outcome.findings)]
    typer.echo("\n".join(lines))
    raise typer.Exit(code)


@skills_app.command("list")
def skills_list(
    into: Path | None = IntoSkillsOpt,
    agent: str | None = AgentSkillsOpt,
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """The shipped skills in pipeline order and, under a workspace, each agent's copy and its state."""
    from derive_spec_v2.skills import CHAIN, UnreadableRecord, choice_of, copies, descriptions

    json_output, target, targets, findings = _skills_targets("skills list", config, json_output, into, agent)
    try:
        found = copies(target, targets)
    except UnreadableRecord as exc:
        _emit({"into": str(target)}, [exc.finding], as_json=json_output, exit_code=2)
        return
    described = descriptions()
    skills = [
        {
            "name": name,
            "role": "chain" if name in CHAIN else "companion",
            # D7: the first targeted agent's copy, as before; every copy is in `copies`
            "state": next((c["state"] for c in rows if c["agent"] in targets), None),
            "copies": rows,
            "description": described[name],
        }
        for name, rows in found.items()
    ]
    payload = {"into": str(target), "agent": choice_of(targets), "skills": skills}
    code = 1 if findings else 0
    if json_output:
        _emit(payload, findings, as_json=True, exit_code=code)
        return
    lines = [f"ds2 skills in {target} (agent: {payload['agent']}):"]
    for skill in skills:
        states = ", ".join(f"{c['agent']}: {c['state'] or '-'}" for c in skill["copies"]) or "-"
        lines.append(f"  {skill['name']:<18} {skill['role']:<9} {states}")
    if findings:
        lines += ["", render_findings(findings)]
    typer.echo("\n".join(lines))
    raise typer.Exit(code)


# -- the tracker command group (deterministic; zero runner calls) ------------

tracker_app = typer.Typer(help="Estate-scoped coverage rollup across discovered runs.")
app.add_typer(tracker_app, name="tracker")

HomeOpt = typer.Option(
    None,
    "--home",
    help="tracker home (default: tracker.home in derive-spec.yaml, else ./derived-specs/tracker)",
)
StallOpt = typer.Option(
    None,
    "--stall-minutes",
    help="flag a run whose stages are not done and whose newest checkpoint/state write is older than "
    "this (default: tracker.stall_minutes, else 15)",
)


def _tracker_context(home: Path | None) -> tuple[Path, TrackerConfig | None, list[Finding]]:
    from derive_spec_v2.tracker import DEFAULT_HOME as _default
    from derive_spec_v2.tracker import TOML_FILENAME, read_tracker_toml

    home_path = Path(home) if home else _default
    config, findings = read_tracker_toml(home_path / TOML_FILENAME)
    return home_path, config, findings


@tracker_app.command("init")
def tracker_init(
    source: Path | None = typer.Argument(
        None, help="legacy repository the tracker watches (default: source in derive-spec.yaml)"
    ),
    home: Path | None = HomeOpt,
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Write the tracker home; seed features from top-level source directories."""
    from derive_spec_v2.textio import write_text_atomic
    from derive_spec_v2.tracker import DEFAULT_HOME, TOML_FILENAME, render_tracker_toml, seed_features

    _cfg, json_output, s = _invocation(
        "tracker init", config, json_output, require={"source": "SOURCE"}, source=source, home=home
    )
    home = s.home
    source = Path(s.source).expanduser().resolve()
    if not source.is_dir():
        _setup_error(
            "E_SOURCE_MISSING",
            f"{source} does not exist",
            as_json=json_output,
            payload={"source": str(source)},
        )
    home_path = Path(home).expanduser() if home else DEFAULT_HOME
    home_path.mkdir(parents=True, exist_ok=True)
    toml_path = home_path / TOML_FILENAME
    kept = toml_path.is_file()
    if not kept:
        write_text_atomic(toml_path, render_tracker_toml(source, seed_features(source)))
    payload = {
        "home": str(home_path),
        "trackerToml": "kept (already edited)" if kept else "written (seeded)",
        "features": [f.name for f in seed_features(source)],
    }
    _emit(payload, [], as_json=json_output)


@tracker_app.command("build")
def tracker_build(
    home: Path | None = HomeOpt,
    stall_minutes: float | None = StallOpt,
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Rollup across discovered runs; write STATUS.md, feature pages, tracker.json."""
    from derive_spec_v2.tracker import build_rollup, discover_runs, health_findings
    from derive_spec_v2.tracker.views import write_views

    _cfg, json_output, s = _invocation(
        "tracker build", config, json_output, home=home, stall_minutes=stall_minutes
    )
    home, stall_minutes = s.home, s.stall_minutes

    home_path, config, findings = _tracker_context(home)
    if config is None:
        _emit({"home": str(home_path)}, findings, as_json=json_output, exit_code=2)
        return
    runs = discover_runs(home_path.parent)
    result = build_rollup(config, runs, stall_minutes=stall_minutes)
    lint = health_findings(result)
    result.health = lint  # STATUS.md carries the full lint; build still exits 0
    written = write_views(home_path, result)
    payload = {
        "home": str(home_path),
        "runs": len(runs),
        "includedRuns": sum(1 for r in runs if r.included),
        "items": len(result.items),
        "health": len(lint),
        "anomalies": len(result.anomalies),
        "written": [str(p) for p in written],
    }
    _emit(payload, lint, as_json=json_output, exit_code=0)


@tracker_app.command("health")
def tracker_health(
    home: Path | None = HomeOpt,
    stall_minutes: float | None = StallOpt,
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """The staleness lint; exits 1 when any warning is reported."""
    from derive_spec_v2.tracker import build_rollup, discover_runs, health_findings

    _cfg, json_output, s = _invocation(
        "tracker health", config, json_output, home=home, stall_minutes=stall_minutes
    )
    home, stall_minutes = s.home, s.stall_minutes

    home_path, config, findings = _tracker_context(home)
    if config is None:
        _emit({"home": str(home_path)}, findings, as_json=json_output, exit_code=2)
        return
    runs = discover_runs(home_path.parent)
    result = build_rollup(config, runs, stall_minutes=stall_minutes)
    lint = health_findings(result)
    payload = {
        "home": str(home_path),
        "warnings": len(lint),
        "runs": len(runs),
        "items": len(result.items),
    }
    _emit(payload, lint, as_json=json_output, exit_code=1 if lint else 0)


@tracker_app.command("watch")
def tracker_watch(
    home: Path | None = HomeOpt,
    interval: float | None = typer.Option(
        None, "--interval", help="seconds between polls (default: tracker.interval, else 5)"
    ),
    stall_minutes: float | None = StallOpt,
    once: bool | None = typer.Option(None, "--once", help="one pass, then exit"),
    until_done: bool | None = typer.Option(
        None,
        "--until-done",
        help="exit after the rebuild in which every included run's propose is done or a stage failed",
    ),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Rebuild the views whenever a discovered run changes (polling; zero runner calls)."""
    from derive_spec_v2.tracker.watch import watch

    _cfg, json_output, s = _invocation(
        "tracker watch",
        config,
        json_output,
        home=home,
        interval=interval,
        stall_minutes=stall_minutes,
        once=once,
        until_done=until_done,
    )
    home, interval, stall_minutes = s.home, s.interval, s.stall_minutes
    once, until_done = bool(s.once), bool(s.until_done)

    home_path, config, findings = _tracker_context(home)
    if config is None:
        _emit({"home": str(home_path)}, findings, as_json=json_output, exit_code=2)
        return
    outcome = watch(
        home_path,
        config,
        interval=interval,
        stall_minutes=stall_minutes,
        once=once,
        until_done=until_done,
        emit=(lambda _line: None) if json_output else typer.echo,
    )
    payload = {
        "home": str(home_path),
        "passes": outcome.passes,
        "rebuilds": outcome.rebuilds,
        "stopped": outcome.stopped,
        "lines": outcome.lines,
    }
    _emit(payload, outcome.findings, as_json=json_output, exit_code=0)


@app.command()
def doctor(
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Check the environment: python, openspec CLI, runner CLIs, config."""
    cfg, json_output, _s = _invocation("doctor", config, json_output)
    findings, report = run_doctor(cfg)
    _emit(
        report,
        findings,
        as_json=json_output,
        exit_code=0 if not any(f.level == "error" for f in findings) else 1,
    )


@app.command()
def run(
    source: Path | None = typer.Argument(None, help="legacy repository to derive specs from"),
    output: Path | None = OutputOpt,
    runner: str | None = RunnerOpt,
    model: str | None = ModelOpt,
    target_stack: str | None = typer.Option(
        None, "--target-stack", help="target stack for the setup/scaffolding package"
    ),
    target_architecture: Path | None = typer.Option(
        None, "--target-architecture", help="markdown file with the target architecture"
    ),
    pattern: str | None = typer.Option(
        None, "--pattern", "-p", help="slice the estate: glob matched against shard names and file paths"
    ),
    config: Path | None = ConfigOpt,
    resume: bool | None = typer.Option(
        None, "--resume", help="continue an existing run in the output dir (default: run.resume)"
    ),
    force: bool = typer.Option(
        False,
        "--force",
        help="start over: the existing run's outputs move aside into .derive-spec/previous/<runId>/",
    ),
    json_output: bool | None = JsonOpt,
) -> None:
    """The full pipeline: extract → group → propose → report (autonomous)."""
    cfg, json_output, s = _invocation("run", config, json_output, resume=resume)
    resume = _resume_with(force, resume, s.resume)
    cfg, src, out, journal, budgets, state, findings, moved = _prepare(
        cfg=cfg,
        source=source,
        output=output,
        runner=runner,
        model=model,
        target_stack=target_stack,
        target_architecture=target_architecture,
        pattern=pattern,
        resume=resume,
        force=force,
        json_output=json_output,
    )
    stopped = _run_all_stages(cfg, src, out, journal, budgets, state, resume, findings, as_json=json_output)
    _record_invocation(state, _command_line("run", resume=resume), budgets, findings, StateStore(out))
    write_report(out, _report_for(out, state))
    payload = {
        "runId": state.runId,
        "system": state.system,
        "output": str(out),
        "stages": {
            "extract": state.extract.status.value,
            "group": state.group.status.value,
            "propose": state.propose.status.value,
        },
        "changes": [{"id": c.changeId, "status": c.status} for c in state.propose.changes],
        "outOfScope": state.propose.outOfScope,
        "report": str(out / REPORT_FILENAME),
        "movedAside": str(moved) if moved else None,
    }
    _emit(payload, findings, as_json=json_output, exit_code=2 if stopped else _exit_code(state, findings))


@app.command()
def extract(
    source: Path | None = typer.Argument(None, help="legacy repository"),
    output: Path | None = OutputOpt,
    runner: str | None = RunnerOpt,
    model: str | None = ModelOpt,
    config: Path | None = ConfigOpt,
    resume: bool | None = ResumeOpt,
    force: bool = typer.Option(
        False, "--force", help="start over: the existing run's outputs move aside into .derive-spec/previous/"
    ),
    json_output: bool | None = JsonOpt,
) -> None:
    """Stage A alone: Method-A business-rule extraction."""
    cfg, json_output, s = _invocation("extract", config, json_output, resume=resume)
    resume = _resume_with(force, resume, s.resume)
    cfg, src, out, journal, budgets, state, findings, moved = _prepare(
        cfg=cfg,
        source=source,
        output=output,
        runner=runner,
        model=model,
        target_stack=None,
        target_architecture=None,
        resume=resume,
        force=force,
        json_output=json_output,
    )
    runner_obj = _runner_for(cfg, as_json=json_output)
    from derive_spec_v2.extract.pipeline import run_extract

    store = StateStore(out)
    command = _command_line("extract", resume=resume)

    try:
        outcome = run_extract(
            source=src,
            output_dir=out,
            cfg=cfg,
            runner=runner_obj,
            journal=journal,
            budgets=budgets,
            state=state,
        )
    except RunnerUnavailable as exc:
        _stopped_by_runner(exc, findings, store, state)
        _record_invocation(state, command, budgets, findings, store)
        stopped = {"stopped": "runner unavailable", "movedAside": str(moved) if moved else None}
        _emit(stopped, findings, as_json=json_output, exit_code=2)
    findings.extend(outcome.findings)
    _record_invocation(state, command, budgets, findings, store)
    payload = {
        "mode": outcome.mode,
        "shards": len(outcome.shards),
        "counts": state.extract.counts,
        "movedAside": str(moved) if moved else None,
    }
    _emit(payload, findings, as_json=json_output, exit_code=_exit_code(state, findings))


STAGE_FORCE_HELP = (
    "refused: one stage cannot be reset — use `ds2 run <src> --force` or `propose --only <slug> --redraft`"
)


@app.command()
def group(
    output: Path | None = typer.Argument(
        None, help="output workspace with analysis/rules_result.json" + RUN_DIR_HELP
    ),
    runner: str | None = RunnerOpt,
    model: str | None = ModelOpt,
    config: Path | None = ConfigOpt,
    resume: bool | None = ResumeOpt,
    force: bool = typer.Option(False, "--force", help=STAGE_FORCE_HELP),
    json_output: bool | None = JsonOpt,
) -> None:
    """Stage B alone: bootstrap-first logical grouping."""
    cfg, json_output, s = _invocation(
        "group", config, json_output, require=RUN_DIR, output=output, resume=resume
    )
    output, resume = Path(s.output), bool(s.resume)
    if force:
        _refuse_stage_force(output, as_json=json_output)
    cfg, _src, out, journal, budgets, state, findings, _moved = _prepare(
        cfg=cfg,
        source=None,
        output=output,
        runner=runner,
        model=model,
        target_stack=None,
        target_architecture=None,
        resume=resume,
        force=False,
        json_output=json_output,
    )
    runner_obj = _runner_for(cfg, as_json=json_output)
    from derive_spec_v2.group import run_group

    store = StateStore(out)
    command = _command_line("group", resume=resume)

    try:
        outcome = run_group(
            source=Path(state.source),
            output_dir=out,
            cfg=cfg,
            runner=runner_obj,
            journal=journal,
            budgets=budgets,
            state=state,
        )
    except RunnerUnavailable as exc:
        _stopped_by_runner(exc, findings, store, state)
        _record_invocation(state, command, budgets, findings, store)
        _emit({"stopped": "runner unavailable"}, findings, as_json=json_output, exit_code=2)
    findings.extend(outcome.findings)
    _record_invocation(state, command, budgets, findings, store)
    payload = {"groups": state.group.counts}
    _emit(payload, findings, as_json=json_output, exit_code=_exit_code(state, findings))


@app.command()
def propose(
    output: Path | None = typer.Argument(
        None, help="output workspace with analysis/GROUPINGS.json" + RUN_DIR_HELP
    ),
    runner: str | None = RunnerOpt,
    model: str | None = ModelOpt,
    only: str | None = typer.Option(
        None, "--only", help="propose only this group slug (default: propose.only)"
    ),
    config: Path | None = ConfigOpt,
    resume: bool | None = ResumeOpt,
    force: bool = typer.Option(False, "--force", help=STAGE_FORCE_HELP),
    redraft: bool = typer.Option(
        False,
        "--redraft",
        help="with --only: discard that group's drafted change and draft it again from the current "
        "dispositions (unchanged calls replay from the journal)",
    ),
    json_output: bool | None = JsonOpt,
) -> None:
    """Stage C alone: OpenSpec proposal packages (bootstrap change first)."""
    cfg, json_output, s = _invocation(
        "propose", config, json_output, require=RUN_DIR, output=output, only=only, resume=resume
    )
    typed_only = only
    output, only, resume = Path(s.output), s.only, bool(s.resume)
    if force:
        _refuse_stage_force(output, as_json=json_output)
    if redraft:
        if not typed_only:  # the change to delete is named on the command line, never by the file (D10)
            _emit(
                {},
                [
                    error(
                        "E_CONFIG",
                        "--redraft re-drafts one change: pass --only <slug> on the command line "
                        "(a configured propose.only does not count)",
                    )
                ],
                as_json=json_output,
                exit_code=2,
            )
        if is_handed_off(Path(output).expanduser()):
            _emit(
                {},
                [
                    error(
                        "E_HANDOFF_FROZEN",
                        f"{output} was handed off; its changes are the handoff baseline, never redrafted",
                    )
                ],
                as_json=json_output,
                exit_code=2,
            )
        resume = True
    cfg, _src, out, journal, budgets, state, findings, _moved = _prepare(
        cfg=cfg,
        source=None,
        output=output,
        runner=runner,
        model=model,
        target_stack=None,
        target_architecture=None,
        resume=resume,
        force=False,
        json_output=json_output,
    )
    runner_obj = _runner_for(cfg, as_json=json_output)
    from derive_spec_v2.propose.pipeline import propose_refusal, reset_change, run_propose

    store = StateStore(out)
    command = _command_line("propose", resume=resume, only=only, redraft=redraft)

    # a failed group stage, a partial catalog, or an unknown --only slug: refused
    # before --redraft removes anything, with nothing written
    if (refusal := propose_refusal(state, out, only)) is not None:
        _emit({"changes": []}, [*findings, refusal], as_json=json_output, exit_code=2)
    if redraft and only:
        reset_change(out, state, only)
    try:
        outcome = run_propose(
            source=Path(state.source),
            output_dir=out,
            cfg=cfg,
            runner=runner_obj,
            journal=journal,
            budgets=budgets,
            state=state,
            only=only,
        )
    except RunnerUnavailable as exc:
        _stopped_by_runner(exc, findings, store, state)
        _record_invocation(state, command, budgets, findings, store)
        _emit({"stopped": "runner unavailable"}, findings, as_json=json_output, exit_code=2)
    findings.extend(outcome.findings)
    _record_invocation(state, command, budgets, findings, store)
    payload = {
        "changes": [{"id": c.changeId, "status": c.status} for c in outcome.changes],
        "outOfScope": outcome.outOfScope,
    }
    _emit(payload, findings, as_json=json_output, exit_code=_exit_code(state, findings))


@app.command()
def report(
    output: Path | None = typer.Argument(None, help="output workspace" + RUN_DIR_HELP),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Re-render PIPELINE_REPORT.md from the recorded state (findings and call totals included)."""
    _cfg, json_output, s = _invocation("report", config, json_output, require=RUN_DIR, output=output)
    output = s.output
    state = _require_state(Path(output), as_json=json_output)
    path = write_report(Path(output), _report_for(Path(output), state))
    _emit({"report": str(path)}, [], as_json=json_output)


@app.command()
def status(
    output: Path | None = typer.Argument(None, help="output workspace" + RUN_DIR_HELP),
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Stage statuses, change gates, journal stats, and the next command (writes nothing)."""
    _cfg, json_output, s = _invocation("status", config, json_output, require=RUN_DIR, output=output)
    out = Path(s.output)
    state = _require_state(out, as_json=json_output)
    journal = Journal(state_dir(out) / "journal.jsonl")
    catalog = _run_catalog(out)
    findings: list[Finding] = []
    if catalog is not None and (duplicates := folded_still_confirmed(catalog)):
        # flagged, never rewritten: renumbering would break every id-keyed record (D2)
        findings.append(
            warning(
                "W_CATALOG_FOLDED_CONFIRMED",
                f"{len(duplicates)} rule(s) are both folded into another rule and still confirmed "
                f"(extracted before merged duplicates were removed): {', '.join(duplicates)}; re-derive "
                "into a new --output, or with `ds2 run --force`, for a clean catalog",
            )
        )
    payload = {
        "runId": state.runId,
        "system": state.system,
        "source": state.source,
        "runner": state.runner,  # what a resumed stage calls (a paid step names it first)
        "model": state.model,
        "stages": {
            "extract": state.extract.status.value,
            "group": state.group.status.value,
            "propose": state.propose.status.value,
        },
        "changes": [
            {"id": c.changeId, "status": c.status, "bootstrap": c.bootstrap} for c in state.propose.changes
        ],
        "journal": journal.stats(),
        "costByTemplate": _cost_by_template(journal.by_template(), state),
        "progress": _live_progress(catalog),
        "next": _next_command(state, out),
    }
    acts, sites, store_findings = _stores_summary(out)
    findings.extend(store_findings)
    if acts is not None:  # only for a run with an acts store
        payload["acts"] = acts
    if sites is not None:  # only for a run with a site inventory
        payload["sites"] = {key: value for key, value in sites.items() if key != "files"} | {
            "files": sites["files"][:5]
        }
    _emit(payload, findings, as_json=json_output, exit_code=2 if store_findings else 0)


def _run_catalog(out: Path) -> RuleCatalog | None:
    """The run's catalog (a checkpoint or complete), or None when absent or unreadable."""
    from derive_spec_v2.extract.pipeline import ANALYSIS_SUBDIR, RULES_RESULT_FILENAME

    try:
        return RuleCatalog.model_validate_json(
            (out / ANALYSIS_SUBDIR / RULES_RESULT_FILENAME).read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return None


def _live_progress(catalog: RuleCatalog | None) -> dict | None:
    """The extract checkpoint's progress block, when a catalog exists (partial
    or complete) — `ds2 status` mid-run shows the phase and the counts."""
    if catalog is None:
        return None
    if catalog.progress is None:
        return {"partial": catalog.partial}
    block = catalog.progress.model_dump(mode="json", exclude={"minedFiles"})
    return {"partial": catalog.partial, **block, "minedFiles": len(catalog.progress.minedFiles)}


def _next_command(state: RunStateDoc, out: Path) -> str:
    """The next step, runnable as printed over this run: every stage hint continues
    the existing run (``--resume``), which ds2 refuses to restart without it."""
    if state.extract.status is not StageStatus.DONE:
        return f"ds2 extract {state.source} --output {out} --resume"
    if state.group.status is not StageStatus.DONE:
        return f"ds2 group {out} --resume"
    if state.propose.status is not StageStatus.DONE:
        return f"ds2 propose {out} --resume"
    failed = [c.changeId for c in state.propose.changes if c.status == "gate-failed"]
    if failed:
        return (
            f"ds2 propose {out} --only {failed[0].removeprefix('derive-')} --resume  # repair a failed gate"
        )
    return "done — apply changes with the openspec apply flow"


@app.command()
def resume(
    output: Path | None = typer.Argument(None, help="output workspace" + RUN_DIR_HELP),
    runner: str | None = RunnerOpt,
    model: str | None = ModelOpt,
    config: Path | None = ConfigOpt,
    json_output: bool | None = JsonOpt,
) -> None:
    """Continue a stopped run from its recorded source, settings, and stage states."""
    _cfg, as_json, s = _invocation("resume", config, json_output, require=RUN_DIR, output=output)
    state = _require_state(Path(s.output), as_json=as_json)
    run(
        source=Path(state.source),
        output=Path(s.output),
        runner=runner,
        model=model,
        target_stack=None,
        target_architecture=None,
        # every run() parameter must be passed: an omitted one keeps its typer.Option
        # default object, which is truthy and lands in the config (crashed resume
        # from 5a429ac, when --pattern was added, until this fix)
        pattern=None,
        config=config,
        resume=True,
        force=False,
        json_output=json_output,
    )


def main() -> None:
    app()


if __name__ == "__main__":
    main()
