"""The tracker's Witnessed and Sites columns: evidence and decision-site joins, the
feature pages' flagged rules and open sites, and the watch signals (group 11)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from test_acts_model import act
from test_tracker import config_for, make_estate, make_run

from derive_spec_v2.acts import act_hash
from derive_spec_v2.acts.evidence import load_context
from derive_spec_v2.models.acts import Act, stored
from derive_spec_v2.tracker import build_rollup, discover_runs
from derive_spec_v2.tracker.views import STATUS_FILENAME, TRACKER_JSON_FILENAME, strip_stamp, write_views
from derive_spec_v2.tracker.watch import delta_line, signal_signature, watch

RULES = [
    {"ruleId": "RULE-001", "source": "modA/core.py:1-2"},
    {"ruleId": "RULE-002", "source": "modA/core.py:3-4"},
    {"ruleId": "RULE-003", "source": "shared/legacy.cbl:1-2"},
]


def drafted(key: str) -> dict:
    return stored(Act.model_validate(act(key=key)))


def site(file: str, line: int, kind: str = "branch") -> dict:
    return {
        "id": f"{file}:{line}:{kind}",
        "file": file,
        "line": line,
        "kind": kind,
        "finder": "ast",
        "text": f"if x{line}:",
    }


def records(run: Path, *results: tuple[str, str, str]) -> list[dict]:
    """Evidence records for the run's CURRENT scenarios and acts: (key, kind, result)."""
    ctx, findings = load_context(run)
    assert ctx is not None, findings
    return [
        {
            "key": key,
            "kind": kind,
            "result": result,
            "scenarioHash": ctx.scenarios[key]["hash"],
            "actHash": act_hash(ctx.acts.get(key)),
        }
        for key, kind, result in results
    ]


def put_evidence(run: Path, *results: tuple[str, str, str]) -> None:
    (run / ".derive-spec" / "evidence.json").write_text(json.dumps({"records": records(run, *results)}))


def build(estate: Path, runs: Path):  # noqa: ANN201
    return build_rollup(config_for(estate), discover_runs(runs))


def rollup(result: Any, feature: str) -> Any:
    return next(r for r in result.rollups if r.feature == feature)


def item(result: Any, path: str) -> Any:
    return next(i for i in result.items if i.path == path)


def status_row(home: Path, feature: str) -> list[str]:
    text = (home / STATUS_FILENAME).read_text(encoding="utf-8")
    line = next(line for line in text.splitlines() if line.startswith(f"| {feature} |"))
    return [cell.strip() for cell in line.strip("|").split("|")]


def test_a_home_without_acts_or_inventories_shows_dashes_and_the_same_rungs(tmp_path: Path) -> None:
    estate, runs = make_estate(tmp_path), tmp_path / "runs"
    make_run(runs, "a", mined=["modA/core.py"], confirmed=RULES[:2])
    result = build(estate, runs)
    home = runs / "home"
    write_views(home, result)
    header = next(
        line for line in (home / STATUS_FILENAME).read_text().splitlines() if line.startswith("| Feature |")
    )
    assert header.endswith("| Parity | Witnessed | Sites |")
    assert status_row(home, "Alpha")[-2:] == ["-", "-"]
    alpha = rollup(result, "Alpha")
    assert (alpha.acted, alpha.witnessed, alpha.inventoried) == (0, 0, False)
    assert alpha.files_per_rung["confirmed"] == 1 and item(result, "modA/core.py").legacyEvidence == {}
    assert result.runs[0].evidence is None


def test_witnessed_counts_rules_whose_current_legacy_evidence_holds(tmp_path: Path) -> None:
    estate, runs = make_estate(tmp_path), tmp_path / "runs"
    acts = {"RULE-001": drafted("RULE-001"), "RULE-002": drafted("RULE-002")}
    run = make_run(runs, "a", mined=["modA/core.py", "shared/legacy.cbl"], confirmed=RULES, acts=acts)
    put_evidence(
        run,
        ("RULE-001", "legacy", "holds"),
        ("RULE-001", "coverage", "missed"),
        ("RULE-002", "legacy", "contradicts"),
        ("RULE-002", "mutation", "survived"),
    )
    result = build(estate, runs)
    alpha = rollup(result, "Alpha")
    assert (alpha.witnessed, alpha.acted) == (1, 2)
    core = item(result, "modA/core.py")
    assert core.legacyEvidence == {
        "a:RULE-001": {"act": "drafted", "legacy": "holds", "coverage": "missed"},
        "a:RULE-002": {"act": "drafted", "legacy": "contradicts", "mutation": "survived"},
    }
    assert rollup(result, "Shared").acted == 0  # RULE-003 has no act
    assert result.runs[0].evidence == {"acted": 2, "witnessed": 1}
    assert core.rung == "confirmed"  # the ladder is untouched

    home = runs / "home"
    write_views(home, result)
    assert status_row(home, "Alpha")[-2:] == ["1/2", "-"] and status_row(home, "Shared")[-2:] == ["-", "-"]
    page = (home / "features" / "alpha.md").read_text()
    flagged = page.split("## Flagged by legacy evidence", 1)[1]
    assert "- a:RULE-001 — coverage `missed`" in flagged
    assert (
        "- a:RULE-002 — legacy `contradicts`" in flagged and "- a:RULE-002 — mutation `survived`" in flagged
    )
    data = json.loads((home / "data" / TRACKER_JSON_FILENAME).read_text())
    assert next(r for r in data["rollups"] if r["feature"] == "Alpha")["witnessed"] == 1
    assert next(i for i in data["items"] if i["path"] == "modA/core.py")["legacyEvidence"]["a:RULE-001"]
    assert data["runs"][0]["evidence"] == {"acted": 2, "witnessed": 1}


def test_stale_evidence_is_not_joined(tmp_path: Path) -> None:
    estate, runs = make_estate(tmp_path), tmp_path / "runs"
    run = make_run(
        runs, "a", mined=["modA/core.py"], confirmed=RULES[:1], acts={"RULE-001": drafted("RULE-001")}
    )
    put_evidence(run, ("RULE-001", "legacy", "holds"))
    assert rollup(build(estate, runs), "Alpha").witnessed == 1
    redrafted = drafted("RULE-001")
    redrafted["steps"][0]["path"] = "/api/elsewhere"
    (run / "analysis" / "acts.json").write_text(json.dumps({"acts": {"RULE-001": redrafted}}))
    result = build(estate, runs)
    assert item(result, "modA/core.py").legacyEvidence == {"a:RULE-001": {"act": "drafted"}}
    assert (rollup(result, "Alpha").witnessed, rollup(result, "Alpha").acted) == (0, 1)


def test_sites_come_from_the_newest_inventory_and_any_runs_citations(tmp_path: Path) -> None:
    estate, runs = make_estate(tmp_path), tmp_path / "runs"
    sites = [
        site("modA/core.py", 1),
        site("modA/core.py", 5),
        site("modA/core.py", 9),
        site("shared/legacy.cbl", 4),
    ]
    # run-a has the inventory and cites line 1; run-b (older, no inventory) cites line 5
    make_run(
        runs,
        "a",
        created="2026-11-05T10:00:00+00:00",
        mined=["modA/core.py"],
        confirmed=RULES[:1],
        sites=sites,
    )
    make_run(
        runs,
        "b",
        created="2026-11-01T10:00:00+00:00",
        mined=["modA/core.py"],
        confirmed=[{"ruleId": "RULE-001", "source": "modA/core.py:5-6"}],
        site_dispositions=[
            {"selector": "shared/legacy.cbl", "disposition": "not-a-rule", "note": "copybook"},
        ],
    )
    result = build(estate, runs)
    classes = {entry["id"]: entry["class"] for entry in item(result, "modA/core.py").sites}
    assert classes == {
        "modA/core.py:1:branch": "cited",
        "modA/core.py:5:branch": "cited",  # cited by the sibling run
        "modA/core.py:9:branch": "open",
    }
    assert item(result, "shared/legacy.cbl").sites[0]["class"] == "not-a-rule"  # dismissed in run-b
    alpha, shared = rollup(result, "Alpha"), rollup(result, "Shared")
    assert (alpha.sitesOpen, alpha.sitesTotal, alpha.inventoried) == (1, 3, True)
    assert (shared.sitesOpen, shared.sitesTotal) == (0, 1)

    home = runs / "home"
    write_views(home, result)
    assert status_row(home, "Alpha")[-2:] == ["-", "1/3"] and status_row(home, "Shared")[-1] == "0/1"
    page = (home / "features" / "alpha.md").read_text()
    assert "## Open decision sites" in page and "- `modA/core.py:9:branch` — `if x9:`" in page
    assert "modA/core.py:1:branch" not in page


def test_an_unreadable_evidence_store_skips_its_columns_and_keeps_the_rungs(tmp_path: Path) -> None:
    estate, runs = make_estate(tmp_path), tmp_path / "runs"
    run = make_run(
        runs, "a", mined=["modA/core.py"], confirmed=RULES[:1], acts={"RULE-001": drafted("RULE-001")}
    )
    (run / ".derive-spec" / "evidence.json").write_text('{"records": [')
    result = build(estate, runs)
    (skip,) = [f for f in result.health if f.code == "W_TRACKER_RUN_SKIPPED"]
    assert "evidence.json" in skip.message and result.runs[0].skips[0].torn is False
    assert (
        item(result, "modA/core.py").rung == "confirmed" and item(result, "modA/core.py").legacyEvidence == {}
    )
    assert rollup(result, "Alpha").acted == 0


def test_an_unreadable_inventory_skips_only_the_sites(tmp_path: Path) -> None:
    estate, runs = make_estate(tmp_path), tmp_path / "runs"
    run = make_run(runs, "a", mined=["modA/core.py"], confirmed=RULES[:1])
    (run / "analysis" / "sites.json").write_text("{half")
    result = build(estate, runs)
    (skip,) = [f for f in result.health if f.code == "W_TRACKER_RUN_SKIPPED"]
    assert "sites.json" in skip.message
    assert item(result, "modA/core.py").rung == "confirmed" and not rollup(result, "Alpha").inventoried


def test_views_are_unchanged_for_an_unchanged_home(tmp_path: Path) -> None:
    estate, runs = make_estate(tmp_path), tmp_path / "runs"
    make_run(runs, "a", mined=["modA/core.py"], confirmed=RULES[:1], sites=[site("modA/core.py", 9)])
    home = runs / "home"
    write_views(home, build(estate, runs))
    before = strip_stamp((home / STATUS_FILENAME).read_text())
    assert write_views(home, build(estate, runs), only_if_changed=True) == []
    assert strip_stamp((home / STATUS_FILENAME).read_text()) == before


def test_watch_rebuilds_when_evidence_is_recorded(tmp_path: Path) -> None:
    estate, runs = make_estate(tmp_path), tmp_path / "runs"
    run = make_run(
        runs, "a", mined=["modA/core.py"], confirmed=RULES[:2], acts={"RULE-001": drafted("RULE-001")}
    )
    home = runs / "home"
    lines: list[str] = []

    def record(_seconds: float) -> None:
        put_evidence(run, ("RULE-001", "legacy", "holds"))

    outcome = watch(home, config_for(estate), max_passes=2, emit=lines.append, sleep=record)
    assert outcome.rebuilds == 2
    assert "a: 1/1 witnessed" in lines[-1]
    assert status_row(home, "Alpha")[-2] == "1/1"


def test_the_four_stores_are_watch_signals_and_open_sites_show_in_the_delta(tmp_path: Path) -> None:
    estate, runs = make_estate(tmp_path), tmp_path / "runs"
    run = make_run(
        runs,
        "a",
        mined=["modA/core.py"],
        confirmed=RULES[:1],
        acts={},
        evidence=[],
        sites=[site("modA/core.py", 9), site("modA/core.py", 11)],
        site_dispositions=[],
    )
    signature = signal_signature(runs)
    for name in (
        "analysis/acts.json",
        ".derive-spec/evidence.json",
        "analysis/sites.json",
        ".derive-spec/site-dispositions.json",
    ):
        assert f"a/{name}" in signature
    before = build(estate, runs)
    entry = {"selector": "modA/core.py:9:branch", "disposition": "not-a-rule", "note": "plumbing"}
    (run / ".derive-spec" / "site-dispositions.json").write_text(json.dumps({"entries": [entry]}))
    assert signal_signature(runs) != signature
    assert "Alpha: -1 open sites" in delta_line(before, build(estate, runs))
