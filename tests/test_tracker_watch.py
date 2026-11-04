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
