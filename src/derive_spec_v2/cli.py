"""Command line interface for derive-spec v2.

Every command takes ``--json`` and exits 0 (clean), 1 (findings or failed
gates — the run still produced everything it could), or 2 (usage or setup
error). The autonomous ``run`` command composes extract → group → propose →
report, honoring stage state so a stopped run resumes with
``ds2 run <source> --output <dir> --resume``.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

import typer

from derive_spec_v2 import __version__
from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import Config, find_config, load_config
from derive_spec_v2.doctor import run_doctor
from derive_spec_v2.findings import Finding, error, render_findings
from derive_spec_v2.models.grouping import GroupingsFile
from derive_spec_v2.models.handoff import is_handed_off, resolve_run_dir
from derive_spec_v2.models.rules import RuleCatalog
from derive_spec_v2.models.state import RunStateDoc, SourceSnapshot, StageStatus, TargetInput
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
JsonOpt = typer.Option(False, "--json", help="machine-readable output")
ConfigOpt = typer.Option(None, "--config", help="path to derive-spec.yaml")
OutputOpt = typer.Option(
    None, "--output", "-o", help="output workspace dir (default ./derived-specs/<system>)"
)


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


def _load_config(config_path: Path | None) -> Config:
    if config_path is not None:
        return load_config(config_path)
    found = find_config(Path.cwd())
    return load_config(found) if found else Config()


def _default_output(source: Path) -> Path:
    return Path.cwd() / "derived-specs" / source.name


def _prepare(
    *,
    source: Path | None,
    output: Path | None,
    config_path: Path | None,
    runner: str | None,
    model: str | None,
    target_stack: str | None,
    target_architecture: Path | None,
    pattern: str | None = None,
    resume: bool,
    force: bool,
) -> tuple[Config, Path, Path, Journal, Budgets, RunStateDoc, list[Finding]]:
    """Resolve config, runner, state, journal, budgets. Raises typer.Exit(2) on setup errors."""
    findings: list[Finding] = []
    try:
        cfg = _load_config(config_path)
    except (OSError, ValueError) as exc:
        typer.echo(f"ERROR E_CONFIG: {exc}", err=True)
        raise typer.Exit(2) from exc
    # asked for = a flag, or a value the config file itself sets (not a model default);
    # an existing run keeps its recorded runner/model unless one is asked for
    runner_asked = bool(runner) or "type" in cfg.runner.model_fields_set
    model_asked = bool(model) or "model" in cfg.runner.model_fields_set
    if runner:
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
        remembered = StateStore(Path(output).expanduser().resolve()).load()
        if remembered is not None:
            source = Path(remembered.source)
    if source is None:
        typer.echo("ERROR E_CONFIG: no source repository given (argument or config)", err=True)
        raise typer.Exit(2)
    source = Path(source).expanduser().resolve()
    if output is None:
        output = cfg.output_dir or _default_output(source)
    output = Path(output).expanduser().resolve()

    store = StateStore(output)
    existing = store.load()
    if existing is not None and not resume:
        if force and is_handed_off(output):
            typer.echo(
                f"ERROR E_HANDOFF_FROZEN: {output} was handed off (.derive-spec/handoff.json); its "
                "changes are frozen as the handoff baseline and nothing was discarded — re-derive "
                "into a new output directory (--output <new-dir>), or continue with --resume",
                err=True,
            )
            raise typer.Exit(2)
        if force:
            (state_dir(output) / "state.json").unlink(missing_ok=True)
            (state_dir(output) / "journal.jsonl").unlink(missing_ok=True)
            existing = None
        else:
            typer.echo(
                f"ERROR E_CONFIG: {output} already holds a run ({existing.runId}); "
                "pass --resume to continue it or --force to start over",
                err=True,
            )
            raise typer.Exit(2)

    architecture_md = None
    if cfg.target.architecture is not None:
        try:
            architecture_md = Path(cfg.target.architecture).expanduser().read_text(encoding="utf-8")
        except OSError as exc:
            typer.echo(f"ERROR E_CONFIG: cannot read --target-architecture: {exc}", err=True)
            raise typer.Exit(2) from exc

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
            sourceSnapshot=SourceSnapshot(),
        )
    else:
        state = existing
        # the call hash embeds runner + model: continuing on the recorded pair is what lets
        # the journal replay (a bare `ds2 resume <out>` used to fall back to claude + the
        # CLI's default model, silently re-running every call)
        if not runner_asked and state.runner:
            cfg.runner.type = state.runner  # type: ignore[assignment]
        elif state.runner and cfg.runner.type != state.runner:
            findings.append(
                Finding("warning", "W_CONFIG_CHANGED", f"runner changed: {state.runner} → {cfg.runner.type}")
            )
            state.runner = cfg.runner.type
        if not model_asked:
            cfg.runner.model = state.model
        elif cfg.runner.model != state.model:
            findings.append(
                Finding("warning", "W_CONFIG_CHANGED", f"model changed: {state.model} → {cfg.runner.model}")
            )
            state.model = cfg.runner.model

    cfg_sha = cfg.model_dump_json(exclude={"source", "output_dir"})
    if state.configSha256 and state.configSha256 != cfg_sha and not resume:
        pass  # fresh run anyway
    state.configSha256 = cfg_sha

    output.mkdir(parents=True, exist_ok=True)
    if existing is None:
        store.save(state)  # resumable from its first second: state exists before any call
    journal = Journal(state_dir(output) / "journal.jsonl")
    budgets = Budgets(cfg.budgets)
    return cfg, source, output, journal, budgets, state, findings


def _runner_for(cfg: Config):
    try:
        return get_runner(cfg.runner)
    except ValueError as exc:
        typer.echo(f"ERROR E_CONFIG: {exc}", err=True)
        raise typer.Exit(2) from None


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
) -> bool:
    """Run every stage not yet done; True when the runner stopped the run (exit 2)."""
    runner = _runner_for(cfg)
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


def _report_for(output: Path, state: RunStateDoc, findings: list[Finding], calls: int = 0) -> str:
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
    return render_report(state=state, catalog=catalog, groupings=groupings, findings=findings, calls=calls)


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


class ParityInterface(StrEnum):
    state = "state"
    http = "http"


@parity_app.command("prepare")
def parity_prepare(
    output: Path = typer.Argument(..., help="run output directory, or a handed-off target"),
    interface: ParityInterface | None = typer.Option(
        None,
        "--interface",
        help="declare what the harness compares: state (the database) or http (responses and the "
        "database); recorded in the workspace's openspec/config.yaml. Default: the recorded "
        "declaration, else the run's (for a target), else state",
    ),
    json_output: bool = JsonOpt,
) -> None:
    """Generate harness, adapters, per-change skeletons, and the INDEX (zero runner calls).

    Over a handed-off target: rewrite only each active port change's
    parity/scenarios.json from its acceptance entries. An untouched harness set is
    upgraded; an edited one is kept. Exit 0 clean, 1 warnings, 2 errors."""
    from derive_spec_v2.parity import prepare, prepare_target

    ctx, findings = _load_parity_run(output)
    if ctx is None:
        _emit({"output": str(output)}, findings, as_json=json_output, exit_code=2)
        return
    declared = interface.value if interface is not None else None
    result = prepare_target(ctx, declared) if ctx.target is not None else prepare(ctx, declared)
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
    output: Path = typer.Argument(..., help="run output directory"),
    stdin: bool = StdinOpt,
    json_output: bool = JsonOpt,
) -> None:
    """Validate harness verdicts from stdin and record them (a handed-off target records into its run)."""
    import sys

    from derive_spec_v2.parity import record_verdicts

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
    output: Path = typer.Argument(..., help="run output directory"),
    json_output: bool = JsonOpt,
) -> None:
    """Verdict coverage per change and the first implementable change (a run or its handed-off target)."""
    from derive_spec_v2.parity import parity_status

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
    run: Path = typer.Argument(..., help="finished, parity-prepared run output directory"),
    into: Path = typer.Option(..., "--into", help="existing target repo directory to hand off into"),
    tools: str | None = typer.Option(
        None,
        "--tools",
        help="openspec init tool ids (default from the run's runner: claude, codex, gemini, "
        "github-copilot; none for a custom runner)",
    ),
    json_output: bool = JsonOpt,
) -> None:
    """Export a finished run into the target repo as a configured openspec workspace."""
    from derive_spec_v2.handoff import run_handoff

    outcome = run_handoff(run, into, tools=tools)
    _emit(outcome.payload(), outcome.findings, as_json=json_output, exit_code=outcome.exit_code)


@handoff_app.command("check")
def handoff_check(
    path: Path = typer.Argument(..., help="a handed-off run, or the target its .derive-spec/run.json links"),
    change: str | None = typer.Option(None, "--change", help="report one port change id only"),
    json_output: bool = JsonOpt,
) -> None:
    """Classify every edit in the target's port changes against the run's frozen copies (writes nothing)."""
    from derive_spec_v2.reconcile import reconcile, resolve_pair

    pair, findings = resolve_pair(path)
    if pair is None:
        _emit({"path": str(path)}, findings, as_json=json_output, exit_code=2)
        return
    result = reconcile(pair)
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

packet_app = typer.Typer(help="Optional product steering: keep/change/skip per rule, recorded and followed.")
app.add_typer(packet_app, name="packet")


@packet_app.command("build")
def packet_build(
    output: Path = typer.Argument(..., help="run output directory"),
    group: str | None = typer.Option(None, "--group", help="limit the packet to one group slug"),
    carry_from: Path | None = typer.Option(
        None,
        "--carry-from",
        help="a prior run of the same legacy code: offer its answers back, matched by citation",
    ),
    json_output: bool = JsonOpt,
) -> None:
    """Generate the disposition packet for a grouped run (after group, before propose)."""
    from derive_spec_v2.models.carry import load_carry, write_carry
    from derive_spec_v2.packet import PACKET_FILENAME, build_packet, prefill
    from derive_spec_v2.packet.carry import after_propose_findings, build_carry
    from derive_spec_v2.textio import write_text_atomic

    carry_findings: list[Finding] = []
    if carry_from is not None:
        plan, carry_findings = build_carry(Path(carry_from).expanduser(), output)
        if plan is None:
            _emit({"output": str(output)}, carry_findings, as_json=json_output, exit_code=2)
            return
        write_carry(output, plan)
        carry_findings += after_propose_findings(output, {i.ruleId for i in plan.items if i.answers()})
    markdown, findings = build_packet(output, group)
    if markdown is None:
        _emit({"output": str(output)}, carry_findings + findings, as_json=json_output, exit_code=2)
        return
    path = output / PACKET_FILENAME
    write_text_atomic(path, markdown)
    payload: dict = {"packet": str(path), "groups": None if group else "all"}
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


@packet_app.command("ingest")
def packet_ingest(
    output: Path = typer.Argument(..., help="run output directory"),
    stdin: bool = StdinOpt,
    json_output: bool = JsonOpt,
) -> None:
    """Validate an answered packet from stdin and record the dispositions."""
    import sys

    from derive_spec_v2.group import load_catalog, partial_finding
    from derive_spec_v2.models.disposition import append_entries
    from derive_spec_v2.packet import attach_carried_from, parse_packet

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
    json_output: bool = JsonOpt,
) -> None:
    """Record one disposition without a packet round-trip (provenance: set)."""
    from derive_spec_v2.packet import set_disposition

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
    output: Path = typer.Argument(..., help="run output directory"),
    json_output: bool = JsonOpt,
) -> None:
    """Calls needed, decided, open, and stale ids — per group."""
    from derive_spec_v2.packet import packet_status

    status, findings = packet_status(output)
    if status is None:
        _emit({"output": str(output)}, findings, as_json=json_output, exit_code=2)
        return
    _emit(status, findings, as_json=json_output)


# -- the tracker command group (deterministic; zero runner calls) ------------

tracker_app = typer.Typer(help="Estate-scoped coverage rollup across discovered runs.")
app.add_typer(tracker_app, name="tracker")

HomeOpt = typer.Option(None, "--home", help="tracker home (default ./derived-specs/tracker)")
StallOpt = typer.Option(
    15.0,
    "--stall-minutes",
    help="flag a run whose stages are not done and whose newest checkpoint/state write is older than this",
)


def _tracker_context(home: Path | None) -> tuple[Path, TrackerConfig | None, list[Finding]]:
    from derive_spec_v2.tracker import DEFAULT_HOME as _default
    from derive_spec_v2.tracker import TOML_FILENAME, read_tracker_toml

    home_path = Path(home) if home else _default
    config, findings = read_tracker_toml(home_path / TOML_FILENAME)
    return home_path, config, findings


@tracker_app.command("init")
def tracker_init(
    source: Path = typer.Argument(..., help="legacy repository the tracker watches"),
    home: Path | None = HomeOpt,
    json_output: bool = JsonOpt,
) -> None:
    """Write the tracker home; seed features from top-level source directories."""
    from derive_spec_v2.textio import write_text_atomic
    from derive_spec_v2.tracker import DEFAULT_HOME, TOML_FILENAME, render_tracker_toml, seed_features

    source = source.expanduser().resolve()
    if not source.is_dir():
        typer.echo(f"ERROR E_SOURCE_MISSING: {source} does not exist", err=True)
        raise typer.Exit(2)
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
    stall_minutes: float = StallOpt,
    json_output: bool = JsonOpt,
) -> None:
    """Rollup across discovered runs; write STATUS.md, feature pages, tracker.json."""
    from derive_spec_v2.tracker import build_rollup, discover_runs, health_findings
    from derive_spec_v2.tracker.views import write_views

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
    stall_minutes: float = StallOpt,
    json_output: bool = JsonOpt,
) -> None:
    """The staleness lint; exits 1 when any warning is reported."""
    from derive_spec_v2.tracker import build_rollup, discover_runs, health_findings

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
    interval: float = typer.Option(5.0, "--interval", help="seconds between polls"),
    stall_minutes: float = StallOpt,
    once: bool = typer.Option(False, "--once", help="one pass, then exit"),
    until_done: bool = typer.Option(
        False, "--until-done", help="exit after the rebuild in which every included run's propose is done"
    ),
    json_output: bool = JsonOpt,
) -> None:
    """Rebuild the views whenever a discovered run changes (polling; zero runner calls)."""
    from derive_spec_v2.tracker.watch import watch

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
    json_output: bool = JsonOpt,
) -> None:
    """Check the environment: python, openspec CLI, runner CLIs, config."""
    cfg = _load_config(config)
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
    resume: bool = typer.Option(False, "--resume", help="continue an existing run in the output dir"),
    force: bool = typer.Option(False, "--force", help="discard an existing run and start fresh"),
    json_output: bool = JsonOpt,
) -> None:
    """The full pipeline: extract → group → propose → report (autonomous)."""
    cfg, src, out, journal, budgets, state, findings = _prepare(
        source=source,
        output=output,
        config_path=config,
        runner=runner,
        model=model,
        target_stack=target_stack,
        target_architecture=target_architecture,
        pattern=pattern,
        resume=resume,
        force=force,
    )
    stopped = _run_all_stages(cfg, src, out, journal, budgets, state, resume, findings)
    report_text = _report_for(out, state, findings, budgets.calls)
    write_report(out, report_text)
    StateStore(out).save(state)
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
    }
    _emit(payload, findings, as_json=json_output, exit_code=2 if stopped else _exit_code(state, findings))


@app.command()
def extract(
    source: Path | None = typer.Argument(None, help="legacy repository"),
    output: Path | None = OutputOpt,
    runner: str | None = RunnerOpt,
    model: str | None = ModelOpt,
    config: Path | None = ConfigOpt,
    resume: bool = typer.Option(False, "--resume"),
    force: bool = typer.Option(False, "--force"),
    json_output: bool = JsonOpt,
) -> None:
    """Stage A alone: Method-A business-rule extraction."""
    cfg, src, out, journal, budgets, state, findings = _prepare(
        source=source,
        output=output,
        config_path=config,
        runner=runner,
        model=model,
        target_stack=None,
        target_architecture=None,
        resume=resume,
        force=force,
    )
    runner_obj = _runner_for(cfg)
    from derive_spec_v2.extract.pipeline import run_extract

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
        _stopped_by_runner(exc, findings, StateStore(out), state)
        _emit({"stopped": "runner unavailable"}, findings, as_json=json_output, exit_code=2)
    findings.extend(outcome.findings)
    StateStore(out).save(state)
    payload = {"mode": outcome.mode, "shards": len(outcome.shards), "counts": state.extract.counts}
    _emit(payload, findings, as_json=json_output, exit_code=_exit_code(state, findings))


@app.command()
def group(
    output: Path = typer.Argument(..., help="output workspace with analysis/rules_result.json"),
    runner: str | None = RunnerOpt,
    model: str | None = ModelOpt,
    config: Path | None = ConfigOpt,
    resume: bool = typer.Option(False, "--resume"),
    force: bool = typer.Option(False, "--force"),
    json_output: bool = JsonOpt,
) -> None:
    """Stage B alone: bootstrap-first logical grouping."""
    cfg, _src, out, journal, budgets, state, findings = _prepare(
        source=None,
        output=Path(output),
        config_path=config,
        runner=runner,
        model=model,
        target_stack=None,
        target_architecture=None,
        resume=resume,
        force=force,
    )
    runner_obj = _runner_for(cfg)
    from derive_spec_v2.group import run_group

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
        _stopped_by_runner(exc, findings, StateStore(out), state)
        _emit({"stopped": "runner unavailable"}, findings, as_json=json_output, exit_code=2)
    findings.extend(outcome.findings)
    StateStore(out).save(state)
    payload = {"groups": state.group.counts}
    _emit(payload, findings, as_json=json_output, exit_code=_exit_code(state, findings))


@app.command()
def propose(
    output: Path = typer.Argument(..., help="output workspace with analysis/GROUPINGS.json"),
    runner: str | None = RunnerOpt,
    model: str | None = ModelOpt,
    only: str | None = typer.Option(None, "--only", help="propose only this group slug"),
    config: Path | None = ConfigOpt,
    resume: bool = typer.Option(False, "--resume"),
    force: bool = typer.Option(False, "--force"),
    redraft: bool = typer.Option(
        False,
        "--redraft",
        help="with --only: discard that group's drafted change and draft it again from the current "
        "dispositions (unchanged calls replay from the journal)",
    ),
    json_output: bool = JsonOpt,
) -> None:
    """Stage C alone: OpenSpec proposal packages (bootstrap change first)."""
    if redraft:
        if not only:
            _emit(
                {},
                [error("E_CONFIG", "--redraft re-drafts one change: pass --only <slug>")],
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
    cfg, _src, out, journal, budgets, state, findings = _prepare(
        source=None,
        output=Path(output),
        config_path=config,
        runner=runner,
        model=model,
        target_stack=None,
        target_architecture=None,
        resume=resume,
        force=force,
    )
    runner_obj = _runner_for(cfg)
    from derive_spec_v2.propose.pipeline import propose_refusal, reset_change, run_propose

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
        _stopped_by_runner(exc, findings, StateStore(out), state)
        _emit({"stopped": "runner unavailable"}, findings, as_json=json_output, exit_code=2)
    findings.extend(outcome.findings)
    StateStore(out).save(state)
    payload = {
        "changes": [{"id": c.changeId, "status": c.status} for c in outcome.changes],
        "outOfScope": outcome.outOfScope,
    }
    _emit(payload, findings, as_json=json_output, exit_code=_exit_code(state, findings))


@app.command()
def report(
    output: Path = typer.Argument(..., help="output workspace"),
    json_output: bool = JsonOpt,
) -> None:
    """Re-render PIPELINE_REPORT.md from the recorded state."""
    state = StateStore(Path(output)).load()
    if state is None:
        typer.echo(f"ERROR E_CONFIG: no run state in {output}", err=True)
        raise typer.Exit(2)
    text = _report_for(Path(output), state, [])
    path = write_report(Path(output), text)
    _emit({"report": str(path)}, [], as_json=json_output)


@app.command()
def status(
    output: Path = typer.Argument(..., help="output workspace"),
    json_output: bool = JsonOpt,
) -> None:
    """Stage statuses, change gates, journal stats, and the next command."""
    out = Path(output)
    state = StateStore(out).load()
    if state is None:
        typer.echo(f"ERROR E_CONFIG: no run state in {out}", err=True)
        raise typer.Exit(2)
    journal = Journal(state_dir(out) / "journal.jsonl")
    payload = {
        "runId": state.runId,
        "system": state.system,
        "source": state.source,
        "stages": {
            "extract": state.extract.status.value,
            "group": state.group.status.value,
            "propose": state.propose.status.value,
        },
        "changes": [
            {"id": c.changeId, "status": c.status, "bootstrap": c.bootstrap} for c in state.propose.changes
        ],
        "journal": journal.stats(),
        "progress": _live_progress(out),
        "next": _next_command(state, out),
    }
    _emit(payload, [], as_json=json_output)


def _live_progress(out: Path) -> dict | None:
    """The extract checkpoint's progress block, when a catalog exists (partial
    or complete) — `ds2 status` mid-run shows the phase and the counts."""
    from derive_spec_v2.extract.pipeline import ANALYSIS_SUBDIR, RULES_RESULT_FILENAME

    try:
        catalog = RuleCatalog.model_validate_json(
            (out / ANALYSIS_SUBDIR / RULES_RESULT_FILENAME).read_text(encoding="utf-8")
        )
    except (OSError, ValueError):
        return None
    if catalog.progress is None:
        return {"partial": catalog.partial}
    block = catalog.progress.model_dump(mode="json", exclude={"minedFiles"})
    return {"partial": catalog.partial, **block, "minedFiles": len(catalog.progress.minedFiles)}


def _next_command(state: RunStateDoc, out: Path) -> str:
    if state.extract.status is not StageStatus.DONE:
        return f"ds2 extract {state.source} --output {out}"
    if state.group.status is not StageStatus.DONE:
        return f"ds2 group {out}"
    if state.propose.status is not StageStatus.DONE:
        return f"ds2 propose {out}"
    failed = [c.changeId for c in state.propose.changes if c.status == "gate-failed"]
    if failed:
        return (
            f"ds2 propose {out} --only {failed[0].removeprefix('derive-')} --resume  # repair a failed gate"
        )
    return "done — apply changes with the openspec apply flow"


@app.command()
def resume(
    output: Path = typer.Argument(..., help="output workspace"),
    runner: str | None = RunnerOpt,
    model: str | None = ModelOpt,
    config: Path | None = ConfigOpt,
    json_output: bool = JsonOpt,
) -> None:
    """Continue a stopped run from its recorded source and stage states."""
    state = StateStore(Path(output)).load()
    if state is None:
        typer.echo(f"ERROR E_CONFIG: no run state in {output}", err=True)
        raise typer.Exit(2)
    run(
        source=Path(state.source),
        output=Path(output),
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
