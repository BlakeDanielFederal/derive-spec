"""CLI smoke tests."""

from __future__ import annotations

from typer.testing import CliRunner

from derive_spec_v2 import __version__
from derive_spec_v2.cli import app


def test_help_lists_command_surface() -> None:
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "ds2" in result.output


def test_version() -> None:
    result = CliRunner().invoke(app, ["version"])
    assert result.exit_code == 0
    assert __version__ in result.output
