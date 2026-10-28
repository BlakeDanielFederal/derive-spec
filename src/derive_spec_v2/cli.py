"""Command line interface for derive-spec v2."""

from __future__ import annotations

import typer

from derive_spec_v2 import __version__

app = typer.Typer(
    name="ds2",
    help="Autonomous legacy-to-OpenSpec pipeline: extract business rules, group them, "
    "and create OpenSpec proposal packages through any AI coding CLI.",
    no_args_is_help=True,
)


@app.callback()
def _main() -> None:
    """derive-spec v2 — legacy code in, OpenSpec proposal packages out."""


@app.command()
def version() -> None:
    """Print the derive-spec v2 version."""
    typer.echo(f"ds2 {__version__}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
