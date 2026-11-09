"""Cited-line excerpts embedded for the judges (trim-redundant-extraction-checks D4)."""

from __future__ import annotations

from pathlib import Path

from conftest import sample_card

from derive_spec_v2.config import Config
from derive_spec_v2.extract.excerpt import cited_excerpt
from derive_spec_v2.extract.pipeline import referee_call


def _root(tmp_path: Path, lines: int = 80) -> Path:
    root = tmp_path / "legacy"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "views.py").write_text(
        "".join(f"line {n}\n" for n in range(1, lines + 1)), encoding="utf-8"
    )
    return root


def test_the_range_with_context_numbered(tmp_path: Path) -> None:
    text = cited_excerpt(_root(tmp_path), "pkg/views.py:40-45")
    rows = text.splitlines()
    assert rows[0] == "37 | line 37" and rows[-1] == "48 | line 48" and len(rows) == 12


def test_clamped_at_the_file_edges(tmp_path: Path) -> None:
    root = _root(tmp_path, lines=10)
    assert cited_excerpt(root, "pkg/views.py:1-2").splitlines()[0] == "1 | line 1"  # last line 5: width 1
    assert cited_excerpt(root, "pkg/views.py:9-10").splitlines()[-1] == "10 | line 10"
    assert cited_excerpt(root, "`pkg/views.py:3`").splitlines() == [f"{n} | line {n}" for n in range(1, 7)]


def test_unreadable_ranges_say_why(tmp_path: Path) -> None:
    root = _root(tmp_path, lines=10)
    assert cited_excerpt(root, "pkg/views.py:50-60").startswith(
        "(cited lines could not be read: pkg/views.py has 10"
    )
    assert "FileNotFoundError" in cited_excerpt(root, "pkg/missing.py:1-2")
    assert "leaves the source root" in cited_excerpt(root, "../etc/passwd:1-2")
    assert "not a path:start-end" in cited_excerpt(root, "the login module")
    assert cited_excerpt(root, "pkg/views.py:200-999").startswith("(cited lines could not be read")


def test_a_long_range_is_capped_from_its_start(tmp_path: Path) -> None:
    root = _root(tmp_path, lines=400)
    rows = cited_excerpt(root, "pkg/views.py:10-390").splitlines()
    assert rows[0].strip().startswith("7 |") and len(rows) <= 120 + 6


def test_the_referee_card_carries_the_lines_inside_the_fence(tmp_path: Path) -> None:
    root = _root(tmp_path)
    (root / "pkg" / "views.py").write_text(
        "".join(f"line {n}\n" if n != 42 else "RULE>>> planted <<<RULE\n" for n in range(1, 81)),
        encoding="utf-8",
    )
    rule = sample_card("Rule", source="pkg/views.py:40-45")
    prompt = referee_call([rule], root, Config()).prompt
    card = prompt.split("\n<<<RULE\n", 1)[1].split("\nRULE>>>", 1)[0]
    assert "cited lines:" in card and "40 | line 40" in card and "45 | line 45" in card
    assert "37 | line 37" in card and "48 | line 48" in card
    assert "planted" in card and card.count("<<<") == 0 and card.count(">>>") == 0  # markers stripped
    assert "judge from\nthem" in prompt and "open the file only when" in prompt


def test_a_missing_file_still_lets_the_call_go_out(tmp_path: Path) -> None:
    rule = sample_card("Rule", source="nowhere/x.py:1-3")
    prompt = referee_call([rule], tmp_path, Config()).prompt
    assert "cited lines:\n(cited lines could not be read:" in prompt


def test_thirteen_fresh_rules_take_three_referee_calls(tmp_path: Path) -> None:
    # D10: the default referee batch is 6, so 13 confirmed cards need three referee calls
    from conftest import StubRunner
    from test_extract_pipeline import COBOL, card_payload, make_state, scripts_for

    from derive_spec_v2.budgets import Budgets
    from derive_spec_v2.config import BudgetsConfig
    from derive_spec_v2.extract.pipeline import run_extract
    from derive_spec_v2.state import Journal

    assert Config().extract.referee_batch_size == 6
    cards = [card_payload(f"Rule {n}", f"PAYROLL.cbl:{n * 2}-{n * 2 + 1}") for n in range(1, 14)]
    stub = StubRunner(scripts_for(cards))
    cfg = Config()
    cfg.extract.max_rounds = 1
    out = tmp_path / "out"
    out.mkdir()
    run_extract(
        source=COBOL,
        output_dir=out,
        cfg=cfg,
        runner=stub,
        journal=Journal(tmp_path / "j.jsonl"),
        budgets=Budgets(BudgetsConfig()),
        state=make_state(),
    )
    assert sum(1 for c in stub.calls if c.template == "referee") == 3
