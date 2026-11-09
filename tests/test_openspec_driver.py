"""The openspec driver's handoff calls, with a faked subprocess (default suite)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from derive_spec_v2.propose import openspec_cli as osc


class FakeOpenSpec:
    """Records every argv; replies with scripted stdout per first-arg prefix."""

    def __init__(self, replies: dict[str, tuple[int, str]] | None = None) -> None:
        self.calls: list[tuple[list[str], str]] = []
        self.replies = replies or {}

    def __call__(self, argv, cwd=None, **kwargs):  # noqa: ANN001, ANN003
        self.calls.append((list(argv[1:]), str(cwd)))
        key = " ".join(argv[1:3])
        code, stdout = next(
            (reply for prefix, reply in self.replies.items() if key.startswith(prefix)), (0, "")
        )
        return subprocess.CompletedProcess(argv, code, stdout, "")


@pytest.fixture
def fake(monkeypatch) -> FakeOpenSpec:  # type: ignore[no-untyped-def]
    recorder = FakeOpenSpec()
    monkeypatch.setattr(osc.shutil, "which", lambda name: "/usr/local/bin/openspec")
    monkeypatch.setattr(osc.subprocess, "run", recorder)
    return recorder


def test_init_target_pins_profile_and_takes_tools(fake: FakeOpenSpec, tmp_path: Path) -> None:
    target = tmp_path / "target"
    osc.init_target(target, "claude")
    argv, cwd = fake.calls[-1]
    assert argv == [
        "init",
        str(target),
        "--tools",
        "claude",
        "--profile",
        "core",
        "--no-animation",
        "--no-copilot-cloud",
    ]
    assert cwd == str(tmp_path)
    osc.init_target(target, "github-copilot")
    assert fake.calls[-1][0][3] == "github-copilot"


@pytest.mark.parametrize(
    ("printed", "parsed", "supported"),
    [
        ("1.14.0\n", "1.14.0", False),
        ("1.15.0\n", "1.15.0", True),
        ("openspec version 1.16.2", "1.16.2", True),
        ("2.0.0-beta.1", "2.0.0", True),
    ],
)
def test_version_probe(
    fake: FakeOpenSpec, tmp_path: Path, printed: str, parsed: str, supported: bool
) -> None:
    fake.replies = {"--version": (0, printed)}
    version = osc.cli_version(tmp_path)
    assert fake.calls[-1][0] == ["--version"]
    assert version == parsed
    assert osc.version_at_least(version) is supported


def test_unparseable_version_is_none(fake: FakeOpenSpec, tmp_path: Path) -> None:
    fake.replies = {"--version": (0, "dev build")}
    assert osc.cli_version(tmp_path) is None
    assert osc.version_at_least("dev build") is False


def test_version_floor_compares_numerically() -> None:
    assert osc.version_at_least("1.15.0", "1.15.0")
    assert osc.version_at_least("1.100.0", "1.15.0")
    assert not osc.version_at_least("1.9.9", "1.15.0")


def test_schema_validate_argv_and_results(fake: FakeOpenSpec, tmp_path: Path) -> None:
    fake.replies = {"schema validate": (0, json.dumps({"name": "legacy-port", "valid": True, "issues": []}))}
    payload = osc.schema_validate(tmp_path, "legacy-port")
    assert fake.calls[-1] == (["schema", "validate", "legacy-port", "--json"], str(tmp_path))
    assert osc.schema_validate_result(payload) == (True, [])

    # failures exit 1 with the JSON on stdout — parsed, not raised
    bad = {"valid": False, "issues": [{"level": "error", "path": "schema.yaml", "message": "broken"}]}
    fake.replies = {"schema validate": (1, json.dumps(bad))}
    ok, issues = osc.schema_validate_result(osc.schema_validate(tmp_path, "legacy-port"))
    assert not ok and issues == ["[ERROR] schema.yaml: broken"]

    fake.replies = {"schema validate": (1, json.dumps({"valid": False, "error": "Schema 'x' not found"}))}
    ok, issues = osc.schema_validate_result(osc.schema_validate(tmp_path, "x"))
    assert not ok and issues == ["Schema 'x' not found"]


def test_missing_cli_raises_for_the_probe(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(osc.shutil, "which", lambda name: None)
    with pytest.raises(osc.OpenSpecError, match="not on PATH"):
        osc.cli_version(tmp_path)


def test_write_config_keeps_the_top_level_keys_it_does_not_own(tmp_path: Path) -> None:
    """6.3: propose owns schema, context, and rules; a parity declaration (or any other
    key) survives with its value."""
    import yaml

    config = osc.workspace_config_path(tmp_path)
    config.parent.mkdir(parents=True)
    config.write_text(
        "schema: spec-driven\ncontext: old\nrules:\n  proposal: [old]\n"
        "parity:\n  interface: http\n  legacyUrl: http://localhost:15000\nnotes: keep me\n",
        encoding="utf-8",
    )
    osc.write_config(tmp_path, "Payroll runs on a 4-4-5 calendar", osc.DEFAULT_RULES)
    written = yaml.safe_load(config.read_text(encoding="utf-8"))
    assert written["parity"] == {"interface": "http", "legacyUrl": "http://localhost:15000"}
    assert written["notes"] == "keep me"
    assert written["context"] == "Payroll runs on a 4-4-5 calendar"
    assert written["rules"]["proposal"] == osc.DEFAULT_RULES["proposal"]
    assert list(written) == ["schema", "context", "rules", "parity", "notes"]
