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


if __name__ == "__main__":
    app()
