"""`ds2 tracker watch`: rebuild on change, write only on change, delta lines,
torn reads, `--once`, `--until-done`, and the CLI surface."""

from __future__ import annotations

import json
from pathlib import Path

from test_tracker import ESTATE_NAME, config_for, make_estate, make_run
from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.tracker.views import STATUS_FILENAME
from derive_spec_v2.tracker.watch import WatchOutcome, delta_line, signal_signature, watch


def _no_sleep(_seconds: float) -> None:
    raise AssertionError("watch must not sleep in this scenario")


def _strip_stamp(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if not line.startswith("     at:"))


def test_once_rebuilds_and_an_unchanged_estate_writes_nothing(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    runs = tmp_path / "runs"
    make_run(runs, "slice", mined=["modA/core.py"])
    home = runs / "home"
    lines: list[str] = []
    first = watch(home, config_for(estate), once=True, emit=lines.append, sleep=_no_sleep)
    assert isinstance(first, WatchOutcome) and first.stopped == "once" and first.rebuilds == 1
    # STATUS.md, alpha.md, shared.md, data/tracker.json
    assert (home / STATUS_FILENAME).is_file() and "4 view(s) changed" in lines[0]

    status_before = (home / STATUS_FILENAME).read_text(encoding="utf-8")
    sleeps: list[float] = []
    second = watch(
        home, config_for(estate), max_passes=3, emit=lines.append, sleep=sleeps.append, interval=0.5
    )
    # the first pass of a fresh watch rebuilds once (nothing differs beyond the stamp:
    # no view rewritten); the signature then stays put, so no further rebuilds
    assert second.rebuilds == 1 and second.passes == 3 and sleeps == [0.5, 0.5]
    assert "0 view(s) changed" in lines[1]
    assert (home / STATUS_FILENAME).read_text(encoding="utf-8") == status_before  # untouched, stamp and all


def test_a_checkpoint_advances_the_views_with_a_delta_line(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    for name in ("a", "b", "c"):
        (estate / "modA" / f"{name}.py").write_text("x = 1\n", encoding="utf-8")
    runs = tmp_path / "runs"
    live = dict(partial=True, no_modules=True, extract_status="running", propose_status="pending")
    make_run(runs, "live", phase="mining", mined_files=["modA/a.py"], **live)
    home = runs / "home"
    lines: list[str] = []

    def advance(_seconds: float) -> None:
        # the run writes its next checkpoint: three candidates confirmed, more mined
        make_run(
            runs,
            "live",
            phase="refereeing",
            confirmed=[{"source": "modA/a.py:1-1"}, {"source": "modA/b.py:1-1"}, {"source": "modA/c.py:1-1"}],
            mined_files=["modA/a.py", "modA/b.py", "modA/c.py", "modA/core.py"],
            **live,
        )

    outcome = watch(home, config_for(estate), max_passes=2, emit=lines.append, sleep=advance)
    assert outcome.rebuilds == 2
    assert "Alpha: " in lines[1] and "+3 confirmed" in lines[1] and "live: refereeing" in lines[1]
    assert "view(s) changed" in lines[1] and "0 view(s)" not in lines[1]
    status = (home / STATUS_FILENAME).read_text(encoding="utf-8")
    assert "refereeing (partial)" in status


def test_until_done_exits_after_the_final_rebuild(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    runs = tmp_path / "runs"
    make_run(runs, "slice", mined=["modA/core.py"])  # propose done
    finished = watch(
        runs / "home", config_for(estate), until_done=True, emit=lambda _l: None, sleep=_no_sleep
    )
    assert finished.stopped == "done" and finished.rebuilds == 1

    # a running run: watch waits, the run finishes, the final rebuild happens, then exit
    make_run(runs, "slice", mined=["modA/core.py"], extract_status="running", propose_status="pending")

    def finish(_seconds: float) -> None:
        make_run(runs, "slice", mined=["modA/core.py"])

    waited = watch(runs / "home", config_for(estate), until_done=True, emit=lambda _l: None, sleep=finish)
    assert waited.stopped == "done" and waited.rebuilds == 2 and waited.passes == 2


def test_a_torn_read_keeps_the_previous_views_and_retries(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    runs = tmp_path / "runs"
    run = make_run(
        runs,
        "slice",
        mined=["modA/core.py"],
        confirmed=[{"ruleId": "RULE-001", "source": "modA/core.py:1-2"}],
    )
    home = runs / "home"
    catalog_path = run / "analysis" / "rules_result.json"
    good = catalog_path.read_text(encoding="utf-8")
    lines: list[str] = []
    steps = iter(["tear", "mend"])

    def mutate(_seconds: float) -> None:
        if next(steps) == "tear":
            catalog_path.write_text(
                '{"system": "estate", "mode": "modules", "confirmed": [{"na', encoding="utf-8"
            )
        else:
            catalog_path.write_text(good + "\n", encoding="utf-8")  # a different size: a new signature

    outcome = watch(home, config_for(estate), max_passes=3, emit=lines.append, sleep=mutate)
    assert outcome.rebuilds == 2  # the torn pass did not count as a rebuild
    assert any(f.code == "W_TRACKER_RUN_SKIPPED" and "unreadable" in f.message for f in outcome.findings)
    assert any("views kept, retrying" in line for line in lines)
    status = (home / STATUS_FILENAME).read_text(encoding="utf-8")
    assert "RULE-001" in (home / "features" / "alpha.md").read_text(encoding="utf-8")
    assert "unreadable" not in status  # the torn pass never reached the views


def test_signature_and_delta_helpers(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    assert signal_signature(runs) == {}
    make_run(runs, "slice", mined=["modA/core.py"])
    signature = signal_signature(runs)
    assert "slice" in signature and "slice/analysis/rules_result.json" in signature
    assert "slice/.derive-spec/state.json" in signature
    estate = make_estate(tmp_path)
    from derive_spec_v2.tracker import build_rollup, discover_runs

    result = build_rollup(config_for(estate), discover_runs(runs))
    assert "slice: done [done/pending/done]" in delta_line(None, result)
    assert delta_line(result, result) == "no count changes"


def test_cli_watch_once_and_missing_home(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    runs = tmp_path / "runs"
    make_run(runs, "slice", mined=["modA/core.py"])
    home = runs / "home"
    cli = CliRunner()
    assert cli.invoke(app, ["tracker", "init", str(estate), "--home", str(home)]).exit_code == 0
    result = cli.invoke(app, ["tracker", "watch", "--home", str(home), "--once", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["rebuilds"] == 1 and payload["stopped"] == "once"
    assert ESTATE_NAME in (home / STATUS_FILENAME).read_text(encoding="utf-8")

    missing = cli.invoke(app, ["tracker", "watch", "--home", str(tmp_path / "nowhere"), "--once", "--json"])
    assert missing.exit_code == 2
    assert any(f["code"] == "E_CONFIG" for f in json.loads(missing.output)["findings"])


# ---------------------------------------------------------------------------
# fix-review-findings 9: watch signals, torn reads, failed stages (D17)


def _live(runs: Path, name: str = "live", **extra: object) -> Path:
    """A run mid-extraction: a partial checkpoint, extract running."""
    live: dict = dict(
        partial=True,
        no_modules=True,
        mined_files=["modA/core.py"],
        phase="mining",
        extract_status="running",
        propose_status="pending",
    )
    return make_run(runs, name, **(live | extra))


def test_a_quiet_run_turns_stalled_with_no_file_changed(tmp_path: Path) -> None:
    import time

    from derive_spec_v2.tracker import build_rollup, discover_runs

    estate = make_estate(tmp_path)
    runs = tmp_path / "runs"
    _live(runs)
    home = runs / "home"
    start = time.time()
    offset = [0.0]

    def forty_minutes_pass(_seconds: float) -> None:
        offset[0] += 40 * 60  # the run writes nothing

    outcome = watch(
        home,
        config_for(estate),
        max_passes=3,
        emit=lambda _l: None,
        sleep=forty_minutes_pass,
        now=lambda: start + offset[0],
    )
    assert outcome.rebuilds == 3  # 0, 40, 80 minutes: each crosses a stall multiple
    status = (home / STATUS_FILENAME).read_text(encoding="utf-8")
    assert "W_TRACKER_RUN_STALLED" in status and "for 80 min" in status and "⚠ stalled" in status
    # what tracker build shows at the same moment
    fresh = build_rollup(config_for(estate), discover_runs(runs), now=start + offset[0])
    assert [f.render() for f in fresh.health if f.code == "W_TRACKER_RUN_STALLED"] == [
        line.strip() for line in status.splitlines() if "W_TRACKER_RUN_STALLED" in line
    ]


def test_a_carry_rebuilds_and_the_calls_column_matches_a_build(tmp_path: Path) -> None:
    from derive_spec_v2.models.carry import CarriedSource, CarryItem, CarryPlan, write_carry
    from derive_spec_v2.tracker import build_rollup, discover_runs

    estate = make_estate(tmp_path)
    runs = tmp_path / "runs"
    run = make_run(
        runs,
        "b",
        mined=["modA/core.py"],
        confirmed=[{"source": "modA/core.py:1-2", "ruleId": "RULE-001"}],
        groups=[{"name": "g", "ruleIds": ["RULE-001"]}],
        passed_changes=[["RULE-001"]],
    )
    home = runs / "home"

    def carry(_seconds: float) -> None:
        source = CarriedSource(key="RULE-007", overlap=1.0, disposition="skip", note="n")
        items = [CarryItem(ruleId="RULE-001", sources=[source])]
        write_carry(run, CarryPlan(fromRun="/x", fromRunId="run-a", fingerprint="f", items=items))

    outcome = watch(home, config_for(estate), max_passes=2, emit=lambda _l: None, sleep=carry)
    assert outcome.rebuilds == 2
    watched = json.loads((home / "data" / "tracker.json").read_text(encoding="utf-8"))["rollups"]
    fresh = build_rollup(config_for(estate), discover_runs(runs)).rollups
    assert [r["callsNeeded"] for r in watched] == [r.callsNeeded for r in fresh]
    assert fresh[0].callsNeeded == 1


def _schema_invalid(run: Path) -> None:
    """A catalog that parses as JSON but fails the catalog shape (a card missing ruleId's peers)."""
    path = run / "analysis" / "rules_result.json"
    catalog = json.loads(path.read_text(encoding="utf-8"))
    catalog["confirmed"] = [{"name": "x", "source": "modB/service.py lines 1-2"}]
    path.write_text(json.dumps(catalog), encoding="utf-8")


def test_a_lasting_unreadable_catalog_does_not_freeze_the_views(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    runs = tmp_path / "runs"
    _live(runs, "good")
    _schema_invalid(make_run(runs, "old", mined=["modB/service.py"]))
    home = runs / "home"
    advanced = []

    def advance(_seconds: float) -> None:
        if not advanced:  # the good run checkpoints once; the bad catalog never changes
            advanced.append(True)
            _live(runs, "good", phase="refereeing")

    lines: list[str] = []
    outcome = watch(home, config_for(estate), max_passes=3, emit=lines.append, sleep=advance)
    assert "views kept, retrying" in lines[0]  # first seen: maybe a write in progress
    assert outcome.rebuilds == 1 and outcome.passes == 3  # unchanged since: lasting, rebuilt once
    status = (home / STATUS_FILENAME).read_text(encoding="utf-8")
    assert "W_TRACKER_RUN_SKIPPED: old: unreadable rules" in status
    assert "| `good` | running / pending / pending | refereeing (partial) |" in status


def test_a_file_that_keeps_changing_is_torn_for_at_most_three_passes(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    runs = tmp_path / "runs"
    run = make_run(runs, "slice", mined=["modA/core.py"])
    catalog_path = run / "analysis" / "rules_result.json"
    home = runs / "home"
    tears = iter(range(1, 10))

    def tear_again(_seconds: float) -> None:  # a different torn write every pass
        catalog_path.write_text('{"system": "estate", "confirmed": [' + "{" * next(tears), encoding="utf-8")

    lines: list[str] = []
    outcome = watch(home, config_for(estate), max_passes=5, emit=lines.append, sleep=tear_again)
    assert sum("views kept, retrying" in line for line in lines) == 3  # passes 2, 3, 4
    assert outcome.rebuilds == 2 and "rebuilt" in lines[-1]  # pass 5: reported skipped
    assert "slice: unreadable rules_result.json" in (home / STATUS_FILENAME).read_text(encoding="utf-8")


def test_a_run_named_unreadable_and_a_bad_store_do_not_freeze_the_views(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    runs = tmp_path / "runs"
    make_run(runs, "good", mined=["modA/core.py"])
    make_run(runs, "unreadable-x", system="other-system")
    stored = make_run(runs, "unreadable-store", mined=["modA/core.py"])
    (stored / ".derive-spec" / "dispositions.json").write_text(
        '{"entries": [{"ruleId": 1}]}', encoding="utf-8"
    )
    home = runs / "home"
    lines: list[str] = []
    outcome = watch(home, config_for(estate), max_passes=2, emit=lines.append, sleep=lambda _s: None)
    assert outcome.rebuilds == 1 and not outcome.findings  # lasting skips: no retry, no freeze
    assert not any("views kept" in line for line in lines)
    status = (home / STATUS_FILENAME).read_text(encoding="utf-8")
    assert "unreadable-x: system 'other-system' does not match" in status
    assert "unreadable-store: dispositions.json is not a readable dispositions store" in status


def test_until_done_counts_a_failed_run_as_finished(tmp_path: Path) -> None:
    import time

    estate = make_estate(tmp_path)
    runs = tmp_path / "runs"
    make_run(runs, "slice", mined=["modA/core.py"])  # propose done
    make_run(runs, "broke", mined=["modA/core.py"], extract_status="failed", propose_status="pending")
    later = time.time() + 2 * 60 * 60  # long past the stall threshold: still no stall signal
    outcome = watch(
        runs / "home",
        config_for(estate),
        until_done=True,
        emit=lambda _l: None,
        sleep=_no_sleep,
        now=lambda: later,
    )
    assert outcome.stopped == "done" and outcome.rebuilds == 1
    assert "W_TRACKER_RUN_STALLED" not in (runs / "home" / STATUS_FILENAME).read_text(encoding="utf-8")
    assert "broke/stall" not in signal_signature(runs, stall_minutes=15, now=later)


def test_a_torn_multibyte_journal_tail_keeps_the_build_and_the_watch_going(tmp_path: Path) -> None:
    from derive_spec_v2.tracker import build_rollup, discover_runs

    estate = make_estate(tmp_path)
    runs = tmp_path / "runs"
    run = _live(runs)
    journal = run / ".derive-spec" / "journal.jsonl"
    call = json.dumps({"type": "call", "key": "k1", "label": "extract modA — core"}, ensure_ascii=False)
    payload = {"name": "Total → tax"}  # utf-8 on disk, as the journal writes it
    result = json.dumps({"type": "result", "key": "k1", "payload": payload, "ok": True}, ensure_ascii=False)
    encoded = result.encode("utf-8")
    journal.write_bytes((call + "\n").encode("utf-8") + encoded[: encoded.index("→".encode()) + 1])

    built = build_rollup(config_for(estate), discover_runs(runs))
    assert built.runs[0].last_call == {"label": "extract modA — core", "at": "", "done": False, "ok": None}

    def complete(_seconds: float) -> None:
        journal.write_bytes((call + "\n" + result + "\n").encode("utf-8"))

    lines: list[str] = []
    outcome = watch(runs / "home", config_for(estate), max_passes=2, emit=lines.append, sleep=complete)
    assert outcome.rebuilds == 2 and outcome.stopped == "passes"
    data = json.loads((runs / "home" / "data" / "tracker.json").read_text(encoding="utf-8"))
    assert data["runs"][0]["lastCall"]["done"] is True  # the next poll read the completed line
