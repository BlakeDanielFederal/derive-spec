"""The operator skills (add-ds2-skills): install/list with the keep-when-edited record,
and the lint every shipped skill passes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from derive_spec_v2 import skills
from derive_spec_v2.cli import app
from derive_spec_v2.skills import SKILL_NAMES, inventory, record_path, skill_rel

# ---------------------------------------------------------------------------
# install and list (D2, D3), over a stand-in bundle so the rule is tested apart from the texts


def fake_text(name: str, version: int = 1) -> bytes:
    return f"---\nname: {name}\ndescription: stand-in {name}\n---\nversion {version}\n".encode()


@pytest.fixture
def shipped(monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    """The bundle install and list see; tests change it to ship a newer package."""
    texts = {name: fake_text(name) for name in SKILL_NAMES}
    monkeypatch.setattr(skills, "bundle", lambda: dict(texts))
    return texts


def cli(*args: str) -> tuple[int, dict[str, Any]]:
    result = CliRunner().invoke(app, [*args, "--json"])
    return result.exit_code, json.loads(result.output)


def recorded(ws: Path) -> dict[str, str]:
    return json.loads(record_path(ws).read_text())["written"]


def test_a_fresh_workspace_gets_every_skill_and_a_record(tmp_path: Path, shipped: dict[str, bytes]) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    code, payload = cli("skills", "install", "--into", str(ws))
    assert code == 0, payload
    assert payload["written"] == [skill_rel(name) for name in SKILL_NAMES]
    assert payload["kept"] == [] and payload["unchanged"] == [] and payload["findings"] == []
    for name in SKILL_NAMES:
        assert (ws / ".claude" / "skills" / name / "SKILL.md").read_bytes() == shipped[name]
    assert len(recorded(ws)) == len(SKILL_NAMES) == 11
    record = json.loads(record_path(ws).read_text())
    assert record["version"] and record["at"]


def test_a_second_install_changes_nothing(tmp_path: Path, shipped: dict[str, bytes]) -> None:
    cli("skills", "install", "--into", str(tmp_path))
    before = record_path(tmp_path).read_bytes()
    code, payload = cli("skills", "install", "--into", str(tmp_path))
    assert code == 0 and payload["written"] == [] and len(payload["unchanged"]) == 11
    assert record_path(tmp_path).read_bytes() == before  # the record is not even re-stamped


def test_an_edited_skill_is_kept_and_an_untouched_one_upgraded(
    tmp_path: Path, shipped: dict[str, bytes]
) -> None:
    cli("skills", "install", "--into", str(tmp_path))
    review = tmp_path / skill_rel("ds2-review")
    review.write_text(review.read_text() + "my own step\n")
    old_review_hash = recorded(tmp_path)[skill_rel("ds2-review")]
    shipped["ds2-draft"] = fake_text("ds2-draft", 2)  # a newer ds2 ships a newer draft skill
    shipped["ds2-review"] = fake_text("ds2-review", 2)

    code, payload = cli("skills", "install", "--into", str(tmp_path))
    assert code == 1
    assert payload["written"] == [skill_rel("ds2-draft")]
    assert payload["kept"] == [skill_rel("ds2-review")]
    assert len(payload["unchanged"]) == 9
    assert [(f["code"], f["element"]) for f in payload["findings"]] == [("W_SKILLS_KEPT", "ds2-review")]
    assert "my own step" in review.read_text()
    assert (tmp_path / skill_rel("ds2-draft")).read_bytes() == shipped["ds2-draft"]
    assert recorded(tmp_path)[skill_rel("ds2-review")] == old_review_hash  # still what ds2 last wrote


def test_a_skill_added_by_a_newer_ds2_is_written(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    older = {name: fake_text(name) for name in SKILL_NAMES if name != "ds2-sites"}
    monkeypatch.setattr(skills, "bundle", lambda: dict(older))
    skills.install(tmp_path)
    assert len(recorded(tmp_path)) == 10
    before = {rel: (tmp_path / rel).read_bytes() for rel in recorded(tmp_path)}

    newer = {name: fake_text(name) for name in SKILL_NAMES}
    monkeypatch.setattr(skills, "bundle", lambda: dict(newer))
    outcome = skills.install(tmp_path)
    assert outcome.written == [skill_rel("ds2-sites")] and outcome.kept == []
    assert len(recorded(tmp_path)) == 11
    assert {rel: (tmp_path / rel).read_bytes() for rel in before} == before


def test_a_copy_with_no_record_is_kept_unless_it_is_the_shipped_text(
    tmp_path: Path, shipped: dict[str, bytes]
) -> None:
    (tmp_path / skill_rel("ds2-setup")).parent.mkdir(parents=True)
    (tmp_path / skill_rel("ds2-setup")).write_text("hand written\n")
    (tmp_path / skill_rel("ds2-extract")).parent.mkdir(parents=True)
    (tmp_path / skill_rel("ds2-extract")).write_bytes(shipped["ds2-extract"])
    outcome = skills.install(tmp_path)
    assert outcome.kept == [skill_rel("ds2-setup")]
    assert skill_rel("ds2-extract") in outcome.unchanged
    assert (tmp_path / skill_rel("ds2-setup")).read_text() == "hand written\n"
    assert skill_rel("ds2-setup") not in recorded(tmp_path)  # ds2 never wrote it


def test_list_shows_each_state_and_writes_nothing(tmp_path: Path, shipped: dict[str, bytes]) -> None:
    skills.install(tmp_path)
    (tmp_path / skill_rel("ds2-review")).write_text("edited\n")
    (tmp_path / skill_rel("ds2-tracker")).unlink()
    shipped["ds2-prepare"] = fake_text("ds2-prepare", 2)  # the installed copy is now outdated
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    code, payload = cli("skills", "list", "--into", str(tmp_path))
    assert code == 0
    states = {skill["name"]: skill["state"] for skill in payload["skills"]}
    assert states["ds2-review"] == "edited"
    assert states["ds2-tracker"] == "absent"
    assert states["ds2-prepare"] == "outdated"
    assert sorted(states.values()).count("installed") == 8
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before
    roles = {skill["name"]: skill["role"] for skill in payload["skills"]}
    assert roles["ds2-setup"] == "chain" and roles["ds2-status"] == "companion"
    assert [skill["name"] for skill in payload["skills"]] == list(SKILL_NAMES)


def test_list_without_installed_skills_shows_no_state(tmp_path: Path, shipped: dict[str, bytes]) -> None:
    assert inventory(tmp_path) == dict.fromkeys(SKILL_NAMES)
    code, payload = cli("skills", "list", "--into", str(tmp_path))
    assert code == 0 and all(skill["state"] is None for skill in payload["skills"])
    assert payload["skills"][0]["description"] == "stand-in ds2-setup"


def test_installing_into_a_run_directory_warns(tmp_path: Path, shipped: dict[str, bytes]) -> None:
    (tmp_path / ".derive-spec").mkdir()
    (tmp_path / ".derive-spec" / "state.json").write_text("{}")
    code, payload = cli("skills", "install", "--into", str(tmp_path))
    assert code == 1 and [f["code"] for f in payload["findings"]] == ["W_SKILLS_RUN_DIR"]
    assert len(payload["written"]) == 11  # an explicit directory is still obeyed


def test_the_directory_comes_from_the_config_file(
    tmp_path: Path, shipped: dict[str, bytes], monkeypatch: pytest.MonkeyPatch
) -> None:
    conf = tmp_path / "conf"
    conf.mkdir()
    (conf / "derive-spec.yaml").write_text("skills:\n  into: ../ws\n")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)
    code, payload = cli("skills", "install", "--config", str(conf / "derive-spec.yaml"))
    assert code == 0, payload
    assert (tmp_path / "ws" / skill_rel("ds2-setup")).is_file()
    assert not (elsewhere / ".claude").exists()


def test_the_default_directory_is_the_working_directory(
    tmp_path: Path, shipped: dict[str, bytes], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, ["skills", "install"])
    assert result.exit_code == 0, result.output
    assert "wrote     .claude/skills/ds2-setup/SKILL.md" in result.output
    assert (tmp_path / skill_rel("ds2-handoff")).is_file()


def test_the_allowed_tools_table_widens_only_four_skills() -> None:
    widened = {name for name in SKILL_NAMES if skills.allowed_tools(name) != skills.BASE_TOOLS}
    assert widened == {"ds2-setup", "ds2-sites", "ds2-legacy-check", "ds2-adapters"}
    harness = {name for name in SKILL_NAMES if any("harness.py" in t for t in skills.allowed_tools(name))}
    adapters = {name for name in SKILL_NAMES if any("adapters" in t for t in skills.allowed_tools(name))}
    assert harness == {"ds2-legacy-check"} and adapters == {"ds2-adapters"}
