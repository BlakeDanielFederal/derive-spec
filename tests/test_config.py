"""Config loading, validation, defaults."""

from __future__ import annotations

from pathlib import Path

import pytest

from derive_spec_v2.config import Config, find_config, load_config


def test_defaults_are_sane() -> None:
    cfg = Config()
    assert cfg.runner.type == "claude"
    assert cfg.extract.batch_size == 8
    assert cfg.extract.referee_batch_size == 6  # trim-redundant-extraction-checks (D10)
    assert cfg.budgets.max_calls == 600
    assert cfg.runner.max_parallel == 4


def test_yaml_round_trip(tmp_path: Path) -> None:
    p = tmp_path / "derive-spec.yaml"
    p.write_text(
        """
source: /tmp/legacy
output_dir: /tmp/out
runner:
  type: copilot
  model: gpt-5
  max_parallel: 2
extract:
  referee_batch_size: 1
budgets:
  max_calls: 50
target:
  stack: "Java 21, Spring Boot 3"
""",
        encoding="utf-8",
    )
    cfg = load_config(p)
    assert cfg.runner.type == "copilot"
    assert cfg.runner.model == "gpt-5"
    assert cfg.extract.referee_batch_size == 1
    assert cfg.budgets.max_calls == 50
    assert cfg.target.stack == "Java 21, Spring Boot 3"


def test_unknown_runner_type_rejected(tmp_path: Path) -> None:
    p = tmp_path / "derive-spec.yaml"
    p.write_text("runner:\n  type: skynet\n", encoding="utf-8")
    with pytest.raises(Exception, match="skynet"):
        load_config(p)


def test_batch_bounds_enforced() -> None:
    with pytest.raises(Exception, match="batch_size"):
        Config.model_validate({"extract": {"batch_size": 99}})


def test_retries_bounded() -> None:
    with pytest.raises(Exception, match="retries"):
        Config.model_validate({"runner": {"retries": 5}})


def test_find_config_walks_up(tmp_path: Path) -> None:
    (tmp_path / "derive-spec.yaml").write_text("runner:\n  type: claude\n", encoding="utf-8")
    deep = tmp_path / "a" / "b"
    deep.mkdir(parents=True)
    assert find_config(deep) == tmp_path / "derive-spec.yaml"
    # a nonexistent child still resolves through its parents
    assert find_config(deep / "child") == tmp_path / "derive-spec.yaml"


def test_find_config_none_when_absent(tmp_path: Path) -> None:
    assert find_config(tmp_path) is None


# add-config-for-every-cli-option (D2, D7): every section refuses an unknown key, by name


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "derive-spec.yaml"
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("runer:\n  type: claude\n", "runer"),  # a misspelled top-level key
        ("runner:\n  typ: codex\n", "runner.typ"),  # a misspelled nested key
        ("run:\n  force: true\n", "run.force"),  # command-line only (D6)
        ("propose:\n  redraft: true\n", "propose.redraft"),  # command-line only (D6)
        ("sites:\n  patterns:\n    - {kind: raise, regex: x, flags: i}\n", "sites.patterns.0.flags"),
    ],
)
def test_an_unknown_key_is_refused_naming_the_file_and_the_key(tmp_path: Path, text: str, key: str) -> None:
    path = _write(tmp_path, text)
    with pytest.raises(ValueError) as caught:
        load_config(path)
    assert str(path) in str(caught.value)
    assert f"unknown key '{key}'" in str(caught.value)


def test_the_shipped_example_still_loads() -> None:
    example = Path(__file__).resolve().parents[1] / "derive-spec.yaml.example"
    load_config(example)


def test_the_command_sections_default_to_what_the_flags_did() -> None:
    cfg = Config()
    assert cfg.run.resume is False
    assert cfg.propose.only is None
    parity = cfg.parity
    assert (parity.interface, parity.legacy_database, parity.modern_database) == (None, None, None)
    assert (cfg.packet.group, cfg.packet.carry_from) == (None, None)
    assert (cfg.handoff.into, cfg.handoff.tools, cfg.handoff.change) == (None, None, None)
    assert (cfg.sites.file, cfg.sites.all) == (None, False)
    assert cfg.tracker.home is None
    assert (cfg.tracker.stall_minutes, cfg.tracker.interval) == (15.0, 5.0)
    assert (cfg.tracker.once, cfg.tracker.until_done) == (False, False)
    assert cfg.output.json_ is False


def test_every_new_key_loads_from_yaml(tmp_path: Path) -> None:
    cfg = load_config(
        _write(
            tmp_path,
            """
run: {resume: true}
propose: {only: user-accounts}
parity: {interface: http, legacy_database: conduit_legacy, modern_database: conduit}
packet: {group: articles, carry_from: ../run-3}
handoff: {into: ../go-target, tools: claude, change: port-articles}
sites: {file: "app/**", all: true}
tracker: {home: estates/flask/tracker, stall_minutes: 30, interval: 2, once: true, until_done: true}
output: {json: true}
""",
        )
    )
    assert cfg.run.resume and cfg.propose.only == "user-accounts"
    assert (cfg.parity.interface, cfg.parity.legacy_database) == ("http", "conduit_legacy")
    # relative paths are relative to the file (D10)
    assert cfg.packet.carry_from == tmp_path / "../run-3" and cfg.handoff.into == tmp_path / "../go-target"
    assert (cfg.sites.file, cfg.sites.all) == ("app/**", True)
    assert cfg.tracker.home == tmp_path / "estates/flask/tracker" and cfg.tracker.stall_minutes == 30
    assert cfg.output.json_ is True


@pytest.mark.parametrize(
    ("section", "match"),
    [
        ({"parity": {"interface": "grpc"}}, "parity.interface"),
        ({"parity": {"legacy_database": "db; drop"}}, "plain database name"),
        ({"parity": {"modern_database": "a b"}}, "plain database name"),
        ({"tracker": {"stall_minutes": 0}}, "greater than 0"),
        ({"tracker": {"interval": -1}}, "greater than 0"),
        ({"sites": {"all": "maybe"}}, "sites.all"),
        ({"output": {"json": "loud"}}, "output.json"),
    ],
)
def test_a_new_key_validates_like_its_flag(tmp_path: Path, section: dict, match: str) -> None:
    import yaml

    with pytest.raises(ValueError, match=match):
        load_config(_write(tmp_path, yaml.safe_dump(section)))


def test_the_interface_vocabulary_is_the_harness_one() -> None:
    from typing import get_args

    from derive_spec_v2.config import ParityInterfaceName
    from derive_spec_v2.parity.templates import INTERFACES

    assert get_args(ParityInterfaceName) == INTERFACES


def test_a_run_records_only_its_run_settings() -> None:
    """D9: the command sections never reach a run's recorded config."""
    import json

    cfg = Config.model_validate({"output": {"json": True}, "run": {"resume": True}})
    recorded = json.loads(cfg.recorded())
    assert set(recorded) == {"runner", "extract", "acts", "sites", "budgets", "target", "openspec"}
    assert set(recorded["sites"]) == {"patterns"}


def test_the_skills_section_never_reaches_a_run(tmp_path: Path) -> None:
    """add-ds2-skills: `skills.into` is a command option, so `state.configSha256` is unchanged."""
    assert Config.model_validate({"skills": {"into": str(tmp_path)}}).recorded() == Config().recorded()


def _path_fields(model: type = Config, prefix: str = "") -> set[str]:
    import typing

    from pydantic import BaseModel

    found: set[str] = set()
    for name, field in model.model_fields.items():
        key = prefix + (field.alias or name)
        annotation = field.annotation
        if isinstance(annotation, type) and issubclass(annotation, BaseModel):
            found |= _path_fields(annotation, key + ".")
        elif annotation is Path or Path in typing.get_args(annotation):
            found.add(key)
    return found


def test_the_path_keys_are_every_path_the_config_holds() -> None:
    from derive_spec_v2.config import PATH_KEYS

    assert _path_fields() == set(PATH_KEYS)  # a new path key is anchored too (D10)


def test_a_relative_path_in_the_file_is_relative_to_the_file(tmp_path: Path) -> None:
    import yaml

    conf = tmp_path / "conf"
    conf.mkdir()
    path = conf / "derive-spec.yaml"
    data = {
        "source": "../legacy",
        "output_dir": "/abs/out",
        "target": {"architecture": "~/arch.md"},
        "tracker": {"home": "estate/tracker"},
        "packet": {"carry_from": "../prior"},
        "handoff": {"into": "../target"},
        "sites": {"file": "app/*.py"},  # a glob over repo-relative paths: left as written
    }
    path.write_text(yaml.safe_dump(data), encoding="utf-8")
    cfg = load_config(path)
    assert cfg.source is not None and cfg.source.resolve() == (tmp_path / "legacy").resolve()
    assert cfg.output_dir == Path("/abs/out")
    assert cfg.target.architecture == Path.home() / "arch.md"
    assert cfg.tracker.home == conf / "estate" / "tracker"
    assert (
        cfg.packet.carry_from is not None
        and cfg.packet.carry_from.resolve() == (tmp_path / "prior").resolve()
    )
    assert cfg.handoff.into is not None and cfg.handoff.into.resolve() == (tmp_path / "target").resolve()
    assert cfg.sites.file == "app/*.py"
    assert {"source", "output_dir"} <= cfg.model_fields_set  # still asked for (D1)
