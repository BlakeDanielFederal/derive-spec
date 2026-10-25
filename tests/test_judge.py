"""Phase 8: the local Ollama judge, human review marks, and metrics — no network; the transport is fake."""

import json
import re

import pytest

from derive_spec import judge, metrics
from derive_spec.judge import (
    JudgeError,
    evidence_text,
    judge_packet,
    judge_pending,
    judge_statement,
)
from derive_spec.review import REVIEW_STATUSES, review_queue, set_review
from derive_spec.store import Ledger

from .conftest import QTY_EVIDENCE, build_bundle, submit_sub
from .test_phase4 import GOOD

APPROVED = {
    "type": "choice",
    "choice": "supported",
    "probabilities": {
        "supported": 0.9,
        "partially_supported": 0.06,
        "unsupported": 0.03,
        "contradicted": 0.01,
    },
    "confidence": 0.85,
}


def fake_transport(approved=APPROVED, support=0.93, quality="business_rule", priority="P1"):
    """Answers the verdict/support request and the separate quality and priority requests (real Ollama shape:
    `answers`)."""
    calls: list[tuple[str, dict]] = []

    def transport(url: str, payload: dict) -> dict:
        calls.append((url, payload))
        if "priority" in payload["questions"]:
            label = priority(payload) if callable(priority) else priority
            return {"answers": {"priority": {"type": "choice", "choice": label, "confidence": 0.7}}}
        if "quality" in payload["questions"]:
            label = quality(payload) if callable(quality) else quality
            return {"answers": {"quality": {"type": "choice", "choice": label, "confidence": 0.8}}}
        return {"questions": {"verdict": approved, "support": {"type": "noul", "noul": support}}}

    transport.calls = calls  # type: ignore[attr-defined]
    return transport


def seeded(fixture_ws, fixture_source_copy, **overrides):
    """One verified statement (ORD-001) in the store, submitted from a real bundle."""
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    result = submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [{**GOOD, **overrides}])
    assert result["accepted"]
    return bundle


# ---------------------------------------------------------------- judge: packet and evidence bounding


def test_evidence_text_has_numbered_cited_lines(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    [candidate] = judge.candidates(fixture_ws, fixture_source_copy)
    text = candidate.evidence_text
    assert re.search(r"(?m)^64:.*Limits\.MAX_QTY", text)  # real line numbers, from the cited range
    assert (
        "--- src/main/java/com/acme/shop/service/impl/OrderServiceImpl.java:64-65 ---" in text
    )  # every range is headed by its file + span


def test_evidence_text_windowing_keeps_anchors(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    [candidate] = judge.candidates(fixture_ws, fixture_source_copy)
    wide = {
        **candidate.statement,
        "evidence": [
            {
                **QTY_EVIDENCE,
                "start_line": 60,
                "end_line": 110,
                "anchors": ["if (qty > Limits.MAX_QTY)", "return expired.size();"],
            }
        ],
    }
    text = evidence_text(wide, fixture_source_copy, cap=900)
    assert "anchor-centered excerpt" in text  # the range overflowed and was windowed...
    assert re.search(r"(?m)^64:.*Limits\.MAX_QTY", text)  # ...but the anchor lines are kept verbatim
    assert re.search(r"(?m)^105:.*return expired\.size", text)
    assert "lines omitted" in text  # with a note for what was cut between anchors
    assert not re.search(r"(?m)^60: ", text) and not re.search(r"(?m)^110: ", text)
    assert len(text) < 900 + 40


def test_judge_packet_shape(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    [candidate] = judge.candidates(fixture_ws, fixture_source_copy)
    packet = judge_packet(candidate, model="nimble-test")
    assert packet["model"] == "nimble-test"
    state = packet["state"]
    assert "SHALL reject an order with quantity above 100" in state["requirement"]
    assert state["scenarios"] == [
        {"name": "Over limit", "when": "qty exceeds 100", "then": 'rejected with "too many"'}
    ]
    assert "Limits.MAX_QTY" in state["evidence"]  # the numbered cited lines
    assert packet["questions"]["verdict"] == {
        "type": "choice",
        "instructions": judge.VERDICT_INSTRUCTIONS,
        "criteria": judge.VERDICT_CRITERIA,
    }
    assert packet["questions"]["support"]["type"] == "noul"
    assert set(judge.VERDICT_CRITERIA) == {"supported", "partially_supported", "unsupported", "contradicted"}


def test_env_defaults_go_through_the_local_server(monkeypatch):
    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    monkeypatch.delenv("DERIVE_SPEC_JUDGE_MODEL", raising=False)
    assert judge._env_host() == "http://localhost:11434"  # cloud models are forwarded by the local server
    assert judge._env_model() == "nimble"
    monkeypatch.setenv("OLLAMA_HOST", "http://gpu-box:11434/")
    monkeypatch.setenv("DERIVE_SPEC_JUDGE_MODEL", "nimble:32b")
    assert judge._env_host() == "http://gpu-box:11434"


# ---------------------------------------------------------------- judge: verdict recording


def test_judge_statement_records_supported_verdict(fixture_ws, fixture_source_copy):
    seeded(fixture_ws, fixture_source_copy)
    transport = fake_transport()
    out = judge_statement(fixture_ws, fixture_source_copy, "ORD-001", transport=transport)
    assert out == {
        "model": judge._env_model(),
        "verdict": "supported",
        "support": 0.93,
        "confidence": 0.85,
        "at": out["at"],
        "quality": out["quality"],
        "priority": out["priority"],
    }
    assert out["quality"]["label"] == "business_rule" and out["priority"]["label"] == "P1"
    url, packet = transport.calls[0]
    assert url.endswith("/v1/systemone") and "requirement" in packet["state"]
    assert len(transport.calls) == 3  # verdict + support first, then the quality and the priority requests
    entry = Ledger.load(fixture_ws).entries["ORD-001"]
    assert entry["status"] == "judged"  # supported flips the status
    assert entry["judge"]["verdict"] == "supported" and entry["judge"]["support"] == 0.93
    assert [h["by"] for h in entry["history"][-3:]] == ["judge", "judge:quality", "judge:priority"]
    assert entry["quality"]["label"] == "business_rule" and "quality" not in entry["judge"]


def test_judge_unsupported_keeps_verified_and_queues_review(fixture_ws, fixture_source_copy):
    seeded(fixture_ws, fixture_source_copy)
    bad = {**APPROVED, "choice": "contradicted"}
    out = judge_statement(fixture_ws, fixture_source_copy, "ORD-001", transport=fake_transport(approved=bad))
    assert out["verdict"] == "contradicted"
    entry = Ledger.load(fixture_ws).entries["ORD-001"]
    assert entry["status"] == "verified"  # a human decides first; nothing is auto-flipped
    queue = review_queue(fixture_ws)
    assert [(i["id"], i["urgency"], i["reason"]) for i in queue] == [
        ("ORD-001", "high", "judge verdict: contradicted")
    ]


def test_judge_dry_run_writes_nothing(fixture_ws, fixture_source_copy):
    seeded(fixture_ws, fixture_source_copy)
    ledger_before = (fixture_ws.state / "ledger.json").read_bytes()
    out = judge_statement(
        fixture_ws, fixture_source_copy, "ORD-001", transport=fake_transport(), dry_run=True
    )
    assert out["verdict"] == "supported"
    assert (fixture_ws.state / "ledger.json").read_bytes() == ledger_before
    entry = Ledger.load(fixture_ws).entries["ORD-001"]
    assert "judge" not in entry and "quality" not in entry and entry["status"] == "verified"


def test_judge_pending_judges_all_candidates_in_id_order(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    result = submit_sub(
        fixture_ws,
        fixture_source_copy,
        bundle["bundle_id"],
        [GOOD, {**GOOD, "draft_key": "k-two", "title": "Second quantity rule"}],
    )
    ids = sorted(a["id"] for a in result["accepted"])
    transport = fake_transport()
    out = judge_pending(fixture_ws, fixture_source_copy, transport=transport)
    assert [r["id"] for r in out] == ids
    assert len(transport.calls) == 6  # per statement: one verdict, one quality and one priority request
    assert all("quality" in r for r in out)


def test_judge_connection_error_maps_to_clear_message(fixture_ws, fixture_source_copy):
    seeded(fixture_ws, fixture_source_copy)

    def refused(url, payload):
        raise ConnectionRefusedError("no listener")

    with pytest.raises(JudgeError) as excinfo:
        judge_statement(fixture_ws, fixture_source_copy, "ORD-001", transport=refused)
    message = str(excinfo.value)
    assert "ollama" in message.lower() and f"ollama pull {judge._env_model()}" in message
    entry = Ledger.load(fixture_ws).entries["ORD-001"]
    assert "judge" not in entry and entry["status"] == "verified"  # nothing recorded on failure


def test_judge_malformed_answer_is_judge_error(fixture_ws, fixture_source_copy):
    seeded(fixture_ws, fixture_source_copy)
    with pytest.raises(JudgeError):
        judge_statement(
            fixture_ws,
            fixture_source_copy,
            "ORD-001",
            transport=lambda url, payload: {"questions": {"verdict": APPROVED}},  # no support answer
        )


def test_judge_unknown_statement_is_key_error(fixture_ws, fixture_source_copy):
    with pytest.raises(KeyError):
        judge_statement(fixture_ws, fixture_source_copy, "ORD-999", transport=fake_transport())


# ---------------------------------------------------------------- review


def test_set_review_accepted_keeps_status(fixture_ws, fixture_source_copy):
    seeded(fixture_ws, fixture_source_copy)
    judge_statement(fixture_ws, fixture_source_copy, "ORD-001", transport=fake_transport())
    entry = set_review(fixture_ws, Ledger.load(fixture_ws), "ORD-001", "accepted", by="blake", note="ok")
    assert entry["review"]["status"] == "accepted" and entry["review"]["by"] == "blake"
    assert entry["status"] == "judged" and entry["review"]["note"] == "ok"
    assert review_queue(fixture_ws) == []  # reviewed statements leave the queue


def test_set_review_rejected_flips_status(fixture_ws, fixture_source_copy):
    seeded(fixture_ws, fixture_source_copy)
    entry = set_review(fixture_ws, Ledger.load(fixture_ws), "ORD-001", "rejected", by="blake", note="wrong")
    assert entry["status"] == "rejected" and entry["review"]["status"] == "rejected"
    assert review_queue(fixture_ws) == []


def test_quality_evidence_adds_the_cited_code_to_the_quality_state(fixture_ws, fixture_source_copy):
    seeded(fixture_ws, fixture_source_copy)
    transport = fake_transport()
    judge_statement(fixture_ws, fixture_source_copy, "ORD-001", transport=transport, quality_evidence=True)
    _, verdict_packet = transport.calls[0]
    _, quality_packet = transport.calls[1]
    assert "evidence" in verdict_packet["state"]  # the verdict question always gets the code
    assert "evidence" in quality_packet["state"]  # --quality-evidence adds it to the quality question too
    assert quality_packet["state"]["evidence"]  # the numbered cited lines, not empty


def test_quality_state_stays_requirement_only_by_default(fixture_ws, fixture_source_copy):
    seeded(fixture_ws, fixture_source_copy)
    transport = fake_transport()
    judge_statement(fixture_ws, fixture_source_copy, "ORD-001", transport=transport)
    _, quality_packet = transport.calls[1]
    assert "evidence" not in quality_packet["state"]  # default unchanged: requirement text only


def test_judge_never_resurrects_a_rejected_statement(fixture_ws, fixture_source_copy):
    # a review rejection landing while the judge is asking wins: the tombstone keeps its status
    seeded(fixture_ws, fixture_source_copy)
    set_review(fixture_ws, Ledger.load(fixture_ws), "ORD-001", "rejected", by="blake", note="dup")
    out = judge_statement(fixture_ws, fixture_source_copy, "ORD-001", transport=fake_transport())
    assert out["verdict"] == "supported"  # the answer came back; nothing was written
    entry = Ledger.load(fixture_ws).entries["ORD-001"]
    assert entry["status"] == "rejected" and "judge" not in entry and "quality" not in entry
    assert entry["history"][-1]["by"] == "review:blake"


def test_set_review_needs_edits_stays_in_queue(fixture_ws, fixture_source_copy):
    seeded(fixture_ws, fixture_source_copy)
    set_review(fixture_ws, Ledger.load(fixture_ws), "ORD-001", "needs-edits", by="blake")
    assert review_queue(fixture_ws) == []  # it has a mark now, even though edits are still owed


def test_set_review_validates_input(fixture_ws, fixture_source_copy):
    seeded(fixture_ws, fixture_source_copy)
    with pytest.raises(ValueError):
        set_review(fixture_ws, Ledger.load(fixture_ws), "ORD-001", "maybe", by="blake")
    with pytest.raises(KeyError):
        set_review(fixture_ws, Ledger.load(fixture_ws), "ORD-999", "accepted", by="blake")
    assert set(REVIEW_STATUSES) == {"accepted", "needs-edits", "rejected"}


def test_review_queue_prioritizes_unsupported_then_id(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    submit_sub(
        fixture_ws,
        fixture_source_copy,
        bundle["bundle_id"],
        [{**GOOD, "draft_key": "k-two", "title": "Second quantity rule"}],
    )
    judge_statement(
        fixture_ws,
        fixture_source_copy,
        "ORD-001",
        transport=fake_transport(approved={**APPROVED, "choice": "partially_supported"}),
    )
    queue = review_queue(fixture_ws)
    assert [i["id"] for i in queue] == ["ORD-001", "ORD-002"]  # the unsupported one first
    assert queue[0]["urgency"] == "high" and queue[1]["urgency"] == "normal"


# ---------------------------------------------------------------- metrics


def test_metrics_from_submission_log_and_ledger(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    submit_sub(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    submit_sub(
        fixture_ws,
        fixture_source_copy,
        bundle["bundle_id"],
        [  # a second real submit: a good statement plus one the verifier rejects
            {**GOOD, "draft_key": "k-two", "title": "Second quantity rule"},
            {
                **GOOD,
                "draft_key": "k-out",
                "title": "Out of context rule",
                "requirement": "The system SHALL do something outside the bundle here.",
                "evidence": [{**QTY_EVIDENCE, "start_line": 1, "end_line": 5, "symbol": "OrderServiceImpl"}],
            },
        ],
    )
    _dry_run_submit(fixture_ws, fixture_source_copy, bundle["bundle_id"], [])  # no retry budget burned
    judge_statement(fixture_ws, fixture_source_copy, "ORD-001", transport=fake_transport())
    set_review(fixture_ws, Ledger.load(fixture_ws), "ORD-001", "accepted", by="blake")

    m = metrics.compute(fixture_ws)
    sub = m["submissions"]
    assert sub["total"] == 3 and sub["dry_runs"] == 1
    assert abs(sub["dry_run_share"] - 1 / 3) < 0.01
    assert sub["statements_drafted"] == 3 and sub["accepted"] == 2 and sub["rejected"] == 1
    assert sub["finding_codes"] == {
        "E_ANCHOR_NOT_FOUND": 1,  # the rejected draft failed four grounding checks at once
        "E_LITERAL_UNGROUNDED": 1,
        "E_OUT_OF_CONTEXT": 1,
        "E_SYMBOL_MISMATCH": 1,
        "W_PRIORITY_MISSING": 1,  # the rejected draft also set no priority
    }
    assert sub["retry_distribution"] == {"2": 1} and sub["bundles_attempted"] == 1
    store = m["store"]
    assert store["statements"]["by_module"]["order/place-order"] == {"judged": 1, "verified": 1}
    assert store["judge"]["verdicts"]["supported"] == 1 and store["judge"]["unjudged"] == 1
    assert store["review"]["marks"] == {"accepted": 1} and store["review"]["queue_depth"] == 1

    text = metrics.render_text(m)
    assert "== submissions ==" in text and "accept rate" in text and "order/place-order" in text


def _dry_run_submit(ws, source, bundle_id, statements):
    from derive_spec.archmap import load as load_map
    from derive_spec.config import load as load_config
    from derive_spec.index import Index
    from derive_spec.submit import submit

    return submit(
        ws,
        Index.load(ws.index_dir / "index.json"),
        source,
        load_map(ws.arch_map),
        {"bundle_id": bundle_id, "statements": statements},
        load_config(ws.root),
        dry_run=True,
    )


def test_metrics_on_empty_workspace(tmp_path):
    from derive_spec.config import ProjectConfig

    ws = _bare(tmp_path)
    _ = ProjectConfig()  # no config needed; the workspace only needs a state dir for the ledger
    m = metrics.compute(ws)
    assert m["submissions"]["total"] == 0 and m["submissions"]["accept_rate"] == 0.0
    assert m["store"]["statements"]["total"] == 0 and m["store"]["review"]["queue_depth"] == 0
    assert metrics.render_text(m)


def _bare(tmp_path):
    from derive_spec.workspace import Workspace

    ws = Workspace(tmp_path)
    ws.state.mkdir(parents=True)
    return ws


def test_submission_log_holds_dry_run_flag(fixture_ws, fixture_source_copy):
    bundle = build_bundle(fixture_ws, fixture_source_copy)
    _dry_run_submit(fixture_ws, fixture_source_copy, bundle["bundle_id"], [GOOD])
    lines = (fixture_ws.state / "log" / "submissions.jsonl").read_text().splitlines()
    assert json.loads(lines[-1])["dry_run"] is True


def test_default_transport_posts_to_systemone_endpoint(monkeypatch):
    """Regression: the endpoint path was doubled (…/v1/systemone/v1/systemone → 404 on real Ollama)."""
    import json as _json

    from derive_spec import judge

    seen = {}

    class _Sock:
        def close(self):
            pass

    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return _json.dumps({"answers": {}}).encode()

    def fake_connect(addr, timeout):
        seen["addr"] = addr
        return _Sock()

    def fake_urlopen(request, timeout):
        seen["url"] = request.full_url
        return _Resp()

    monkeypatch.setattr(judge.socket, "create_connection", fake_connect)
    monkeypatch.setattr(judge.urllib.request, "urlopen", fake_urlopen)
    judge.default_transport("http://localhost:11434/v1/systemone", {"model": "nimble"})
    assert seen["url"] == "http://localhost:11434/v1/systemone"
    assert seen["addr"] == ("localhost", 11434)


def test_server_refusal_reports_what_the_server_said(monkeypatch):
    """A cloud decision model on an Ollama too old to forward it answers with an HTTP error carrying a JSON
    `error`; the judge must report that text, not claim the server is unreachable."""
    import io
    import urllib.error

    class _Sock:
        def close(self):
            pass

    def refuse(request, timeout):
        body = io.BytesIO(b'{"error": "System One requires a local decision model"}')
        raise urllib.error.HTTPError(request.full_url, 400, "Bad Request", {}, body)

    monkeypatch.setattr(judge.socket, "create_connection", lambda addr, timeout: _Sock())
    monkeypatch.setattr(judge.urllib.request, "urlopen", refuse)
    with pytest.raises(JudgeError) as excinfo:
        judge.default_transport("http://localhost:11434/v1/systemone", {"model": "clef:cloud"})
    message = str(excinfo.value)
    assert "System One requires a local decision model" in message and "cannot reach" not in message
    assert "0.40.5" in message and "ollama signin" in message
