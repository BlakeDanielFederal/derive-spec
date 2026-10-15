"""The judge's quality question: requirement-only state, examples in the criteria (packaged defaults plus
reviewer-promoted statements, never the statement itself), leave-one-out evaluation, review/metrics wiring."""

import json

import pytest
from typer.testing import CliRunner

from derive_spec import metrics
from derive_spec.cli import app
from derive_spec.judge import (
    DEFAULT_EXAMPLES_FILE,
    MAX_EXAMPLES_PER_LABEL,
    QUALITY_LABELS,
    eval_quality,
    judge_pending,
    judge_statement,
    load_examples,
    quality_packet,
)
from derive_spec.review import review_queue, set_review
from derive_spec.store import Ledger

from .conftest import build_bundle, submit_sub
from .test_judge import fake_transport
from .test_phase4 import GOOD

SECOND = {
    **GOOD,
    "draft_key": "k-two",
    "title": "Second quantity rule",
    "requirement": "The system SHALL refuse any order whose quantity exceeds 100.",
}


def two_statements(ws, src):
    bundle = build_bundle(ws, src)
    result = submit_sub(ws, src, bundle["bundle_id"], [GOOD, SECOND])
    assert sorted(a["id"] for a in result["accepted"]) == ["ORD-001", "ORD-002"]


def test_packaged_defaults_cover_every_label():
    defaults = json.loads(DEFAULT_EXAMPLES_FILE.read_text())
    assert all(defaults[label] for label in QUALITY_LABELS)


def test_quality_packet_is_requirement_only_with_examples(fixture_ws):
    packet = quality_packet("The system SHALL do X.", load_examples(fixture_ws))
    assert packet["state"] == {"requirement": "The system SHALL do X."}  # scenarios drown the signal
    question = packet["questions"]["quality"]
    assert question["type"] == "choice" and set(question["criteria"]) == set(QUALITY_LABELS)
    assert "Examples:\n- " in question["criteria"]["legacy_quirk"]
    bare = quality_packet("The system SHALL do X.", None)["questions"]["quality"]["criteria"]
    assert all("Examples" not in text for text in bare.values())


def test_promoted_examples_come_first_and_never_include_self(fixture_ws, fixture_source_copy):
    two_statements(fixture_ws, fixture_source_copy)
    set_review(
        fixture_ws,
        Ledger.load(fixture_ws),
        "ORD-001",
        "accepted",
        by="blake",
        quality="business_rule",
        example=True,
    )
    examples = load_examples(fixture_ws)
    requirement = GOOD["requirement"]
    assert examples["business_rule"][0] == requirement  # the workspace example leads
    assert len(examples["business_rule"]) <= MAX_EXAMPLES_PER_LABEL
    assert requirement not in load_examples(fixture_ws, exclude="ORD-001")["business_rule"]


def test_judge_records_quality_separately_and_queues_quirks(fixture_ws, fixture_source_copy):
    two_statements(fixture_ws, fixture_source_copy)
    transport = fake_transport(quality="legacy_quirk")
    judge_statement(fixture_ws, fixture_source_copy, "ORD-001", transport=transport)
    entry = Ledger.load(fixture_ws).entries["ORD-001"]
    assert entry["quality"]["label"] == "legacy_quirk"
    assert entry["status"] == "judged"  # a quality label never changes the status
    queue = review_queue(fixture_ws)
    assert queue[0]["id"] == "ORD-001" and queue[0]["priority"] == "high"
    assert queue[0]["reason"] == "quality: legacy_quirk"


def test_quality_only_labels_previously_judged_statements(fixture_ws, fixture_source_copy):
    two_statements(fixture_ws, fixture_source_copy)
    # simulate statements judged before the quality question existed
    judge_pending(fixture_ws, fixture_source_copy, transport=fake_transport())
    ledger = Ledger.load(fixture_ws)
    for sid in ("ORD-001", "ORD-002"):
        ledger.entries[sid].pop("quality")
    ledger.save(fixture_ws)
    transport = fake_transport(quality="implementation_detail")
    out = judge_pending(fixture_ws, fixture_source_copy, transport=transport, quality_only=True)
    assert [r["id"] for r in out] == ["ORD-001", "ORD-002"] and all("judge" not in r for r in out)
    assert all("quality" in p["questions"] for _, p in transport.calls)  # no verdict re-asked
    assert Ledger.load(fixture_ws).entries["ORD-002"]["quality"]["label"] == "implementation_detail"


def test_review_quality_validation_and_preservation(fixture_ws, fixture_source_copy):
    two_statements(fixture_ws, fixture_source_copy)
    with pytest.raises(ValueError):
        set_review(fixture_ws, Ledger.load(fixture_ws), "ORD-001", "accepted", by="b", quality="nonsense")
    with pytest.raises(ValueError):
        set_review(fixture_ws, Ledger.load(fixture_ws), "ORD-001", "accepted", by="b", example=True)
    set_review(
        fixture_ws,
        Ledger.load(fixture_ws),
        "ORD-001",
        "needs-edits",
        by="b",
        quality="implementation_detail",
        example=True,
    )
    entry = set_review(fixture_ws, Ledger.load(fixture_ws), "ORD-001", "accepted", by="b")
    assert entry["review"]["quality"] == "implementation_detail" and entry["review"]["example"] is True


def test_eval_quality_is_leave_one_out_and_writes_nothing(fixture_ws, fixture_source_copy):
    two_statements(fixture_ws, fixture_source_copy)
    for sid, label in (("ORD-001", "business_rule"), ("ORD-002", "legacy_quirk")):
        set_review(fixture_ws, Ledger.load(fixture_ws), sid, "accepted", by="b", quality=label, example=True)
    before = (fixture_ws.state / "ledger.json").read_bytes()

    def predict(payload):  # right for ORD-001's text, wrong for the other
        return "business_rule"

    transport = fake_transport(quality=predict)
    out = eval_quality(fixture_ws, transport=transport)
    assert (out["n"], out["correct"]) == (2, 1) and out["accuracy"] == 0.5
    assert out["confusion"]["legacy_quirk"]["business_rule"] == 1
    assert (fixture_ws.state / "ledger.json").read_bytes() == before
    # leave-one-out: each request's criteria omit the statement being evaluated
    for (_, payload), row in zip(transport.calls, out["rows"], strict=True):
        criteria = " ".join(payload["questions"]["quality"]["criteria"].values())
        own = GOOD["requirement"] if row["id"] == "ORD-001" else SECOND["requirement"]
        other = SECOND["requirement"] if row["id"] == "ORD-001" else GOOD["requirement"]
        assert own not in criteria and other in criteria
    baseline = eval_quality(fixture_ws, transport=fake_transport(quality=predict), use_examples=False)
    assert baseline["examples"] is False


def test_eval_labels_file_overrides_and_validates(fixture_ws, fixture_source_copy):
    two_statements(fixture_ws, fixture_source_copy)
    out = eval_quality(fixture_ws, {"ORD-002": "business_rule"}, transport=fake_transport())
    assert out["n"] == 1 and out["correct"] == 1
    with pytest.raises(ValueError):
        eval_quality(fixture_ws, {"ORD-002": "nope"}, transport=fake_transport())


def test_metrics_report_quality(fixture_ws, fixture_source_copy):
    two_statements(fixture_ws, fixture_source_copy)
    judge_pending(fixture_ws, fixture_source_copy, transport=fake_transport(quality="legacy_quirk"))
    set_review(fixture_ws, Ledger.load(fixture_ws), "ORD-001", "accepted", by="b", quality="business_rule")
    store = metrics.compute(fixture_ws)["store"]
    assert store["judge"]["quality"] == {"legacy_quirk": 2}
    assert store["review"]["quality_labels"] == {"business_rule": 1} and store["review"]["examples"] == 0
    assert "quality labels (judge): legacy_quirk: 2" in metrics.render_text(metrics.compute(fixture_ws))


def test_cli_review_set_quality_and_judge_eval(fixture_ws, fixture_source_copy, tmp_path, monkeypatch):
    from derive_spec import judge as judge_mod

    two_statements(fixture_ws, fixture_source_copy)
    runner = CliRunner()
    root = ["--root", str(fixture_ws.root)]
    res = runner.invoke(
        app,
        [
            "review",
            "set",
            "ORD-001",
            "--status",
            "accepted",
            "--by",
            "b",
            "--quality",
            "business_rule",
            "--example",
            "--json",
            *root,
        ],
    )
    assert res.exit_code == 0, res.output
    assert json.loads(res.stdout)["entry"]["review"]["example"] is True
    bad = runner.invoke(
        app, ["review", "set", "ORD-001", "--status", "accepted", "--by", "b", "--quality", "x", *root]
    )
    assert bad.exit_code == 2

    monkeypatch.setattr(judge_mod, "default_transport", fake_transport(quality="business_rule"))
    labels = tmp_path / "labels.json"
    labels.write_text(json.dumps({"ORD-002": "legacy_quirk"}))
    res = runner.invoke(app, ["judge", "--eval", "--labels", str(labels), "--json", *root])
    assert res.exit_code == 0, res.output
    out = json.loads(res.stdout)
    assert out["n"] == 2 and out["correct"] == 1  # ORD-001 from its review mark, ORD-002 from the file
    res = runner.invoke(app, ["judge", "--dry-run", "--quality-only", "--json", *root])
    assert json.loads(res.stdout)["quality_pending"] == ["ORD-001", "ORD-002"]


def test_review_queue_ranks_quirks_before_partial_before_detail(fixture_ws, fixture_source_copy):
    from .test_judge import APPROVED

    bundle = build_bundle(fixture_ws, fixture_source_copy)
    third = {**SECOND, "draft_key": "k-three", "title": "Third quantity rule"}
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD, SECOND, third])
    partial = {**APPROVED, "choice": "partially_supported"}
    judge_statement(
        fixture_ws, fixture_source_copy, "ORD-001", transport=fake_transport(quality="implementation_detail")
    )
    judge_statement(fixture_ws, fixture_source_copy, "ORD-002", transport=fake_transport(approved=partial))
    judge_statement(
        fixture_ws, fixture_source_copy, "ORD-003", transport=fake_transport(quality="legacy_quirk")
    )
    queue = review_queue(fixture_ws)
    assert [(i["id"], i["rank"]) for i in queue] == [("ORD-003", 0), ("ORD-002", 1), ("ORD-001", 2)]
