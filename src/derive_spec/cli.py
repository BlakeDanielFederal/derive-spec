"""Command-line entry point.

Conventions shared by every command, so host agents can drive them reliably:
- ``--json`` prints one JSON document on stdout and nothing else.
- Exit 0 = ok, 1 = findings or failed checks, 2 = usage or input error.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Annotated, Any

import typer

from derive_spec import __version__
from derive_spec.doctor import run_checks
from derive_spec.workspace import Workspace, find_root

app = typer.Typer(
    name="derive-spec",
    help="Extract traceable OpenSpec specifications from legacy Spring code.",
    no_args_is_help=True,
    add_completion=False,
)

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2

JsonOpt = Annotated[bool, typer.Option("--json", help="Print machine-readable JSON only.")]
RootOpt = Annotated[
    Path | None,
    typer.Option("--root", help="Repository root (default: nearest dir with architecture-map.yaml)."),
]


def workspace(root: Path | None) -> Workspace:
    return Workspace(root.resolve() if root else find_root())


def source_dir(ws: Workspace, explicit: Path | None) -> Path:
    """Where evidence paths point: ``--source-root``, else derive-spec.yaml's ``source_root``, else ws."""
    from derive_spec.config import resolve_source

    return resolve_source(ws.root, explicit)


def missing_source(exc: FileNotFoundError, src: Path) -> str:
    return (
        f"{exc.filename} not found: the source root is {src}. Point it at the legacy repo with "
        "`derive-spec configure --source-root <path>` or pass --source-root"
    )


def target_dir(ws: Workspace, explicit: Path | None) -> Path:
    """The Modulith repo: the explicit flag, else derive-spec.yaml's ``target_root``, else ws."""
    from derive_spec.config import resolve_target

    return resolve_target(ws.root, explicit)


def emit_json(data: Any) -> None:
    sys.stdout.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def _judge_counts(ws, as_json: bool) -> bool:
    """``judge_priority_counts`` from derive-spec.yaml; a non-boolean value is a usage error (exit 2)."""
    from derive_spec.config import judge_priority_counts
    from derive_spec.config import load as load_config

    try:
        return judge_priority_counts(load_config(ws.root))
    except ValueError as exc:
        raise fail(str(exc), as_json) from exc


def fail(message: str, as_json: bool, code: int = EXIT_USAGE) -> typer.Exit:
    if as_json:
        emit_json({"ok": False, "error": message})
    else:
        typer.echo(f"error: {message}", err=True)
    return typer.Exit(code)


@app.command()
def version(as_json: JsonOpt = False) -> None:
    """Print the derive-spec version."""
    if as_json:
        emit_json({"version": __version__})
    else:
        typer.echo(__version__)


@app.command()
def doctor(as_json: JsonOpt = False) -> None:
    """Check the tools each pipeline stage needs (Java 21, Joern, Maven, openspec, PATH)."""
    checks = run_checks()
    failed = [c for c in checks if not c.ok and not c.optional]
    if as_json:
        emit_json({"ok": not failed, "checks": [c.to_dict() for c in checks]})
    else:
        for c in checks:
            mark = "ok " if c.ok else ("-- " if c.optional else "!! ")
            needed = f"  [{', '.join(c.needed_for)}]" if c.needed_for else ""
            typer.echo(f"{mark}{c.name}: {c.detail}{needed}")
            if not c.ok and c.hint:
                typer.echo(f"     hint: {c.hint}")
    raise typer.Exit(EXIT_FINDINGS if failed else EXIT_OK)


@app.command()
def verify(
    file: Annotated[Path, typer.Argument(help="SpecStatements JSON to verify")],
    as_json: JsonOpt = False,
    strict: Annotated[bool, typer.Option("--strict", help="Fail on warnings as well as errors")] = False,
    index_file: Annotated[
        Path | None, typer.Option("--index", help="Index JSON built by `derive-spec graph`")
    ] = None,
    source_root: Annotated[
        Path | None,
        typer.Option("--source-root", help="Root evidence paths are relative to (default: derive-spec.yaml)"),
    ] = None,
    map_file: Annotated[
        Path | None, typer.Option("--map", help="architecture-map.yaml (enables E_PLACEMENT)")
    ] = None,
    root: RootOpt = None,
) -> None:
    """Verify SpecStatements against the code (schema, citations, symbols, literals, placement)."""
    import json as _json

    from derive_spec.archmap import ArchMapError
    from derive_spec.archmap import load as load_map
    from derive_spec.findings import failed, summary
    from derive_spec.index import Index
    from derive_spec.verify import verify_document
    from derive_spec.workspace import find_workspace

    ws_root = root.resolve() if root else find_workspace()
    if ws_root is not None:  # index and map from the workspace, evidence from the configured source
        ws = Workspace(ws_root)
        src = source_dir(ws, source_root)
        default_index, default_map = ws.index_dir / "index.json", ws.arch_map
    else:  # no workspace: everything relative to the source root (or cwd)
        src = (source_root or Path.cwd()).resolve()
        default_index, default_map = src / ".derive-spec/index/index.json", src / "architecture-map.yaml"
    try:
        doc = _json.loads(file.read_text(encoding="utf-8"))
    except (OSError, _json.JSONDecodeError) as exc:
        raise fail(f"cannot read {file}: {exc}", as_json, EXIT_USAGE) from exc
    try:
        index = Index.load(index_file or default_index)
    except (OSError, _json.JSONDecodeError) as exc:
        raise fail(f"cannot read index: {exc}", as_json, EXIT_USAGE) from exc
    amap = None
    if (map_file or default_map).exists():
        try:
            amap = load_map(map_file or default_map)
        except ArchMapError as exc:
            raise fail(str(exc), as_json, EXIT_USAGE) from exc
    findings = verify_document(doc, index=index, source_root=src, archmap=amap, input_name=str(file))
    bad = failed(findings, strict)
    if as_json:
        emit_json(
            {
                "ok": not bad,
                "strict": strict,
                **summary(findings),
                "findings": [f.to_dict() for f in findings],
            }
        )
    else:
        for f in findings:
            typer.echo(f.render())
        counts = summary(findings)
        typer.echo(
            f"{counts['errors']} errors, {counts['warnings']} warnings"
            + (", strict: failed" if bad and strict else "")
        )
    raise typer.Exit(EXIT_FINDINGS if bad else EXIT_OK)


@app.command()
def render(
    as_json: JsonOpt = False,
    mode: Annotated[
        str, typer.Option("--mode", help="change (ADDED deltas) or baseline (main specs)")
    ] = "change",
    module: Annotated[str | None, typer.Option("--module")] = None,
    fp: Annotated[str | None, typer.Option("--fp", help="Feature package")] = None,
    source_root: Annotated[
        Path | None,
        typer.Option("--source-root", help="Repo the evidence paths belong to (default: derive-spec.yaml)"),
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option(
            "--output-dir",
            help="Root the rendered openspec tree elsewhere (default: output_dir from derive-spec.yaml)",
        ),
    ] = None,
    root: RootOpt = None,
    gate: Annotated[bool, typer.Option("--gate", help="Run `openspec validate --strict` afterwards")] = False,
) -> None:
    """Render verified statements to OpenSpec (change or baseline) plus traceability sidecars."""
    from derive_spec.config import resolve_output
    from derive_spec.render.openspec import render_baseline, render_change
    from derive_spec.render.traceability import build as build_trace
    from derive_spec.render.traceability import write as write_trace
    from derive_spec.store import Ledger, load_doc

    ws = workspace(root)
    _judge_counts(ws, as_json)  # a bad judge_priority_counts is a usage error (exit 2)
    ledger = Ledger.load(ws)
    src = source_dir(ws, source_root)
    out = resolve_output(ws.root, output_dir)  # deliverables root; .derive-spec/ state never moves
    targets: set[tuple[str, str]] = set()
    for entry in ledger.entries.values():
        if entry.get("status") in {"accepted", "verified", "judged"}:
            targets.add((entry["module"], entry["feature_package"]))
    if module and fp:
        targets &= {(module, fp)}
    written: list[str] = []
    index_cache: list = []
    for m, f in sorted(targets):
        document = load_doc(ws, m, f)
        # only live statements render: a reviewer-rejected statement stays in the doc but is not a requirement
        document = {
            **document,
            "statements": [
                s
                for s in document["statements"]
                if (ledger.entries.get(s["id"]) or {}).get("status") in {"accepted", "verified", "judged"}
            ],
        }
        purpose = (document["packages"] or [{}])[0].get("purpose") or "TBD"
        gaps = [
            {"id": s["id"], "statement": s["title"], "gap": g}
            for s in document["statements"]
            for g in s.get("gaps", [])
        ]
        if mode == "change":
            from derive_spec.proposal import facts as package_facts
            from derive_spec.proposal import load_plan

            plan = load_plan(ws, m, f)
            fct = None
            if plan is not None:
                from derive_spec.index import Index

                if not index_cache:
                    index_cache.append(Index.load(ws.index_dir / "index.json"))
                fct = package_facts(ws, index_cache[0], m, f, target_dir(ws, None))
            for path in render_change(out, m, f, purpose, document["statements"], gaps, plan, fct):
                written.append(str(path))
        else:
            written.append(str(render_baseline(ws, m, f, purpose, document["statements"], out_root=out)))
        written.append(
            str(
                write_trace(ws, m, f, build_trace(ws, m, f, document, src, source_commit=None, ledger=ledger))
            )
        )
    gate_result: dict = {}
    if gate:
        from derive_spec.render.gate import run as run_gate
        from derive_spec.render.openspec import change_name

        # Validate exactly what was rendered: change names in change mode, nested spec ids otherwise.
        names = [change_name(m, f) if mode == "change" else f"{m}/{f}" for m, f in sorted(targets)]
        ok, report = run_gate(out, mode, names or None)  # the gate roots where the render landed
        gate_result = {"ok": ok, "report": report}
    if as_json:
        emit_json(
            {
                "ok": gate_result.get("ok", True),
                "mode": mode,
                "written": written,
                **({"gate": gate_result} if gate else {}),
            }
        )
    else:
        for w in written:
            typer.echo(w)
        if gate:
            typer.echo("openspec validate: " + ("passed" if gate_result["ok"] else "FAILED"))
    raise typer.Exit(EXIT_FINDINGS if gate and not gate_result["ok"] else EXIT_OK)


@app.command()
def graph(
    as_json: JsonOpt = False,
    source_root: Annotated[
        Path | None,
        typer.Argument(
            help="Legacy repo to analyze (default: source_root in derive-spec.yaml, else the workspace)"
        ),
    ] = None,
    flows: Annotated[
        bool, typer.Option("--flows/--no-flows", help="Run data flow during the export (slow on big repos)")
    ] = True,
    layers: Annotated[
        str, typer.Option("--layers", help="Comma list: java,js,resources")
    ] = "java,js,resources",
    root: RootOpt = None,
) -> None:
    """Build the unified index: Joern frontends + export script + stdlib extractors."""
    import json as _json

    from derive_spec.extract import run_all
    from derive_spec.index import Index, joern_java, joern_js
    from derive_spec.joern import classpath, runner

    ws = workspace(root)
    src = source_dir(ws, source_root)
    if not src.is_dir():
        raise fail(f"source root {src} is not a directory", as_json, EXIT_USAGE)
    try:
        home = runner.joern_home()
    except Exception as exc:
        raise fail(str(exc), as_json, EXIT_USAGE) from exc
    version = runner.joern_version(home)
    stats = runner.Stats(joern_version=version)
    ws.cpg_dir.mkdir(parents=True, exist_ok=True)
    ws.index_dir.mkdir(parents=True, exist_ok=True)
    logs = ws.index_dir / "logs"
    logs.mkdir(exist_ok=True)

    want = {layer.strip() for layer in layers.split(",") if layer.strip()}
    java_raw: dict = {}
    js_raw: dict = {}
    try:
        if "java" in want:
            cp = classpath.build(src)
            runner.parse_java(
                home,
                src,
                ws.cpg_dir / "java.cpg.bin",
                stats,
                jars=cp.jars or None,
                exclude_regex=r".*(/src/test/|/target/|/node_modules/|/src/main/angular/).*",
                log=logs / "parse-java.log",
            )
            runner.export(
                home,
                Path(__file__).parent / "joern" / "scripts" / "export_all.sc",
                ws.cpg_dir / "java.cpg.bin",
                ws.index_dir / "java.raw.json",
                stats,
                flows=flows,
                log=logs / "export-java.log",
            )
            java_raw = _json.loads((ws.index_dir / "java.raw.json").read_text())
            stats.calls_total, stats.calls_unresolved = runner.unresolved_stats(java_raw)
        if "js" in want:
            runner.parse_js(
                home,
                src,
                ws.cpg_dir / "js.cpg.bin",
                stats,
                exclude_regex=r".*(node_modules|/target/|\.min\.js).*",
                log=logs / "parse-js.log",
            )
            runner.export(
                home,
                Path(__file__).parent / "joern" / "scripts" / "export_all.sc",
                ws.cpg_dir / "js.cpg.bin",
                ws.index_dir / "js.raw.json",
                stats,
                flows=False,
                log=logs / "export-js.log",
            )
            js_raw = _json.loads((ws.index_dir / "js.raw.json").read_text())
    except runner.JoernError as exc:
        raise fail(str(exc)[:3000], as_json, EXIT_USAGE) from exc

    merged = Index()
    if java_raw:
        merged.add(joern_java.normalize(java_raw, src))
    if js_raw:
        merged.add(joern_js.normalize(js_raw, src))
    if "resources" in want:
        merged.add(run_all(src))
    from derive_spec.index.link import link

    merged = link(merged, src)
    merged.cpg_id = runner.compute_cpg_id(src, {"joern": version, "flows": str(flows), "layers": layers})
    stats.cpg_id = merged.cpg_id
    merged.meta.setdefault(
        "stats",
        {
            "steps": stats.steps,
            "calls_total": stats.calls_total,
            "calls_unresolved": stats.calls_unresolved,
        },
    )
    (ws.index_dir / "index.json").unlink(missing_ok=True)
    merged.save(ws.index_dir / "index.json")

    out = {
        "ok": True,
        "cpg_id": merged.cpg_id,
        "joern": version,
        "stats": {
            "steps": stats.steps,
            "calls_total": stats.calls_total,
            "calls_unresolved": stats.calls_unresolved,
            "unresolved_ratio": round(stats.unresolved_ratio, 3),
            "symbols": len(merged.symbols),
            "entrypoints": len(merged.entrypoints),
            "edges": len(merged.edges),
        },
    }
    if as_json:
        emit_json(out)
    else:
        typer.echo(
            f"index: {out['stats']['symbols']} symbols, {out['stats']['entrypoints']} entry points, "
            f"{out['stats']['edges']} edges  (cpg_id {merged.cpg_id}, Joern {version})"
        )
        typer.echo(f"unresolved calls: {stats.calls_unresolved}/{stats.calls_total}")
        for step in stats.steps:
            typer.echo(f"  {step['cmd']}: {step['seconds']}s")


assign_app = typer.Typer(
    name="assign", help="Assign entries/classes to module/feature packages.", no_args_is_help=True
)
app.add_typer(assign_app, name="assign")


@assign_app.command("set")
def assign_set(
    symbol: Annotated[str, typer.Argument(help="Entry-point id or symbol id")],
    placement: Annotated[str, typer.Argument(help="<module>/<feature-package>")],
    by: Annotated[str, typer.Option("--by")] = "human",
    as_json: JsonOpt = False,
    root: RootOpt = None,
) -> None:
    """Manually place a symbol into the target architecture."""
    from derive_spec.assign import set_assignment

    if "/" not in placement:
        raise fail("placement must be <module>/<feature-package>", as_json)
    module, fp = placement.split("/", 1)
    ws = workspace(root)
    set_assignment(ws, symbol, module, fp, by)
    if as_json:
        emit_json({"ok": True, "symbol": symbol, "module": module, "feature_package": fp})
    else:
        typer.echo(f"{symbol} -> {module}/{fp}")


@assign_app.command("list")
def assign_list(as_json: JsonOpt = False, root: RootOpt = None) -> None:
    from derive_spec.assign import load as load_assign

    ws = workspace(root)
    data = load_assign(ws)
    if as_json:
        emit_json({"ok": True, "assignments": data})
    else:
        for sym, a in sorted(data.items()):
            typer.echo(f"{sym}  {a['module']}/{a['feature_package']}  ({a['status']}, by {a['by']})")


entrypoints_app = typer.Typer(
    name="entrypoints", help="Browse the index's entry points.", no_args_is_help=True
)
app.add_typer(entrypoints_app, name="entrypoints")


@entrypoints_app.command("list")
def entrypoints_list(
    kind: Annotated[
        list[str] | None,
        typer.Option("--kind", help="http, scheduled, batch_job, event, db_unit, … (repeatable)"),
    ] = None,
    grep: Annotated[
        str | None, typer.Option("--grep", help="Case-insensitive regex over id, symbol, file and HTTP paths")
    ] = None,
    module: Annotated[
        str | None, typer.Option("--module", help="Only entries assigned to <module> or <module>/<fp>")
    ] = None,
    unassigned: Annotated[
        bool, typer.Option("--unassigned", help="Only entries without an assignment")
    ] = False,
    limit: Annotated[int | None, typer.Option("--limit", min=1)] = None,
    as_json: JsonOpt = False,
    root: RootOpt = None,
) -> None:
    """List entry points with their location, HTTP paths, roles and assignment."""
    import re as _re
    from collections import Counter

    from derive_spec.assign import load as load_assign
    from derive_spec.entrypoints import EntryFilter, list_entrypoints
    from derive_spec.index import Index

    ws = workspace(root)
    index_path = ws.index_dir / "index.json"
    if not index_path.exists():
        raise fail(f"no index at {index_path}; run `derive-spec graph` first", as_json)
    if grep:
        try:
            _re.compile(grep)
        except _re.error as exc:
            raise fail(f"--grep is not a valid regex: {exc}", as_json) from exc
    kinds = frozenset(k.strip() for value in (kind or []) for k in value.split(",") if k.strip())
    rows = list_entrypoints(
        Index.load(index_path),
        load_assign(ws),
        EntryFilter(kinds=kinds, pattern=grep, module=module, unassigned=unassigned),
    )
    total = len(rows)
    shown = rows[:limit] if limit else rows
    if as_json:
        emit_json(
            {
                "ok": True,
                "total": total,
                "by_kind": dict(Counter(r["kind"] for r in rows)),
                "entrypoints": shown,
            }
        )
        return
    for r in shown:
        placed = r["assignment"]
        where = f"{placed['module']}/{placed['feature_package']}" if placed else "-"
        detail = " ".join(r.get("methods", [])) + (" " + ",".join(r["paths"]) if r.get("paths") else "")
        typer.echo(f"{r['id']}  [{where}]  {r['file']}:{r['line']}  {detail.strip()}".rstrip())
    suffix = f" (showing {len(shown)})" if limit and total > limit else ""
    typer.echo(f"{total} entry points{suffix}", err=True)


context_app = typer.Typer(name="context", help="Context bundles for drafting.", no_args_is_help=True)
app.add_typer(context_app, name="context")


@context_app.command("build")
def context_build(
    entry: Annotated[str, typer.Argument(help="Entry-point id, e.g. http:OrderController#placeOrder")],
    as_json: JsonOpt = False,
    text: Annotated[
        bool, typer.Option("--text", help="Print the compact text rendering a drafter reads")
    ] = False,
    stub_depth: Annotated[
        int, typer.Option("--stub-depth", help="Deepest call depth whose stubs are listed in --text")
    ] = 2,
    depth: Annotated[
        int | None,
        typer.Option("--depth", help="In --text, page big bundles: show code only down to this depth"),
    ] = None,
    budget: Annotated[int | None, typer.Option("--budget")] = None,
    source_root: Annotated[Path | None, typer.Option("--source-root")] = None,
    root: RootOpt = None,
) -> None:
    """Build the bounded bundle for one entry point."""

    from derive_spec.assign import load as load_assign
    from derive_spec.config import load as load_config
    from derive_spec.context import build, render_text, save_bundle
    from derive_spec.index import Index
    from derive_spec.store import Ledger

    ws = workspace(root)
    _judge_counts(ws, as_json)  # a bad judge_priority_counts is a usage error (exit 2)
    config = load_config(ws.root)
    src = source_dir(ws, source_root)
    index = Index.load(ws.index_dir / "index.json")
    try:
        bundle = build(index, ws, src, entry, load_assign(ws), Ledger.load(ws), config, budget)
    except FileNotFoundError as exc:
        raise fail(missing_source(exc, src), as_json) from exc
    save_bundle(ws, bundle)
    if as_json:
        emit_json(bundle)
    elif text:
        typer.echo(render_text(bundle, stub_depth=stub_depth, code_depth=depth))
    else:
        typer.echo(f"bundle {bundle['bundle_id']}  entry {entry}")
        typer.echo(f"methods: {len(bundle['methods'])}  chars: {bundle['chars']}/{bundle['budget']}")
        typer.echo(f"read with: derive-spec context show {bundle['bundle_id']} --text")
        typer.echo(f"file: .derive-spec/bundles/{bundle['bundle_id']}.json")


@context_app.command("show")
def context_show(
    bundle_id: str,
    as_json: JsonOpt = False,
    text: Annotated[bool, typer.Option("--text", help="Compact text rendering for drafting")] = False,
    stub_depth: Annotated[
        int, typer.Option("--stub-depth", help="Deepest call depth whose stubs are listed in --text")
    ] = 2,
    depth: Annotated[
        int | None,
        typer.Option("--depth", help="In --text, page big bundles: show code only down to this depth"),
    ] = None,
    root: RootOpt = None,
) -> None:
    from derive_spec.context import render_text
    from derive_spec.workspace import read_json

    ws = workspace(root)
    bundle = read_json(ws.bundles_dir / f"{bundle_id}.json", None)
    if bundle is None:
        raise fail(f"unknown bundle {bundle_id!r}", as_json)
    if as_json:
        emit_json(bundle)
    elif text:
        typer.echo(render_text(bundle, stub_depth=stub_depth, code_depth=depth))
    else:
        typer.echo(f"bundle {bundle['bundle_id']} for {bundle['entry']['id']} ({bundle['entry']['kind']})")
        typer.echo(f"assignment: {bundle.get('module')}/{bundle.get('feature_package')}")
        if bundle.get("package_purpose"):
            typer.echo(f"purpose: {bundle['package_purpose']}")
        typer.echo(
            f"coverage windows: {len(bundle['coverage'])}, existing statements: {len(bundle['existing_statements'])}"
        )
        for m in bundle["methods"][:12]:
            label = m["names"][-1] if m.get("names") else m["name"]
            typer.echo(f"  d{m['depth']} {label} {m['file']}:{m['start']}-{m['end']}")


@context_app.command("expand")
def context_expand(
    bundle_id: str,
    symbol: Annotated[str | None, typer.Option("--symbol")] = None,
    file: Annotated[Path | None, typer.Option("--file")] = None,
    start: Annotated[int | None, typer.Option("--start")] = None,
    end: Annotated[int | None, typer.Option("--end")] = None,
    as_json: JsonOpt = False,
    source_root: Annotated[Path | None, typer.Option("--source-root")] = None,
    root: RootOpt = None,
) -> None:
    from derive_spec.config import load as load_config
    from derive_spec.context import expand
    from derive_spec.index import Index

    ws = workspace(root)
    index = Index.load(ws.index_dir / "index.json")
    try:
        bundle = expand(
            index,
            ws,
            source_dir(ws, source_root),
            bundle_id,
            symbol=symbol,
            file=str(file) if file else None,
            start=start,
            end=end,
            config=load_config(ws.root),
        )
    except FileNotFoundError as exc:
        raise fail(missing_source(exc, source_dir(ws, source_root)), as_json) from exc
    except (KeyError, ValueError) as exc:
        raise fail(str(exc), as_json) from exc
    if as_json:
        emit_json(
            {"ok": True, "coverage": bundle["coverage"], "expansions": len(bundle.get("expansions", []))}
        )
    else:
        typer.echo(
            f"bundle {bundle['bundle_id']} now has {len(bundle['coverage'])} coverage windows "
            f"({len(bundle.get('expansions', []))} expansions — `context show --text` to read the code)"
        )


@app.command()
def submit(
    file: Annotated[Path | None, typer.Argument(help="Draft submission JSON (default: stdin)")] = None,
    use_stdin: Annotated[bool, typer.Option("--stdin", help="Read the submission from stdin")] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Run every check but store nothing and burn no retry budget"),
    ] = False,
    as_json: JsonOpt = False,
    source_root: Annotated[Path | None, typer.Option("--source-root")] = None,
    root: RootOpt = None,
) -> None:
    """Intake drafted statements: schema → bundle → verify → store. --dry-run validates only."""
    import json as _json
    import sys as _sys

    from derive_spec.config import load as load_config
    from derive_spec.submit import submit as do_submit

    ws = workspace(root)
    text = _sys.stdin.read() if use_stdin or file is None else file.read_text(encoding="utf-8")
    try:
        submission = _json.loads(text)
    except _json.JSONDecodeError as exc:
        raise fail(f"submission is not JSON: {exc}", as_json) from exc
    from derive_spec.archmap import ArchMapError
    from derive_spec.archmap import load as load_map
    from derive_spec.index import Index

    index = Index.load(ws.index_dir / "index.json")
    try:
        amap = load_map(ws.arch_map) if ws.arch_map.exists() else None
    except ArchMapError as exc:
        raise fail(str(exc), as_json) from exc
    result = do_submit(
        ws,
        index,
        source_dir(ws, source_root),
        amap,
        submission,
        load_config(ws.root),
        dry_run=dry_run,
    )
    if as_json:
        emit_json(result)
    else:
        prefix = "[dry-run] " if dry_run else ""
        for a in result["accepted"]:
            typer.echo(f"{prefix}accepted {a['draft_key']} -> {a['id']}")
            for w in a.get("warnings", []):
                typer.echo(f"  {w['level']} {w['code']}: {w['message']}")
        for r in result["rejected"]:
            typer.echo(f"{prefix}rejected {r['draft_key']}")
            for f in r["findings"]:
                typer.echo(f"  {f['level']} {f['code']}: {f['message']}" if isinstance(f, dict) else f"  {f}")
    raise typer.Exit(EXIT_OK if result["ok"] else EXIT_FINDINGS)


@app.command()
def refresh(
    as_json: JsonOpt = False,
    source_root: Annotated[Path | None, typer.Option("--source-root")] = None,
    root: RootOpt = None,
) -> None:
    """Re-anchor evidence after code edits; mark moved statements as stale."""
    from derive_spec.index import Index
    from derive_spec.refresh import refresh as do_refresh

    ws = workspace(root)
    index = Index.load(ws.index_dir / "index.json")
    result = do_refresh(ws, index, source_dir(ws, source_root))
    if as_json:
        emit_json(result)
    else:
        typer.echo(f"moved: {len(result['moved'])}  stale: {len(result['stale'])}")


archmap_app = typer.Typer(name="archmap", help="Architecture map commands.", no_args_is_help=True)
app.add_typer(archmap_app, name="archmap")


@archmap_app.command("import")
def archmap_import(
    modulith: Annotated[
        Path | None,
        typer.Option(
            "--modulith", help="Target Modulith repo root (default: target_root in derive-spec.yaml)"
        ),
    ] = None,
    as_json: JsonOpt = False,
    write: Annotated[
        bool,
        typer.Option("--write/--no-write", help="Write architecture-map.yaml in the workspace (or dry-run)"),
    ] = True,
    root: RootOpt = None,
) -> None:
    """Import the target's @ApplicationModule structure as the architecture map."""
    import yaml

    from derive_spec.archmap import ArchMapError, import_modulith, parse
    from derive_spec.config import load as load_config
    from derive_spec.findings import Level
    from derive_spec.workspace import atomic_write_text

    ws = workspace(root)
    try:
        doc, warnings = import_modulith(
            target_dir(ws, modulith), set(load_config(ws.root).technical_subpackages)
        )
    except ArchMapError as exc:
        raise fail(str(exc), as_json) from exc
    _, checks = parse(doc, source=ws.arch_map.name)  # surface what `load` would reject later
    findings = warnings + checks
    ok = not any(f.level == Level.ERROR for f in findings)
    if write:
        header = "# Imported from a Spring Modulith target; adjust domain text and proposals by hand.\n"
        atomic_write_text(ws.arch_map, header + yaml.safe_dump(doc, sort_keys=False))
    if as_json:
        emit_json(
            {
                "ok": ok,
                "map": doc,
                "warnings": [f.to_dict() for f in findings],
                "written": str(ws.arch_map) if write else None,
            }
        )
    else:
        typer.echo(yaml.safe_dump(doc, sort_keys=False))
        for f in findings:  # stderr, so `--no-write > map.yaml` stays clean YAML
            typer.echo(f.render(), err=True)
        if write:
            typer.echo(f"wrote {ws.arch_map}", err=True)
    raise typer.Exit(EXIT_OK if ok else EXIT_FINDINGS)


@app.command()
def configure(
    source_root: Annotated[
        Path | None, typer.Option("--source-root", help="Legacy repo the evidence paths point into")
    ] = None,
    target_root: Annotated[
        Path | None, typer.Option("--target-root", help="Target Modulith repo (usually this workspace)")
    ] = None,
    output_dir: Annotated[
        Path | None,
        typer.Option("--output-dir", help="Where deliverables (rendered specs, reports) root"),
    ] = None,
    as_json: JsonOpt = False,
    root: RootOpt = None,
) -> None:
    """Set source/target/output paths in derive-spec.yaml; with no options, show the resolved config."""
    from derive_spec.config import CONFIG_NAME, anchor
    from derive_spec.config import configure as write_config
    from derive_spec.config import load as load_config

    ws = workspace(root)
    updates: dict[str, str] = {}
    for key, value in (("source_root", source_root), ("target_root", target_root)):
        if value is None:
            continue
        resolved = anchor(ws.root, value)  # same resolution every command applies to the stored value
        if not resolved.is_dir():
            raise fail(f"{key} {value} is not a directory (resolved to {resolved})", as_json)
        updates[key] = str(value)
    if output_dir is not None:
        resolved = anchor(ws.root, output_dir)
        # unlike the roots, the output dir may not exist yet (docs/ is typically created at setup)
        if resolved.exists() and not resolved.is_dir():
            raise fail(f"output_dir {output_dir} is not a directory (resolved to {resolved})", as_json)
        if not resolved.exists():
            try:
                resolved.mkdir(parents=True)
            except OSError as exc:
                raise fail(
                    f"output_dir {output_dir} cannot be created (resolved to {resolved}): {exc}", as_json
                ) from exc
        updates["output_dir"] = str(output_dir)
    if updates:
        write_config(ws, **updates)
    cfg = load_config(ws.root)
    path = ws.root / CONFIG_NAME
    out = {
        "ok": True,
        "workspace": str(ws.root),
        "config": str(path),
        "config_exists": path.exists(),
        "written": sorted(updates),
        "source_root": cfg.source_root,
        "target_root": cfg.target_root,
        "output_dir": cfg.output_dir,
        "source": str(cfg.source(ws.root)),
        "target": str(cfg.target(ws.root)),
        "output": str(cfg.output(ws.root)),
    }
    if as_json:
        emit_json(out)
    else:
        state = "updated" if updates else ("present" if out["config_exists"] else "absent, defaults apply")
        typer.echo(f"workspace: {ws.root}")
        typer.echo(f"config: {path} ({state})")
        for key, resolved in (
            ("source_root", out["source"]),
            ("target_root", out["target"]),
            ("output_dir", out["output"]),
        ):
            raw = out[key] if out[key] is not None else "(unset: workspace root)"
            typer.echo(f"{key}: {raw} -> {resolved}")


@app.command()
def init(
    tools: Annotated[
        str, typer.Option("--tools", help="Comma list: claude,copilot,codex")
    ] = "claude,copilot,codex",
    force: Annotated[bool, typer.Option("--force", help="Overwrite locally edited files")] = False,
    as_json: JsonOpt = False,
    root: RootOpt = None,
) -> None:
    """Install skills and the drafter subagent into the agents' config directories."""
    from derive_spec.integrations.installer import init_tools

    ws = workspace(root)
    ids = [t.strip() for t in tools.split(",") if t.strip()]
    try:
        report = init_tools(ws, ids, force)
    except (KeyError, FileExistsError) as exc:
        raise fail(str(exc), as_json) from exc
    if as_json:
        emit_json({"ok": True, "tools": report})
    else:
        for tool, r in report.items():
            for w in r["written"]:
                typer.echo(f"  wrote {w}")
            for k in r["kept"]:
                typer.echo(f"  kept  {k} (unchanged)")
            typer.echo(f"{tool}: invoke as {r['invoke']}")


@assign_app.command("suggest")
def assign_suggest(
    as_json: JsonOpt = False,
    apply_: Annotated[
        bool, typer.Option("--apply", help="Write 'auto' suggestions into assignment.json")
    ] = False,
    source_root: Annotated[Path | None, typer.Option("--source-root")] = None,
    target_root: Annotated[
        Path | None,
        typer.Option(
            "--target-root", help="Modulith repo for the target-class signal (default: derive-spec.yaml)"
        ),
    ] = None,
    root: RootOpt = None,
) -> None:
    """Score unassigned entry points against the architecture map."""
    from derive_spec.archmap import ArchMapError
    from derive_spec.archmap import load as load_map
    from derive_spec.assign import load as load_assign
    from derive_spec.assign import save as save_assign
    from derive_spec.assign_scoring import suggest
    from derive_spec.index import Index

    ws = workspace(root)
    try:
        amap = load_map(ws.arch_map)
    except ArchMapError as exc:
        raise fail(str(exc), as_json) from exc
    from derive_spec.config import load as load_config

    index = Index.load(ws.index_dir / "index.json")
    current = load_assign(ws)
    # The target-class signal only runs against a repo someone named: the flag, or a configured target_root.
    tgt = target_dir(ws, target_root) if target_root or load_config(ws.root).target_root else None
    suggestions = suggest(index, amap, current, target_root=tgt)
    if apply_:
        for s in suggestions:
            if s.status == "auto" and s.top:
                module, fp = s.top.split("/", 1)
                current[s.symbol] = {
                    "module": module,
                    "feature_package": fp,
                    "status": "auto",
                    "by": "suggest",
                    "at": "auto",
                }
    if apply_:
        save_assign(ws, current)
    if as_json:
        emit_json({"ok": True, "applied": apply_, "suggestions": [s.as_json() for s in suggestions]})
    else:
        for s in suggestions:
            top = s.scores.get(s.top, 0) if s.top else 0
            typer.echo(f"{s.status:<13} {s.display:<45} top={s.top} ({top})")


@archmap_app.command("approve")
def archmap_approve(
    placement: Annotated[str, typer.Argument(help="<module>/<feature-package>")],
    by: Annotated[str, typer.Option("--by")] = "human",
    as_json: JsonOpt = False,
    root: RootOpt = None,
) -> None:
    """Approve a proposed feature package (proposed: false + approved_by)."""
    import yaml

    ws = workspace(root)
    raw = yaml.safe_load(ws.arch_map.read_text(encoding="utf-8"))
    module, _, fp = placement.partition("/")
    mods = raw.get("modules") or {}
    entries = (mods.get(module) or {}).get("feature_packages") or []
    hit = None
    for entry in entries:
        if entry == fp:
            hit = fp
            entries.remove(entry)
            entries.append({"name": fp, "proposed": False, "approved_by": by})
            break
        if isinstance(entry, dict) and entry.get("name") == fp:
            entry["proposed"] = False
            entry["approved_by"] = by
            hit = fp
            break
    if hit is None:
        raise fail(f"{placement} not found in {ws.arch_map}", as_json)
    ws.arch_map.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")
    if as_json:
        emit_json({"ok": True, "approved": placement, "by": by})
    else:
        typer.echo(f"approved {placement} (by {by})")


@assign_app.command("clusters")
def assign_clusters(
    as_json: JsonOpt = False,
    write: Annotated[bool, typer.Option("--write")] = True,
    root: RootOpt = None,
) -> None:
    """Louvain-cluster the call graph and flag assignments that cluster apart."""
    from derive_spec.assign import load as load_assign
    from derive_spec.cluster import communities, cross_check
    from derive_spec.index import Index
    from derive_spec.workspace import atomic_write_text

    ws = workspace(root)
    index = Index.load(ws.index_dir / "index.json")
    comms = communities(index)
    mismatches = cross_check(index, load_assign(ws))
    if as_json:
        emit_json(
            {
                "ok": True,
                "communities": len(comms),
                "sizes": sorted(len(c) for c in comms)[::-1][:10],
                "review": mismatches,
            }
        )
    else:
        typer.echo(f"{len(comms)} communities; {len(mismatches)} assignments to review")
        for m in mismatches:
            typer.echo(f"  {m['symbol']}: assigned {m['module']}, community prefers {m['community_prefers']}")
    if write:
        lines = ["# Call-graph clustering (Louvain, seed 42)", ""]
        for i, c in enumerate(sorted(comms, key=len, reverse=True)):
            lines.append(f"## Community {i} ({len(c)} types)")
            for t in sorted(c)[:40]:
                lines.append(f"- {t}")
        lines.append("\n## Assignments that cluster apart from their module")
        for m in mismatches:
            lines.append(
                f"- `{m['symbol']}` → {m['module']} (community: {m['community_prefers']}, votes {m['votes']})"
            )
        from derive_spec.config import resolve_output

        path = resolve_output(ws.root) / "reports" / "clusters.md"  # a deliverable report; state stays put
        atomic_write_text(path, "\n".join(lines) + "\n")
        if not as_json:
            typer.echo(f"wrote {path}")


# --------------------------------------------------------------------------- judge, review, metrics (Phase 8)


@app.command()
def judge(
    as_json: JsonOpt = False,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="List what would be judged; ask nothing")
    ] = False,
    limit: Annotated[int | None, typer.Option("--limit")] = None,
    statement: Annotated[str | None, typer.Option("--statement", help="Judge one statement id")] = None,
    quality_only: Annotated[
        bool, typer.Option("--quality-only", help="Only label quality (skip the verdict pass)")
    ] = False,
    priority_only: Annotated[
        bool, typer.Option("--priority-only", help="Only ask the priority question (back-fill P0/P1/P2)")
    ] = False,
    quality_evidence: Annotated[
        bool,
        typer.Option(
            "--quality-evidence",
            help="Also show the cited code to the quality question (the verdict question always gets it)",
        ),
    ] = False,
    evaluate: Annotated[
        bool, typer.Option("--eval", help="Score a question against people's labels; writes nothing")
    ] = False,
    question: Annotated[str, typer.Option("--question", help="With --eval: quality | priority")] = "quality",
    labels: Annotated[
        Path | None,
        typer.Option("--labels", help="With --eval: JSON {statement id: quality label | P0/P1/P2}"),
    ] = None,
    no_examples: Annotated[
        bool, typer.Option("--no-examples", help="With --eval: ask without examples (the baseline)")
    ] = False,
    source_root: Annotated[Path | None, typer.Option("--source-root")] = None,
    root: RootOpt = None,
) -> None:
    """Ask the local Ollama System One judge whether cited code supports each verified statement, and
    whether each requirement is a business rule, an implementation detail, or a legacy quirk."""
    import json as _json

    from derive_spec.judge import JudgeError, eval_priority, eval_quality, judge_pending, judge_statement

    ws = workspace(root)
    if evaluate:
        if question not in ("quality", "priority"):
            raise fail(f"unknown --question {question!r}; use: quality, priority", as_json)
        scorer = eval_priority if question == "priority" else eval_quality
        try:
            given = _json.loads(labels.read_text(encoding="utf-8")) if labels else None
            out = scorer(ws, given, use_examples=not no_examples)
        except (JudgeError, ValueError, OSError) as exc:
            raise fail(str(exc), as_json) from exc
        if as_json:
            emit_json({"ok": True, **out})
            return
        if not out["n"]:
            how = "--priority" if question == "priority" else "--quality"
            typer.echo(f"no labelled statements: record labels with `review set {how}` or pass --labels")
            return
        for r in out["rows"]:
            mark = "" if r["truth"] == r["predicted"] else "  x"
            typer.echo(
                f"{r['id']}  truth={r['truth']:<22} got={r['predicted']:<22} conf={r['confidence']:.2f}{mark}"
            )
        per = ", ".join(f"{k} {v['correct']}/{v['n']}" for k, v in out["per_label"].items())
        mode = "with examples" if out["examples"] else "no examples"
        typer.echo(f"{out['correct']}/{out['n']} correct ({mode}) — {per}")
        return
    src = source_dir(ws, source_root)
    if dry_run:  # list the work without waking the model — with or without --statement
        from derive_spec.judge import candidates, priority_pending, quality_pending

        wanted = (lambda sid: sid == statement) if statement else (lambda sid: True)
        out = {
            "ok": True,
            "dry_run": True,
            "candidates": []
            if quality_only or priority_only
            else [
                {"id": c.id, "module": c.module, "feature_package": c.feature_package}
                for c in candidates(ws, src)
                if wanted(c.id)
            ],
            "quality_pending": [] if priority_only else [sid for sid in quality_pending(ws) if wanted(sid)],
            "priority_pending": [] if quality_only else [sid for sid in priority_pending(ws) if wanted(sid)],
        }
        if as_json:
            emit_json(out)
        else:
            for c in out["candidates"]:
                typer.echo(f"{c['id']}  {c['module']}/{c['feature_package']}")
            typer.echo(
                f"{len(out['candidates'])} verdict candidates, {len(out['quality_pending'])} quality labels and "
                f"{len(out['priority_pending'])} priorities pending",
                err=True,
            )
        return
    try:
        if statement:
            result = judge_statement(ws, src, statement, dry_run=dry_run, quality_evidence=quality_evidence)
            quality, rating = result.pop("quality"), result.pop("priority")
            out = {
                "ok": True,
                "results": [{"id": statement, "judge": result, "quality": quality, "priority": rating}],
            }
        else:
            results = judge_pending(
                ws,
                src,
                limit=limit,
                dry_run=dry_run,
                quality_only=quality_only,
                quality_evidence=quality_evidence,
                priority_only=priority_only,
            )
            out = {"ok": True, "results": results}
    except (JudgeError, KeyError) as exc:
        raise fail(str(exc), as_json) from exc
    if as_json:
        emit_json(out)
    else:
        prefix = "[dry-run] " if dry_run else ""
        for r in out["results"]:
            parts = []
            if "judge" in r:
                j = r["judge"]
                parts.append(f"{j['verdict']} (support {j['support']}, confidence {j.get('confidence')})")
            if "quality" in r:
                parts.append(f"quality {r['quality']['label']} ({r['quality']['confidence']:.2f})")
            if "priority" in r:
                parts.append(f"priority {r['priority']['label']}")
            typer.echo(f"{prefix}{r['id']}: " + "; ".join(parts))
        if not out["results"]:
            typer.echo("nothing to judge (no verified statements awaiting judgement or a quality label)")


referee_app = typer.Typer(
    name="referee",
    help="Host-agent citation referee and P0 panel: issue briefs, record the answers (advisory).",
    no_args_is_help=True,
)
app.add_typer(referee_app, name="referee")


@referee_app.command("briefs")
def referee_briefs(
    module: Annotated[str | None, typer.Option("--module")] = None,
    fp: Annotated[str | None, typer.Option("--fp", help="Feature package")] = None,
    statement: Annotated[str | None, typer.Option("--statement", help="One statement id")] = None,
    all_: Annotated[bool, typer.Option("--all", help="Brief every live statement, answered or not")] = False,
    out: Annotated[
        Path | None, typer.Option("--out", help="Write one file per brief into this folder")
    ] = None,
    source_root: Annotated[Path | None, typer.Option("--source-root")] = None,
    as_json: JsonOpt = False,
    root: RootOpt = None,
) -> None:
    """Referee briefs (statement + cited code in context) for live statements without a current verdict,
    and P0-panel briefs for each P0 statement's unanswered slots. Hand each brief to its own fresh subagent."""
    from derive_spec.index import Index
    from derive_spec.referee import briefs, write_briefs

    ws = workspace(root)
    src = source_dir(ws, source_root)
    items = briefs(
        ws,
        Index.load(ws.index_dir / "index.json"),
        src,
        module=module,
        fp=fp,
        statement_id=statement,
        all_=all_,
        judge_counts=_judge_counts(ws, as_json),
    )
    files = [str(p) for p in write_briefs(out, items)] if out else []
    counts = {
        "referee": sum(b["kind"] == "referee" for b in items),
        "panel": sum(b["kind"] == "p0-panel" for b in items),
    }
    if as_json:
        emit_json({"ok": True, **counts, "files": files, "briefs": [] if out else items})
    else:
        typer.echo(f"{counts['referee']} referee brief(s), {counts['panel']} panel brief(s)")
        for f in files:
            typer.echo(f"  {f}")


@referee_app.command("record")
def referee_record(
    file: Annotated[Path | None, typer.Argument(help="Answers JSON (default: stdin)")] = None,
    use_stdin: Annotated[bool, typer.Option("--stdin", help="Read the answers from stdin")] = False,
    source_root: Annotated[Path | None, typer.Option("--source-root")] = None,
    as_json: JsonOpt = False,
    root: RootOpt = None,
) -> None:
    """Validate and record referee and P0-panel answers ({"answers": [...]}). Exit 1 when any is refused
    (stale, unknown statement, bad shape, or a corrected location that does not quote the source)."""
    import json as _json
    import sys as _sys

    from derive_spec.referee import record

    ws = workspace(root)
    text = _sys.stdin.read() if use_stdin or file is None else file.read_text(encoding="utf-8")
    try:
        payload = _json.loads(text)
    except _json.JSONDecodeError as exc:
        raise fail(f"answers are not JSON: {exc}", as_json) from exc
    result = record(ws, source_dir(ws, source_root), payload)
    if as_json:
        emit_json(result)
    else:
        typer.echo(f"{len(result['recorded'])} recorded, {len(result['refused'])} refused")
        for item in result["refused"]:
            for f in item["findings"]:
                typer.echo(f"  {item.get('statement_id')}: {f['code']} {f['message']}")
    raise typer.Exit(EXIT_OK if result["ok"] else EXIT_FINDINGS)


fold_app = typer.Typer(
    name="fold",
    help="Fold duplicate statements into one: `fold candidates`, then `fold --stdin [--dry-run]`.",
    invoke_without_command=True,
)
app.add_typer(fold_app, name="fold")


@fold_app.callback()
def fold_main(
    ctx: typer.Context,
    use_stdin: Annotated[bool, typer.Option("--stdin", help="Read the fold submission from stdin")] = False,
    file: Annotated[Path | None, typer.Option("--file", help="Read the fold submission from a file")] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Check everything, write nothing")] = False,
    as_json: JsonOpt = False,
    root: RootOpt = None,
) -> None:
    """Apply the agent's folds ({"folds": [{keep, fold, reason}], "keep_separate": [{ids, reason}]}) — all of
    them or none. Exit 1 on any refusal (unknown id, conflict, or a fold with no shared cited range)."""
    import json as _json
    import sys as _sys

    if ctx.invoked_subcommand:
        return
    if not use_stdin and file is None:
        raise fail("pass --stdin or --file with the fold submission (or run `fold candidates`)", as_json)
    from derive_spec.fold import submit as fold_submit

    ws = workspace(root)
    text = _sys.stdin.read() if use_stdin else file.read_text(encoding="utf-8")
    try:
        submission = _json.loads(text)
    except _json.JSONDecodeError as exc:
        raise fail(f"fold submission is not JSON: {exc}", as_json) from exc
    result = fold_submit(ws, submission, dry_run=dry_run)
    if as_json:
        emit_json(result)
    else:
        verb = "would fold" if dry_run else "folded"
        for item in result["applied"]:
            typer.echo(f"{verb} {', '.join(item['fold'])} into {item['keep']}")
        for f in result["findings"]:
            typer.echo(f"  {f.get('element') or ''} {f['code']} {f['message']}")
    raise typer.Exit(EXIT_OK if result["ok"] else EXIT_FINDINGS)


@fold_app.command("candidates")
def fold_candidates(
    module: Annotated[str | None, typer.Option("--module", help="M or M/FP: groups touching it")] = None,
    as_json: JsonOpt = False,
    root: RootOpt = None,
) -> None:
    """Groups of live statements whose cited ranges overlap in the same file (across packages)."""
    from derive_spec.fold import candidates

    groups = candidates(workspace(root), module)
    if as_json:
        emit_json({"ok": True, "groups": groups, "count": len(groups)})
    else:
        for g in groups:
            typer.echo(" + ".join(f"{m['id']} ({m['package']})" for m in g["members"]))
        typer.echo(f"{len(groups)} candidate group(s)", err=True)


review_app = typer.Typer(name="review", help="Human review marks and the review queue.", no_args_is_help=True)
app.add_typer(review_app, name="review")


@review_app.command("list")
def review_list(as_json: JsonOpt = False, root: RootOpt = None) -> None:
    """Statements awaiting a human decision, judged-unsupported first."""
    from derive_spec.review import review_queue

    ws = workspace(root)
    queue = review_queue(ws, judge_counts=_judge_counts(ws, as_json))
    if as_json:
        emit_json({"queue": queue, "depth": len(queue)})
    else:
        for item in queue:
            typer.echo(
                f"{item['id']}  [{item['urgency']}]  [{item['priority']}]  [{item['basis']}]  "
                f"{item['module']}/{item['feature_package']}  "
                f"{item['title']}  ({item['reason']})"
            )
        typer.echo(f"{len(queue)} awaiting review", err=True)


@review_app.command("set")
def review_set(
    statement_id: Annotated[str, typer.Argument(help="Statement id, e.g. CASE-001")],
    status: Annotated[str, typer.Option("--status", help="accepted | needs-edits | rejected")],
    by: Annotated[str, typer.Option("--by", help="Reviewer's name")],
    note: Annotated[str, typer.Option("--note")] = "",
    quality: Annotated[
        str | None,
        typer.Option("--quality", help="Your label: business_rule | implementation_detail | legacy_quirk"),
    ] = None,
    example: Annotated[
        bool, typer.Option("--example", help="Also use this requirement as a judge example for its label")
    ] = False,
    priority: Annotated[
        str | None,
        typer.Option(
            "--priority", help="Your P0 | P1 | P2 (wins over the drafted one; --note is the reason)"
        ),
    ] = None,
    as_json: JsonOpt = False,
    root: RootOpt = None,
) -> None:
    """Record a human review decision. 'rejected' also flips the ledger status; --quality/--example feed the
    judge's quality question (its evaluation set and its examples); --priority sets the statement's priority."""
    from derive_spec.review import set_review
    from derive_spec.store import Ledger

    ws = workspace(root)
    try:
        entry = set_review(
            ws,
            Ledger.load(ws),
            statement_id,
            status,
            by,
            note,
            quality=quality,
            example=example,
            priority=priority,
        )
    except (KeyError, ValueError) as exc:
        raise fail(str(exc), as_json) from exc
    if as_json:
        emit_json({"ok": True, "entry": entry})
    else:
        typer.echo(f"{statement_id}: review {entry['review']['status']} by {entry['review']['by']}")


@app.command()
def metrics(as_json: JsonOpt = False, root: RootOpt = None) -> None:
    """Submission, store, judge and review metrics from the workspace's own artifacts."""
    from derive_spec.metrics import compute, render_text

    ws = workspace(root)
    _judge_counts(ws, as_json)  # a bad judge_priority_counts is a usage error (exit 2)
    out = compute(ws)
    if as_json:
        emit_json(out)
    else:
        typer.echo(render_text(out))


# --------------------------------------------------------------------------- proposal packages

proposal_app = typer.Typer(
    name="proposal", help="Full OpenSpec proposal packages (proposal, design, tasks).", no_args_is_help=True
)
app.add_typer(proposal_app, name="proposal")


@proposal_app.command("facts")
def proposal_facts(
    module: Annotated[str, typer.Option("--module")],
    fp: Annotated[str, typer.Option("--fp")],
    as_json: JsonOpt = True,
    target_root: Annotated[Path | None, typer.Option("--target-root")] = None,
    root: RootOpt = None,
) -> None:
    """The computed facts a proposal plan must rest on: live statements with gaps and labels, tables
    touched, legacy entry points, the target package layout."""
    from derive_spec.index import Index
    from derive_spec.proposal import facts

    ws = workspace(root)
    _judge_counts(ws, as_json)  # a bad judge_priority_counts is a usage error (exit 2)
    index = Index.load(ws.index_dir / "index.json")
    emit_json(facts(ws, index, module, fp, target_dir(ws, target_root)))


@proposal_app.command("submit")
def proposal_submit(
    use_stdin: Annotated[bool, typer.Option("--stdin", help="Read the plan JSON from stdin")] = False,
    file: Annotated[Path | None, typer.Argument(help="Plan JSON (default: stdin)")] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Check only; store nothing")] = False,
    as_json: JsonOpt = False,
    root: RootOpt = None,
) -> None:
    """Verify a proposal plan (coverage, gaps addressed, product-facing wording) and store it."""
    import json as _json
    import sys as _sys

    from derive_spec.proposal import submit_plan

    ws = workspace(root)
    text = _sys.stdin.read() if use_stdin or file is None else file.read_text(encoding="utf-8")
    try:
        plan = _json.loads(text)
    except _json.JSONDecodeError as exc:
        raise fail(f"plan is not JSON: {exc}", as_json) from exc
    if not isinstance(plan, dict):
        raise fail("plan must be a JSON object", as_json)
    result = submit_plan(ws, plan, dry_run=dry_run)
    if as_json:
        emit_json(result)
    else:
        for f in result["findings"]:
            typer.echo(
                f"{f['level']} {f['code']} {f.get('element') or f.get('pointer') or ''}: {f['message']}"
            )
        state = "stored" if result["stored"] else ("ok (dry run)" if result["ok"] else "rejected")
        typer.echo(f"plan {state}")
    raise typer.Exit(EXIT_OK if result["ok"] else EXIT_FINDINGS)


@proposal_app.command("check")
def proposal_check(
    module: Annotated[str, typer.Option("--module")],
    fp: Annotated[str, typer.Option("--fp")],
    as_json: JsonOpt = False,
    root: RootOpt = None,
) -> None:
    """The definition of done for a package: OpenSpec's artifact contract, the target repo's rules, and a
    product manager and a developer both served. Exit 1 on any error."""
    from derive_spec.findings import summary
    from derive_spec.proposal import check
    from derive_spec.render.openspec import change_name

    ws = workspace(root)
    try:
        found = check(ws, ws.root, module, fp, change_name(module, fp))
    except ValueError as exc:  # a bad derive-spec.yaml setting (p0_share_max)
        raise fail(str(exc), as_json) from exc
    counts = summary(found)
    if as_json:
        emit_json({"ok": counts["errors"] == 0, "summary": counts, "findings": [f.to_dict() for f in found]})
    else:
        for f in found:
            typer.echo(f.render())
        typer.echo(f"{counts['errors']} errors, {counts['warnings']} warnings")
    raise typer.Exit(EXIT_OK if counts["errors"] == 0 else EXIT_FINDINGS)


# --------------------------------------------------------------------------- hand-off (Phase 9)

handoff_app = typer.Typer(
    name="handoff", help="Label derived requirements against the target repo.", no_args_is_help=True
)
app.add_typer(handoff_app, name="handoff")


def _module_fp(module: str) -> tuple[str, str | None]:
    if "/" in module:
        mod, fp = module.split("/", 1)
        return mod, fp
    return module, None


@handoff_app.command("plan")
def handoff_plan(
    module: Annotated[str | None, typer.Option("--module", help="module or module/feature-package")] = None,
    as_json: JsonOpt = True,
    root: RootOpt = None,
) -> None:
    """Agent-facing packet of verified/judged statements with their legacy evidence."""
    from derive_spec.handoff import plan

    mod, fp = _module_fp(module) if module else (None, None)
    emit_json(plan(workspace(root), mod, fp))


@handoff_app.command("record")
def handoff_record(
    use_stdin: Annotated[bool, typer.Option("--stdin", help="Read {'labels': [...]} from stdin")] = False,
    as_json: JsonOpt = False,
    target_root: Annotated[Path | None, typer.Option("--target-root")] = None,
    root: RootOpt = None,
) -> None:
    """Record added/modified/satisfied labels; target evidence is required for modified/satisfied."""
    import json as _json
    import sys as _sys

    from derive_spec.handoff import record

    if not use_stdin:
        raise fail("handoff record reads from stdin (--stdin)", as_json)
    ws = workspace(root)
    try:
        payload = _json.loads(_sys.stdin.read())
    except _json.JSONDecodeError as exc:
        raise fail(f"labels payload is not JSON: {exc}", as_json) from exc
    labels = payload.get("labels") if isinstance(payload, dict) else None
    if not isinstance(labels, list):
        raise fail("payload needs a 'labels' list", as_json)
    result = record(ws, labels, target_dir(ws, target_root))
    if as_json:
        emit_json(result)
    else:
        for r in result["recorded"]:
            typer.echo(f"recorded {r['id']}: {r['verdict']}")
        for f in result["findings"]:
            typer.echo(f"{f['level']} {f['code']}: {f['message']}", err=True)
    if result["findings"]:
        raise typer.Exit(EXIT_FINDINGS)


@handoff_app.command("tasks")
def handoff_tasks(
    module: Annotated[str, typer.Option("--module")],
    fp: Annotated[str, typer.Option("--fp")],
    target_root: Annotated[Path | None, typer.Option("--target-root")] = None,
    as_json: JsonOpt = True,
    root: RootOpt = None,
) -> None:
    """tasks.md content for the change: one task per scenario of added/modified statements."""
    from derive_spec.handoff import tasks

    ws = workspace(root)
    emit_json(tasks(ws, module, fp, target_dir(ws, target_root)))


@handoff_app.command("report")
def handoff_report(
    module: Annotated[str | None, typer.Option("--module")] = None,
    as_json: JsonOpt = True,
    root: RootOpt = None,
) -> None:
    """Hand-off coverage per package: verdict counts and unlabeled statement ids."""
    from derive_spec.handoff import report

    emit_json(report(workspace(root), module))


if __name__ == "__main__":
    app()
