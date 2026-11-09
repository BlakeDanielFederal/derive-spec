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
