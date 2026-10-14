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


def emit_json(data: Any) -> None:
    sys.stdout.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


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
        Path | None, typer.Option("--source-root", help="Root evidence paths are relative to")
    ] = None,
    map_file: Annotated[
        Path | None, typer.Option("--map", help="architecture-map.yaml (enables E_PLACEMENT)")
    ] = None,
) -> None:
    """Verify SpecStatements against the code (schema, citations, symbols, literals, placement)."""
    import json as _json

    from derive_spec.archmap import ArchMapError
    from derive_spec.archmap import load as load_map
    from derive_spec.findings import failed, summary
    from derive_spec.index import Index
    from derive_spec.verify import verify_document

    root = (source_root or Path.cwd()).resolve()
    try:
        doc = _json.loads(file.read_text(encoding="utf-8"))
    except (OSError, _json.JSONDecodeError) as exc:
        raise fail(f"cannot read {file}: {exc}", as_json, EXIT_USAGE) from exc
    try:
        index = Index.load(index_file or root / ".derive-spec/index/index.json")
    except (OSError, _json.JSONDecodeError) as exc:
        raise fail(f"cannot read index: {exc}", as_json, EXIT_USAGE) from exc
    amap = None
    if (map_file or root / "architecture-map.yaml").exists():
        try:
            amap = load_map(map_file or root / "architecture-map.yaml")
        except ArchMapError as exc:
            raise fail(str(exc), as_json, EXIT_USAGE) from exc
    findings = verify_document(doc, index=index, source_root=root, archmap=amap, input_name=str(file))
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
        Path | None, typer.Option("--source-root", help="Repo the evidence paths belong to")
    ] = None,
    root: RootOpt = None,
    gate: Annotated[bool, typer.Option("--gate", help="Run `openspec validate --strict` afterwards")] = False,
) -> None:
    """Render verified statements to OpenSpec (change or baseline) plus traceability sidecars."""
    from derive_spec.render.openspec import render_baseline, render_change
    from derive_spec.render.traceability import build as build_trace
    from derive_spec.render.traceability import write as write_trace
    from derive_spec.store import Ledger, load_doc

    ws = workspace(root)
    ledger = Ledger.load(ws)
    src = (source_root or ws.root).resolve()
    targets: set[tuple[str, str]] = set()
    for entry in ledger.entries.values():
        if entry.get("status") in {"accepted", "verified", "judged"}:
            targets.add((entry["module"], entry["feature_package"]))
    if module and fp:
        targets &= {(module, fp)}
    written: list[str] = []
    for m, f in sorted(targets):
        document = load_doc(ws, m, f)
        purpose = (document["packages"] or [{}])[0].get("purpose") or "TBD"
        gaps = [
            {"id": s["id"], "statement": s["title"], "gap": g}
            for s in document["statements"]
            for g in s.get("gaps", [])
        ]
        if mode == "change":
            for path in render_change(ws.root, m, f, purpose, document["statements"], gaps):
                written.append(str(path))
        else:
            written.append(str(render_baseline(ws, m, f, purpose, document["statements"])))
        written.append(str(write_trace(ws, m, f, build_trace(ws, m, f, document, src, source_commit=None))))
    gate_result: dict = {}
    if gate:
        from derive_spec.render.gate import run as run_gate

        ok, report = run_gate(ws.root, mode)
        gate_result = {"ok": ok, "report": report}
    if as_json:
        emit_json({"ok": True, "mode": mode, "written": written, **({"gate": gate_result} if gate else {})})
    else:
        for w in written:
            typer.echo(w)
        if gate:
            typer.echo("openspec validate: " + ("passed" if gate_result["ok"] else "FAILED"))
    raise typer.Exit(EXIT_FINDINGS if gate and not gate_result["ok"] else EXIT_OK)


if __name__ == "__main__":
    app()
