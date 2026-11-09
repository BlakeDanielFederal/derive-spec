"""The P0 panel after trim-redundant-extraction-checks (D1–D3, D11): one compliance call,
fidelity only for survivors, counts per rule, the rekey warning."""

from __future__ import annotations

import json
from pathlib import Path

from conftest import StubRunner
from test_checkpoints import _observing
from test_extract_pipeline import COBOL, card_payload, make_state, scripts_for

from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import BudgetsConfig, Config
from derive_spec_v2.extract.pipeline import run_extract
from derive_spec_v2.state import Journal


def _p0_cards(n: int) -> list[dict]:
    return [
        card_payload(f"Rule {i:02d}", f"PAYROLL.cbl:{i * 3}-{i * 3 + 1}", priority="P0")
        for i in range(1, n + 1)
    ]


def _scripts(cards: list[dict], survivors: set[str]) -> dict:
    scripts = scripts_for(cards)
    scripts["p0_compliance"] = lambda call: {
        "verdicts": [
            {"ruleRef": ref, "p0Justified": ref.split(" | ")[1] in survivors, "reason": "judged"}
            for ref in call.inputs["rules"]
        ]
    }
    return scripts


def _run(tmp_path: Path, stub: StubRunner, *, max_calls: int | None = None, journal: Journal | None = None):  # noqa: ANN202
    out = tmp_path / "out"
    out.mkdir(parents=True, exist_ok=True)
    cfg = Config()
    cfg.extract.max_rounds = 1
    if max_calls is not None:
        cfg.budgets.max_calls = max_calls
    outcome = run_extract(
        source=COBOL,
        output_dir=out,
        cfg=cfg,
        runner=stub,
        journal=journal or Journal(tmp_path / "j.jsonl"),
        budgets=Budgets(cfg.budgets),
        state=make_state(),
    )
    return out, outcome


def test_seventeen_p0_rules_one_compliance_call_six_fidelity_reads(tmp_path: Path) -> None:
    cards = _p0_cards(17)
    survivors = {f"Rule {i:02d}" for i in (1, 3, 5, 7, 9, 11)}
    stub = StubRunner(_scripts(cards, survivors))
    out, outcome = _run(tmp_path, stub)
    compliance = [c for c in stub.calls if c.template == "p0_compliance"]
    fidelity = [c for c in stub.calls if c.template == "p0_fidelity"]
    assert len(compliance) == 1 and len(compliance[0].inputs["rules"]) == 17
    assert compliance[0].label == "p0:compliance"
    assert sorted(c.inputs["rule"].split(" | ")[1] for c in fidelity) == sorted(survivors)
    assert all(c.label.endswith(":j2") for c in fidelity)
    assert "cited lines:" in fidelity[0].prompt and "judge ONE" in compliance[0].prompt
    catalog = outcome.catalog
    assert catalog is not None
    by_name = {r.name: r for r in catalog.confirmed}
    demoted = [r for r in catalog.confirmed if r.name not in survivors]
    assert all(
        r.priority == "P1" and "judged" in (r.smeQuestion or "") and r.confidence == "High" for r in demoted
    )
    assert all(by_name[n].priority == "P0" and by_name[n].confidence == "High" for n in survivors)
    assert catalog.progress is not None and catalog.progress.p0Judged == 17 and catalog.progress.p0Total == 17
    assert not catalog.coverage.p0Unjudged


def test_budget_exhausted_after_the_batch_leaves_survivors_unjudged(tmp_path: Path) -> None:
    cards = _p0_cards(4)
    survivors = {"Rule 01", "Rule 02"}
    stub = StubRunner(_scripts(cards, survivors))
    # 3 lens + 1 referee + 1 compliance = 5 calls; nothing left for fidelity
    out, outcome = _run(tmp_path, stub, max_calls=5)
    assert [c.template for c in stub.calls].count("p0_compliance") == 1
    assert not [c for c in stub.calls if c.template == "p0_fidelity"]
    catalog = outcome.catalog
    assert catalog is not None
    assert sorted(catalog.coverage.p0Unjudged) == sorted(survivors)
    survivors_rules = [r for r in catalog.confirmed if r.name in survivors]
    assert all(r.priority == "P0" and r.confidence == "Medium" for r in survivors_rules)
    demoted = [r for r in catalog.confirmed if r.name not in survivors]
    assert all(r.priority == "P1" for r in demoted)  # demotions stand without a fidelity read


def test_a_card_the_reply_skipped_is_unjudged(tmp_path: Path) -> None:
    cards = _p0_cards(3)
    scripts = scripts_for(cards)
    scripts["p0_compliance"] = lambda call: {
        "verdicts": [
            {"ruleRef": ref, "p0Justified": True, "reason": "core"} for ref in call.inputs["rules"][1:]
        ]  # the first card gets no verdict
    }
    stub = StubRunner(scripts)
    _out, outcome = _run(tmp_path, stub)
    catalog = outcome.catalog
    assert catalog is not None
    skipped = next(r for r in catalog.confirmed if r.name == "Rule 01")
    assert (
        skipped.priority == "P0"
        and skipped.confidence == "Medium"
        and catalog.coverage.p0Unjudged == ["Rule 01"]
    )
    assert len([c for c in stub.calls if c.template == "p0_fidelity"]) == 2
    assert catalog.progress is not None and catalog.progress.p0Judged == 3


def test_a_mid_panel_resume_warns_once_and_reruns_the_panel(tmp_path: Path) -> None:
    cards = _p0_cards(2)
    journal_path = tmp_path / "j.jsonl"
    # an old per-rule compliance record in the journal, as the pre-batch panel wrote it
    journal_path.write_text(
        json.dumps(
            {
                "type": "call",
                "key": "old",
                "phase": "extract",
                "label": "p0:Rule 01:j1",
                "template": "p0_compliance",
                "runner": "claude",
            }
        )
        + "\n"
        + json.dumps(
            {
                "type": "result",
                "key": "old",
                "payload": {"p0Justified": False, "faithful": True, "reason": "x"},
                "ok": True,
                "attempts": 1,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    stub = StubRunner(_scripts(cards, {"Rule 01", "Rule 02"}))
    _out, outcome = _run(tmp_path, stub, journal=Journal(journal_path))
    warnings = [f for f in outcome.findings if f.code == "W_PANEL_REKEYED"]
    assert len(warnings) == 1 and "runs again" in warnings[0].message
    assert len([c for c in stub.calls if c.template == "p0_compliance"]) == 1  # not read from the old key
    assert all(r.priority == "P0" for r in outcome.catalog.confirmed)  # type: ignore[union-attr]
    # a fresh journal never warns
    fresh = StubRunner(_scripts(cards, {"Rule 01", "Rule 02"}))
    _out, again = _run(tmp_path / "fresh", fresh)
    assert not [f for f in again.findings if f.code == "W_PANEL_REKEYED"]


def test_the_batch_counts_once_and_checkpoints_between_the_judges(tmp_path: Path) -> None:
    cards = _p0_cards(3)
    out = tmp_path / "out"
    out.mkdir()
    seen: list[dict] = []
    stub = StubRunner(_observing(_scripts(cards, {"Rule 01", "Rule 02", "Rule 03"}), out, seen))
    cfg = Config()
    cfg.extract.max_rounds = 1
    budgets = Budgets(BudgetsConfig())
    outcome = run_extract(
        source=COBOL,
        output_dir=out,
        cfg=cfg,
        runner=stub,
        journal=Journal(tmp_path / "j.jsonl"),
        budgets=budgets,
        state=make_state(),
    )
    templates = [c.template for c in stub.calls]
    assert templates.count("p0_compliance") == 1 and templates.count("p0_fidelity") == 3
    assert budgets.run_calls == len(stub.calls)  # the batch is one call
    first_fidelity = next(s for s in seen if s["template"] == "p0_fidelity")
    assert first_fidelity["checkpoint"]["progress"]["phase"] == "p0-panel"
    assert first_fidelity["checkpoint"]["progress"]["calls"] == templates.index("p0_fidelity")
    assert outcome.catalog is not None and outcome.catalog.progress.p0Judged == 3  # type: ignore[union-attr]
