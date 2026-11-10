"""The extraction tracker: toml, inventory, joins, views, health, CLI."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.findings import CODES
from derive_spec_v2.tracker import (
    TOML_FILENAME,
    Exclusion,
    Feature,
    Retired,
    Signoff,
    TrackerConfig,
    build_inventory,
    build_rollup,
    discover_runs,
    health_findings,
    read_tracker_toml,
)
from derive_spec_v2.tracker.views import DATA_DIRNAME, STATUS_FILENAME, TRACKER_JSON_FILENAME, write_views

# ---------------------------------------------------------------------------
# fixture helpers


ESTATE_NAME = "estate"


def make_estate(parent: Path) -> Path:
    """A named estate (two modules + shared + vendored) so runs' system matches its name."""
    root = parent / ESTATE_NAME
    for name in ["modA/core.py", "modA/util.py", "modB/service.py", "shared/legacy.cbl"]:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x = 1\n" * 10, encoding="utf-8")
    vendored = root / "node_modules" / "dep" / "dep.js"
    vendored.parent.mkdir(parents=True)
    vendored.write_text("module.exports = 1\n", encoding="utf-8")
    return root


def _card(c: dict) -> dict:
    return {
        "name": c.get("name", f"Rule {c.get('ruleId') or c['source']}"),
        "category": "Validation",
        "priority": "P1",
        "source": c["source"],
        "plainEnglish": "p",
        "given": "g",
        "when": "w",
        "then": "t",
        "confidence": "High",
        "ruleId": c.get("ruleId"),
        "suspectedDefect": c.get("suspectedDefect"),
    }


def make_run(
    parent: Path,
    name: str,
    *,
    system: str = "estate",
    created: str = "2026-11-01T10:00:00+00:00",
    mined: list[str] | None = None,
    confirmed: list[dict] | None = None,
    groups: list[dict] | None = None,
    passed_changes: list[list[str]] | None = None,
    corrupt: bool = False,
    partial: bool = False,
    pending: list[dict] | None = None,
    mined_files: list[str] | None = None,
    phase: str = "done",
    extract_status: str = "done",
    propose_status: str = "done",
    no_catalog: bool = False,
    no_modules: bool = False,
    verdicts: dict[str, str] | None = None,
    folded: list[dict] | None = None,
    acts: dict[str, dict] | None = None,
    evidence: list[dict] | None = None,
    sites: list[dict] | None = None,
    site_dispositions: list[dict] | None = None,
) -> Path:
    """A synthetic run output directory under `parent` (the tracker home's sibling).

    `partial` freezes it mid-extraction: confirmed rules carry no ids, `pending`
    lists candidates awaiting their referee, `mined_files` is the checkpoint's
    mined list (lens-mode runs have no shard list file: `no_modules`). `folded`
    lists the catalog's folded entries (name, source, into).
    """
    run_dir = parent / name
    analysis = run_dir / "analysis"
    analysis.mkdir(parents=True, exist_ok=True)
    state_dir = run_dir / ".derive-spec"
    if corrupt:
        (state_dir).mkdir(exist_ok=True)
        (state_dir / "state.json").write_text("{not json", encoding="utf-8")
        return run_dir
    state = {
        "runId": f"run-{name}",
        "created": created,
        "system": system,
        "source": "/tmp/estate",
        "outputDir": str(run_dir),
        "extract": {"status": extract_status},
        "propose": {
            "status": propose_status,
            "changes": [
                {
                    "changeId": f"derive-{i}",
                    "slug": f"c{i}",
                    "capability": "cap",
                    "status": "gate-passed",
                    "ruleIds": rule_ids,
                }
                for i, rule_ids in enumerate(passed_changes or [], start=1)
            ],
        },
    }
    (state_dir).mkdir(exist_ok=True)
    (state_dir / "state.json").write_text(json.dumps(state), encoding="utf-8")
    if not no_modules:
        (analysis / "extract-rules.modules.json").write_text(
            json.dumps(
                [
                    {"name": shard, "files": files}
                    for shard, files in {f"shard-{i}": [f] for i, f in enumerate(mined or [])}.items()
                ]
            ),
            encoding="utf-8",
        )
    if no_catalog:
        return run_dir
    catalog: dict = {
        "system": system,
        "mode": "modules",
        "confirmed": [_card(c) for c in confirmed or []],
        "partial": partial,
        "pending": [_card(c) for c in pending or []],
        "folded": folded or [],
    }
    if partial or mined_files is not None:
        catalog["progress"] = {
            "phase": phase,
            "round": 1,
            "shardsDone": 1,
            "shardsTotal": 2,
            "candidates": len(confirmed or []) + len(pending or []),
            "confirmed": len(confirmed or []),
            "p0Judged": 0,
            "p0Total": 1,
            "minedFiles": mined_files or [],
            "calls": 7,
            "costUsd": 1.5,
            "updatedAt": "2026-11-04T05:10:00+00:00",
        }
    (analysis / "rules_result.json").write_text(json.dumps(catalog), encoding="utf-8")
    if verdicts:
        (state_dir / "parity.json").write_text(
            json.dumps(
                {
                    "records": [
                        {
                            "ruleId": rule_id,
                            "change": "derive-1",
                            "verdict": verdict,
                            "expectedNote": "",
                            "runId": "p-1",
                            "date": "2026-11-04",
                        }
                        for rule_id, verdict in verdicts.items()
                    ]
                }
            ),
            encoding="utf-8",
        )
    # add-drafted-acts-and-extraction-guards (D21): acts, evidence, the site inventory, dismissals
    if acts is not None:
        (analysis / "acts.json").write_text(
            json.dumps({"runId": f"run-{name}", "interface": "http", "acts": acts}), encoding="utf-8"
        )
    if evidence is not None:
        (state_dir / "evidence.json").write_text(json.dumps({"records": evidence}), encoding="utf-8")
    if sites is not None:
        (analysis / "sites.json").write_text(
            json.dumps({"runId": f"run-{name}", "at": created, "files": 1, "sites": sites}), encoding="utf-8"
        )
    if site_dispositions is not None:
        (state_dir / "site-dispositions.json").write_text(
            json.dumps({"entries": site_dispositions}), encoding="utf-8"
        )
    (analysis / "GROUPINGS.json").write_text(
        json.dumps(
            {
                "groups": [
                    {
                        "name": g["name"],
                        "slug": g.get("slug", g["name"]),
                        "rationale": "r",
                        "capability": "cap",
                        "ruleIds": g["ruleIds"],
                    }
                    for g in groups or []
                ],
                "verification": {"ok": True},
            }
        ),
        encoding="utf-8",
    )
    return run_dir


def config_for(root: Path, **overrides: object) -> TrackerConfig:
    cfg = TrackerConfig(
        source_root=root,
        features=[
            Feature(name="Alpha", selection=["modA/*"]),
            Feature(name="Shared", selection=["shared/*"]),
        ],
        exclusions=[Exclusion(glob="modA/util.py", reason="dead helper")],
        signoffs=[Signoff(feature="Alpha", when="2026-10-01")],
    )
    for key, value in overrides.items():
        setattr(cfg, key, value)
    return cfg


# ---------------------------------------------------------------------------
# toml


def test_read_tracker_toml(tmp_path: Path) -> None:
    toml = tmp_path / TOML_FILENAME
    toml.write_text(
        f'[source]\nroot = "{tmp_path}"\n\n'
        '[[features]]\nname = "Alpha"\nselection = ["modA/*"]\n\n'
        '[[exclusions]]\nglob = "gen/*"\nreason = "machine-generated"\n\n'
        '[[signoffs]]\nfeature = "Alpha"\nwhen = "2026-10-01"\n',
        encoding="utf-8",
    )
    config, findings = read_tracker_toml(toml)
    assert config is not None and not findings
    assert config.features[0].name == "Alpha"
    assert config.exclusions[0].reason == "machine-generated"
    assert config.signoffs[0].feature == "Alpha"


def test_read_tracker_toml_setup_errors(tmp_path: Path) -> None:
    missing, findings = read_tracker_toml(tmp_path / "nope.toml")
    assert missing is None and any(f.code == "E_CONFIG" for f in findings)

    broken = tmp_path / TOML_FILENAME
    broken.write_text("[[features]\nname =", encoding="utf-8")  # syntax error
    _, findings = read_tracker_toml(broken)
    assert any("does not parse" in f.message for f in findings)

    nosel = tmp_path / "b.toml"
    nosel.write_text(f'[source]\nroot = "{tmp_path}"\n\n[[features]]\nname = "X"\n', encoding="utf-8")
    _, findings = read_tracker_toml(nosel)
    assert any("no selection" in f.message for f in findings)


# ---------------------------------------------------------------------------
# inventory


def test_inventory_reuses_the_shard_walk(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    items = build_inventory(estate, [Feature(name="A", selection=["modA/*"])], [])
    paths = [i.path for i in items]
    assert paths == ["modA/core.py", "modA/util.py", "modB/service.py", "shared/legacy.cbl"]
    assert not any("node_modules" in p for p in paths)  # vendored code is not in the denominator
    by_kind = {i.path: i.kind for i in items}
    assert by_kind["modA/core.py"] == "python" and by_kind["shared/legacy.cbl"] == "cobol"


def test_exclusions_are_recorded_not_silent(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    config = config_for(estate)
    items = build_inventory(estate, config.features, config.exclusions)
    util = next(i for i in items if i.path == "modA/util.py")
    assert util.excluded and util.exclusion_reason == "dead helper"


# ---------------------------------------------------------------------------
# joins and ladder


def test_ladder_climbs_across_runs(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    make_run(
        tmp_path / "runs",
        "slice-a",
        mined=["modA/core.py"],
        confirmed=[{"ruleId": "RULE-001", "source": "modA/core.py:5-9"}],
        groups=[{"name": "Alpha", "ruleIds": ["RULE-001"]}],
        passed_changes=[["RULE-001"]],
    )
    make_run(tmp_path / "runs", "slice-b", created="2026-11-02T10:00:00+00:00", mined=["modA/core.py"])
    config = config_for(estate)
    runs = discover_runs(tmp_path / "runs")
    result = build_rollup(config, runs)
    core = next(i for i in result.items if i.path == "modA/core.py")
    assert core.rung == "proposed"
    assert core.rules["confirmed"] == ["slice-a:RULE-001"]  # rule ids are qualified by their run
    assert core.rules["proposed"] == ["slice-a:RULE-001"]
    assert sorted(core.mined_by) == ["slice-a", "slice-b"]
    util = next(i for i in result.items if i.path == "modA/util.py")
    assert util.rung == "discovered"  # in the walk, never mined
    service = next(i for i in result.items if i.path == "modB/service.py")
    assert service.rung == "discovered" and not service.features  # unassigned


def test_foreign_system_and_corrupt_runs_are_skipped(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    make_run(tmp_path / "runs", "good", mined=["modA/core.py"])
    make_run(tmp_path / "runs", "foreign", system="other-system")
    make_run(tmp_path / "runs", "broken", corrupt=True)
    config = config_for(estate)
    runs = discover_runs(tmp_path / "runs")
    assert len(runs) == 3
    result = build_rollup(config, runs)
    warnings = {f.code for f in result.health}
    assert "W_TRACKER_RUN_SKIPPED" in warnings and "W_TRACKER_RUN_SKIPPED" in CODES
    assert sum(1 for r in result.runs if r.included) == 1


def test_citations_outside_inventory_are_anomalies(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    make_run(tmp_path / "runs", "slice", confirmed=[{"ruleId": "RULE-001", "source": "ghost/path.java:1-2"}])
    config = config_for(estate)
    result = build_rollup(config, discover_runs(tmp_path / "runs"))
    assert any("ghost/path.java" in a for a in result.anomalies)


# ---------------------------------------------------------------------------
# rollups, views, health


def test_rollups_count_per_feature(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    make_run(
        tmp_path / "runs",
        "slice",
        mined=["modA/core.py", "shared/legacy.cbl"],
        confirmed=[{"ruleId": "RULE-001", "source": "modA/core.py:1-2"}],
    )
    config = config_for(estate)
    result = build_rollup(config, discover_runs(tmp_path / "runs"))
    alpha = next(r for r in result.rollups if r.feature == "Alpha")
    assert alpha.files_per_rung == {
        "discovered": 0,
        "mined": 0,
        "sighted": 0,
        "confirmed": 1,
        "grouped": 0,
        "proposed": 0,
        "verified": 0,
    }
    assert alpha.rules == 1  # util.py is excluded from the counts, core.py is confirmed


def test_views_render_with_banner_and_rebuild_stably(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    make_run(tmp_path / "runs", "slice", mined=["modA/core.py"])
    config = config_for(estate)
    runs = discover_runs(tmp_path / "runs")
    home = tmp_path / "home"
    written = write_views(home, build_rollup(config, runs))
    names = {p.name for p in written}
    assert names == {STATUS_FILENAME, "alpha.md", "shared.md", TRACKER_JSON_FILENAME}

    status = (home / STATUS_FILENAME).read_text(encoding="utf-8")
    assert "DO NOT EDIT" in status and "# Extraction Tracker — estate" in status
    assert "| Alpha |" in status and "runs: run-slice" in status
    page = (home / "features" / "alpha.md").read_text(encoding="utf-8")
    assert "`modA/core.py`" in page and "mined" in page
    data = json.loads((home / DATA_DIRNAME / TRACKER_JSON_FILENAME).read_text(encoding="utf-8"))
    assert data["items"][0]["path"]

    def strip_time(text: str) -> str:
        return "\n".join(line for line in text.splitlines() if not line.startswith("     at:"))

    before = {p.name: strip_time(p.read_text(encoding="utf-8")) for p in written}
    write_views(home, build_rollup(config, runs))
    after = {p.name: strip_time(p.read_text(encoding="utf-8")) for p in written}
    assert before == after  # rebuild differs only in the stamp


def test_health_lint_codes(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    make_run(tmp_path / "runs", "slice", created="2026-11-05T10:00:00+00:00", mined=["modA/core.py"])
    config = config_for(estate)  # signoff 2026-10-01 < run 2026-11-05 → stale
    config.features.append(Feature(name="Ghost", selection=["no-such-dir/*"]))
    config.exclusions.append(Exclusion(glob="gone/*", reason="deleted"))
    result = build_rollup(config, discover_runs(tmp_path / "runs"))
    codes = {f.code for f in health_findings(result)}
    assert "W_TRACKER_UNASSIGNED" in codes  # modB/service.py
    assert "W_TRACKER_STALE_SELECTION" in codes  # Ghost
    assert "W_TRACKER_STALE_EXCLUSION" in codes  # gone/*
    assert "W_TRACKER_SIGNOFF_STALE" in codes  # signed off before the run


def test_signoff_fresh_stays_clean(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    make_run(tmp_path / "runs", "slice", created="2026-11-05T10:00:00+00:00", mined=["modA/core.py"])
    config = config_for(estate)
    config.signoffs = [Signoff(feature="Alpha", when="2026-11-06")]
    result = build_rollup(config, discover_runs(tmp_path / "runs"))
    assert all(f.code != "W_TRACKER_SIGNOFF_STALE" for f in health_findings(result))


# ---------------------------------------------------------------------------
# init and the CLI surface


def test_init_seeds_from_top_level_dirs_and_keeps_edits(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    runner = CliRunner()
    home = tmp_path / "home"
    result = runner.invoke(app, ["tracker", "init", str(estate), "--home", str(home)])
    assert result.exit_code == 0
    toml = home / TOML_FILENAME
    seeded = toml.read_text(encoding="utf-8")
    for expected in ["modA", "modB", "shared", str(estate)]:
        assert expected in seeded
    assert "node_modules" not in seeded  # no feature for vendored dirs

    toml.write_text(seeded.replace("modA", "Edited"), encoding="utf-8")
    again = runner.invoke(app, ["tracker", "init", str(estate), "--home", str(home)])
    assert again.exit_code == 0
    assert "kept" in again.output
    assert "Edited" in toml.read_text(encoding="utf-8")  # never clobbered


def test_cli_build_and_health_end_to_end(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    make_run(
        tmp_path,
        "slice-a",
        mined=["modA/core.py", "shared/legacy.cbl"],
        confirmed=[{"ruleId": "RULE-001", "source": "modA/core.py:1-2"}],
        groups=[{"name": "Alpha", "ruleIds": ["RULE-001"]}],
        passed_changes=[["RULE-001"]],
    )
    home = tmp_path / "home"  # home's parent holds the runs
    runner = CliRunner()
    assert runner.invoke(app, ["tracker", "init", str(estate), "--home", str(home)]).exit_code == 0

    build = runner.invoke(app, ["tracker", "build", "--home", str(home), "--json"])
    assert build.exit_code == 0, build.output
    payload = json.loads(build.output)
    assert payload["includedRuns"] == 1 and payload["items"] == 4
    assert (home / STATUS_FILENAME).is_file()

    # the seeded toml covers every top-level dir, so health is clean
    clean = runner.invoke(app, ["tracker", "health", "--home", str(home), "--json"])
    assert clean.exit_code == 0, clean.output
    # a stale feature makes health warn, and health alone exits 1
    with open(home / TOML_FILENAME, "a") as handle:
        handle.write('\n[[features]]\nname = "Ghost"\nselection = ["no-such-dir/*"]\n')
    health = runner.invoke(app, ["tracker", "health", "--home", str(home), "--json"])
    assert health.exit_code == 1
    lint = json.loads(health.output)
    assert lint["warnings"] >= 1

    missing = runner.invoke(app, ["tracker", "build", "--home", str(tmp_path / "empty")])
    assert missing.exit_code == 2  # no home/toml: setup error


def test_missing_source_is_a_setup_error(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        app, ["tracker", "init", str(tmp_path / "gone"), "--home", str(tmp_path / "h")]
    )
    assert result.exit_code == 2


def test_tracker_disposition_columns(tmp_path: Path) -> None:
    """A decided defect shows in the feature rollup and on the item's keys."""
    from derive_spec_v2.models.disposition import store_path
    from derive_spec_v2.textio import write_text_atomic

    estate = make_estate(tmp_path)
    make_run(
        tmp_path,
        "slice-a",
        mined=["modA/core.py"],
        confirmed=[
            {"ruleId": "RULE-001", "source": "modA/core.py:1-2", "suspectedDefect": "rounds down wrongly"}
        ],
        groups=[{"name": "Alpha", "ruleIds": ["RULE-001"]}],
        passed_changes=[["RULE-001"]],
    )
    write_text_atomic(
        store_path(tmp_path / "slice-a"),
        '{"entries": [{"ruleId": "RULE-001", "disposition": "keep", "note": "live with it", '
        '"at": "2026-11-04", "packet": "x"}]}',
    )
    config = config_for(estate)
    result = build_rollup(config, discover_runs(tmp_path))
    alpha = next(r for r in result.rollups if r.feature == "Alpha")
    assert alpha.callsNeeded == 1 and alpha.decided == 1
    core = next(i for i in result.items if i.path == "modA/core.py")
    assert core.flaggedRuleIds == ["slice-a:RULE-001"]
    assert core.dispositions == {"slice-a:RULE-001": "keep"}
    written = write_views(tmp_path / "home", result)
    status = next(p for p in written if p.name == STATUS_FILENAME).read_text(encoding="utf-8")
    assert "| Alpha |" in status and " | 1 | 1 | 0 |" in status  # Calls | Decided | Parity columns render


# ---------------------------------------------------------------------------
# live runs: checkpoints, the two new rungs, the stall lint


def test_live_run_without_a_catalog_is_included(tmp_path: Path) -> None:
    """A run that has only just started (state written, no checkpoint yet)."""
    estate = make_estate(tmp_path)
    make_run(
        tmp_path / "runs",
        "fresh",
        no_catalog=True,
        no_modules=True,
        extract_status="pending",
        propose_status="pending",
    )
    result = build_rollup(config_for(estate), discover_runs(tmp_path / "runs"), now=0.0)
    run = result.runs[0]
    assert run.included and run.stages == {"extract": "pending", "group": "pending", "propose": "pending"}
    assert run.progress is None and not run.partial
    assert all(i.rung == "discovered" for i in result.items)
    assert not any(f.code == "W_TRACKER_RUN_SKIPPED" for f in result.health)


def test_partial_catalog_joins_files_without_ids(tmp_path: Path) -> None:
    """Mid-run: confirmed → confirmed (no id), pending → sighted, the checkpoint's
    mined list → mined even with no shard list file (lens mode)."""
    estate = make_estate(tmp_path)
    make_run(
        tmp_path / "runs",
        "live",
        partial=True,
        phase="refereeing",
        no_modules=True,
        extract_status="running",
        propose_status="pending",
        confirmed=[{"source": "modA/core.py:1-2"}],
        pending=[{"source": "shared/legacy.cbl:3-4"}],
        mined_files=["modA/core.py", "shared/legacy.cbl", "modB/service.py"],
    )
    result = build_rollup(config_for(estate), discover_runs(tmp_path / "runs"), now=0.0)
    by_path = {i.path: i for i in result.items}
    assert by_path["modA/core.py"].rung == "confirmed" and by_path["modA/core.py"].rules["confirmed"] == []
    assert by_path["shared/legacy.cbl"].rung == "sighted"
    assert by_path["modB/service.py"].rung == "mined"
    run = result.runs[0]
    assert run.partial and run.progress is not None
    assert run.progress["phase"] == "refereeing" and run.progress["minedFiles"] == 3
    assert run.stages["extract"] == "running"


def test_a_sighting_falls_back_when_refuted(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    runs_dir = tmp_path / "runs"
    kwargs = dict(
        partial=True,
        no_modules=True,
        extract_status="running",
        propose_status="pending",
        mined_files=["shared/legacy.cbl"],
    )
    make_run(runs_dir, "live", pending=[{"source": "shared/legacy.cbl:3-4"}], **kwargs)
    first = build_rollup(config_for(estate), discover_runs(runs_dir), now=0.0)
    assert next(i for i in first.items if i.path == "shared/legacy.cbl").rung == "sighted"
    # the referee refuted it: the next checkpoint has no pending candidate for the file
    make_run(runs_dir, "live", pending=[], **kwargs)
    second = build_rollup(config_for(estate), discover_runs(runs_dir), now=0.0)
    assert next(i for i in second.items if i.path == "shared/legacy.cbl").rung == "mined"


def test_parity_verdicts_verify_a_file_and_failures_are_listed(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    make_run(
        tmp_path / "runs",
        "done",
        mined=["modA/core.py", "shared/legacy.cbl"],
        confirmed=[
            {"ruleId": "RULE-001", "source": "modA/core.py:1-2"},
            {"ruleId": "RULE-002", "source": "shared/legacy.cbl:1-2"},
        ],
        groups=[{"name": "G", "ruleIds": ["RULE-001", "RULE-002"]}],
        passed_changes=[["RULE-001", "RULE-002"]],
        verdicts={"RULE-001": "meets", "RULE-002": "failed"},
    )
    result = build_rollup(config_for(estate), discover_runs(tmp_path / "runs"))
    by_path = {i.path: i for i in result.items}
    assert by_path["modA/core.py"].rung == "verified"
    assert by_path["modA/core.py"].rules["verified"] == ["done:RULE-001"]
    assert by_path["shared/legacy.cbl"].rung == "proposed"  # a failed verdict never advances
    alpha = next(r for r in result.rollups if r.feature == "Alpha")
    assert alpha.parityDecided == 1 and alpha.files_per_rung["verified"] == 1
    written = write_views(tmp_path / "home", result)
    shared = next(p for p in written if p.name == "shared.md").read_text(encoding="utf-8")
    assert "## Parity failures" in shared and "RULE-002" in shared
    status = next(p for p in written if p.name == STATUS_FILENAME).read_text(encoding="utf-8")
    assert "| verified |" in status  # the seven-rung header


def test_stall_lint_flags_quiet_unfinished_runs(tmp_path: Path) -> None:
    import os
    import time

    estate = make_estate(tmp_path)
    run = make_run(
        tmp_path / "runs",
        "quiet",
        partial=True,
        no_modules=True,
        extract_status="running",
        propose_status="pending",
        confirmed=[{"source": "modA/core.py:1-2"}],
    )
    old = time.time() - 40 * 60
    for path in (run / "analysis" / "rules_result.json", run / ".derive-spec" / "state.json"):
        os.utime(path, (old, old))
    result = build_rollup(config_for(estate), discover_runs(tmp_path / "runs"))
    stalled = [f for f in result.health if f.code == "W_TRACKER_RUN_STALLED"]
    assert stalled and "quiet" in stalled[0].message and "extract is running" in stalled[0].message
    assert result.runs[0].stalled_minutes is not None and result.runs[0].stalled_minutes >= 39
    assert "W_TRACKER_RUN_STALLED" in CODES
    assert any(f.code == "W_TRACKER_RUN_STALLED" for f in health_findings(result))

    # a generous threshold, or a finished run, is quiet
    relaxed = build_rollup(config_for(estate), discover_runs(tmp_path / "runs"), stall_minutes=60)
    assert not any(f.code == "W_TRACKER_RUN_STALLED" for f in relaxed.health)
    make_run(tmp_path / "runs", "finished", mined=["modA/core.py"])
    for path in (
        tmp_path / "runs" / "finished" / "analysis" / "rules_result.json",
        tmp_path / "runs" / "finished" / ".derive-spec" / "state.json",
    ):
        os.utime(path, (old, old))
    again = build_rollup(config_for(estate), discover_runs(tmp_path / "runs"))
    assert [f.message.split(":")[0] for f in again.health if f.code == "W_TRACKER_RUN_STALLED"] == ["quiet"]

    # the CLI exposes the threshold and build still exits 0
    home = tmp_path / "runs" / "home"
    cli = CliRunner()
    assert cli.invoke(app, ["tracker", "init", str(estate), "--home", str(home)]).exit_code == 0
    build = cli.invoke(app, ["tracker", "build", "--home", str(home), "--json"])
    assert build.exit_code == 0
    health = cli.invoke(app, ["tracker", "health", "--home", str(home), "--stall-minutes", "60", "--json"])
    assert "W_TRACKER_RUN_STALLED" not in health.output


def test_live_runs_section_follows_the_checkpoint_and_journal(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    run = make_run(
        tmp_path / "runs",
        "live",
        partial=True,
        phase="p0-panel",
        no_modules=True,
        extract_status="running",
        propose_status="pending",
        confirmed=[{"source": "modA/core.py:1-2"}],
        mined_files=["modA/core.py"],
    )
    (run / ".derive-spec" / "journal.jsonl").write_text(
        '{"type": "call", "key": "k1", "label": "referee", "at": "2026-11-04T05:09:00+00:00"}\n'
        '{"type": "result", "key": "k1", "payload": {}, "ok": true}\n'
        '{"type": "call", "key": "k2", "label": "p0:login-gate:j1", "at": "2026-11-04T05:11:30+00:00"}\n'
        "{torn line",
        encoding="utf-8",
    )
    result = build_rollup(config_for(estate), discover_runs(tmp_path / "runs"), now=0.0)
    run_info = result.runs[0]
    assert run_info.last_call == {
        "label": "p0:login-gate:j1",
        "at": "2026-11-04T05:11:30+00:00",
        "done": False,
        "ok": None,
    }
    written = write_views(tmp_path / "home", result)
    status = next(p for p in written if p.name == STATUS_FILENAME).read_text(encoding="utf-8")
    assert "## Live runs" in status
    assert "running / pending / pending" in status and "p0-panel (partial)" in status
    assert "`p0:login-gate:j1` 05:11:30 (in flight)" in status
    assert "2026-11-04T05:10:00+00:00" in status  # the checkpoint's updated-at
    data = json.loads((tmp_path / "home" / DATA_DIRNAME / TRACKER_JSON_FILENAME).read_text(encoding="utf-8"))
    assert data["runs"][0]["progress"]["phase"] == "p0-panel" and data["runs"][0]["partial"] is True
    assert data["runs"][0]["lastCall"]["label"] == "p0:login-gate:j1"


# ---------------------------------------------------------------------------
# sibling runs, retired runs, carried calls (add-answer-carry-over)


def _two_siblings(tmp_path: Path) -> Path:
    """run-a and run-b each confirm a DIFFERENT rule numbered RULE-001 citing modA/core.py;
    run-a's has a verdict and a disposition, run-b's has neither."""
    root = make_estate(tmp_path)
    for name, source in (("run-a", "modA/core.py:1-2"), ("run-b", "modA/core.py:5-6")):
        make_run(
            tmp_path,
            name,
            mined=["modA/core.py"],
            confirmed=[{"ruleId": "RULE-001", "source": source}],
            groups=[{"name": "g", "ruleIds": ["RULE-001"]}],
            passed_changes=[["RULE-001"]],
            verdicts={"RULE-001": "same"} if name == "run-a" else None,
        )
    from derive_spec_v2.models.disposition import DispositionEntry, append_entries

    append_entries(tmp_path / "run-a", [DispositionEntry(ruleId="RULE-001", disposition="keep")])
    return root


def test_sibling_runs_rule_ids_never_merge(tmp_path: Path) -> None:
    root = _two_siblings(tmp_path)
    result = build_rollup(config_for(root), discover_runs(tmp_path))
    core = next(i for i in result.items if i.path == "modA/core.py")
    assert core.rules["proposed"] == ["run-a:RULE-001", "run-b:RULE-001"]
    assert core.dispositions == {"run-a:RULE-001": "keep"}
    assert core.parityVerdicts == {"run-a:RULE-001": "same"}
    assert core.rung == "proposed"  # run-b's RULE-001 has no verdict of its own
    alpha = next(r for r in result.rollups if r.feature == "Alpha")
    assert alpha.rules == 2 and alpha.parityDecided == 1


def test_a_retired_run_leaves_the_ladder(tmp_path: Path) -> None:
    root = _two_siblings(tmp_path)
    retire_b = config_for(root, retired=[Retired(run="run-b", reason="a slice we dropped")])
    result = build_rollup(retire_b, discover_runs(tmp_path))
    core = next(i for i in result.items if i.path == "modA/core.py")
    assert core.rung == "verified" and core.rules["proposed"] == [
        "run-a:RULE-001"
    ]  # run-b contributes nothing
    run_b = next(r for r in result.runs if r.directory.name == "run-b")
    assert (run_b.included, run_b.retired, run_b.reason) == (False, True, "retired: a slice we dropped")
    assert not [f for f in result.health if f.code == "W_TRACKER_RUN_SKIPPED"]  # retiring is a decision

    retire_a = config_for(root, retired=[Retired(run="run-a", reason="superseded by run-b")])
    result = build_rollup(retire_a, discover_runs(tmp_path))
    core = next(i for i in result.items if i.path == "modA/core.py")
    assert core.rung == "proposed" and core.rules["proposed"] == ["run-b:RULE-001"]
    home = tmp_path / "tracker"
    write_views(home, result)
    assert "| `run-a` |" in (home / STATUS_FILENAME).read_text(encoding="utf-8")
    assert "no — retired: superseded by run-b" in (home / STATUS_FILENAME).read_text(encoding="utf-8")
    data = json.loads((home / DATA_DIRNAME / TRACKER_JSON_FILENAME).read_text(encoding="utf-8"))
    run_a = next(r for r in data["runs"] if r["directory"] == "run-a")
    assert run_a["retired"] is True and run_a["included"] is False


def test_a_stale_retired_entry_is_linted(tmp_path: Path) -> None:
    root = _two_siblings(tmp_path)
    cfg = config_for(root, retired=[Retired(run="run-gone", reason="old")])
    lint = health_findings(build_rollup(cfg, discover_runs(tmp_path)))
    assert [f.element for f in lint if f.code == "W_TRACKER_STALE_RETIRED"] == ["run-gone"]


def test_tracker_toml_reads_retired_runs_and_files_without_them(tmp_path: Path) -> None:
    toml = tmp_path / TOML_FILENAME
    toml.write_text(
        '[source]\nroot = "/tmp/estate"\n\n[[features]]\nname = "Alpha"\nselection = ["modA/*"]\n\n'
        '[[retired]]\nrun = "run-a"\nreason = "superseded"\n',
        encoding="utf-8",
    )
    config, findings = read_tracker_toml(toml)
    assert config is not None and findings == []
    assert [(r.run, r.reason) for r in config.retired] == [("run-a", "superseded")]
    toml.write_text('[source]\nroot = "/tmp/estate"\n\n[[features]]\nname = "A"\nselection = ["a/*"]\n')
    config, findings = read_tracker_toml(toml)
    assert config is not None and config.retired == []


def test_a_carried_rule_counts_as_a_call(tmp_path: Path) -> None:
    from derive_spec_v2.models.carry import CarriedSource, CarryItem, CarryPlan, write_carry

    root = make_estate(tmp_path)
    run = make_run(
        tmp_path,
        "run-b",
        mined=["modA/core.py"],
        confirmed=[{"ruleId": "RULE-001", "source": "modA/core.py:1-2"}],  # clean: no label
        groups=[{"name": "g", "ruleIds": ["RULE-001"]}],
    )
    before = build_rollup(config_for(root), discover_runs(tmp_path))
    assert next(r for r in before.rollups if r.feature == "Alpha").callsNeeded == 0
    write_carry(
        run,
        CarryPlan(
            fromRun="/runs/a",
            fromRunId="run-run-a",
            fingerprint="f",
            items=[
                CarryItem(
                    ruleId="RULE-001",
                    sources=[CarriedSource(key="RULE-009", overlap=1.0, disposition="keep")],
                )
            ],
        ),
    )
    result = build_rollup(config_for(root), discover_runs(tmp_path))
    alpha = next(r for r in result.rollups if r.feature == "Alpha")
    assert (alpha.callsNeeded, alpha.decided) == (1, 0)
    assert next(i for i in result.items if i.path == "modA/core.py").flaggedRuleIds == ["run-b:RULE-001"]


# ---------------------------------------------------------------------------
# fix-review-findings 9: failed stages, journal decoding, toml types, pages, folded rules


def test_a_failed_stage_is_not_a_stall(tmp_path: Path) -> None:
    import os
    import time

    estate = make_estate(tmp_path)
    run = make_run(
        tmp_path / "runs",
        "broke",
        partial=True,
        no_modules=True,
        mined_files=["modA/core.py"],
        phase="mining",
        extract_status="failed",
        propose_status="pending",
    )
    two_hours_ago = time.time() - 2 * 60 * 60
    for path in (run / "analysis" / "rules_result.json", run / ".derive-spec" / "state.json"):
        os.utime(path, (two_hours_ago, two_hours_ago))
    result = build_rollup(config_for(estate), discover_runs(tmp_path / "runs"))
    assert not [f for f in result.health if f.code == "W_TRACKER_RUN_STALLED"]
    assert result.runs[0].stalled_minutes is None
    write_views(tmp_path / "runs" / "home", result)
    status = (tmp_path / "runs" / "home" / STATUS_FILENAME).read_text(encoding="utf-8")
    assert "| `broke` | failed / pending / pending |" in status and "stalled" not in status


def test_tracker_toml_types_are_setup_errors(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    toml = home / TOML_FILENAME
    cli = CliRunner()
    feature = f'[source]\nroot = "{estate}"\n\n[[features]]\nname = "Alpha"\n'
    cases = {
        # a string selection would be read per character ("*" matches the whole estate)
        feature + 'selection = "modA/*"\n': "selection",
        feature + 'selection = ["modA/*", 3]\n': "selection",
        f'source = "{estate}"\n': "[source]",
    }
    for text, named in cases.items():
        toml.write_text(text, encoding="utf-8")
        config, findings = read_tracker_toml(toml)
        assert config is None and [f.code for f in findings] == ["E_CONFIG"], text
        assert named in findings[0].message, findings[0].message
        for command in ("build", "health", "watch"):
            args = ["tracker", command, "--home", str(home), "--json"] + (
                ["--once"] if command == "watch" else []
            )
            result = cli.invoke(app, args)
            assert result.exit_code == 2, (command, text, result.output)
            assert [f["code"] for f in json.loads(result.output)["findings"]] == ["E_CONFIG"]


def test_feature_pages_are_unique_and_current(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    make_run(tmp_path / "runs", "slice", mined=["modA/core.py"])
    runs = discover_runs(tmp_path / "runs")
    home = tmp_path / "home"
    features = home / "features"
    two_names = config_for(
        estate,
        features=[
            Feature(name="Auth API", selection=["modA/*"]),
            Feature(name="auth_api", selection=["modB/*"]),
            Feature(name="billing", selection=["shared/*"]),
        ],
    )
    write_views(home, build_rollup(two_names, runs))
    assert sorted(p.name for p in features.iterdir()) == ["auth-api-2.md", "auth-api.md", "billing.md"]
    assert "# Feature — Auth API" in (features / "auth-api.md").read_text(encoding="utf-8")
    page = (features / "auth-api-2.md").read_text(encoding="utf-8")
    assert "# Feature — auth_api" in page and "`modB/service.py`" in page

    # billing leaves tracker.toml: its page goes; a hand-written note (no banner) stays
    (features / "notes.md").write_text("# my notes\n", encoding="utf-8")
    two_names.features = two_names.features[:2]
    write_views(home, build_rollup(two_names, discover_runs(tmp_path / "runs")), only_if_changed=True)
    assert sorted(p.name for p in features.iterdir()) == ["auth-api-2.md", "auth-api.md", "notes.md"]
    assert (features / "notes.md").read_text(encoding="utf-8") == "# my notes\n"


def test_folded_rules_still_confirmed_are_flagged_per_run(tmp_path: Path) -> None:
    estate = make_estate(tmp_path)
    confirmed = [{"ruleId": f"RULE-{i:03d}", "source": f"modA/core.py:{i}-{i}"} for i in range(1, 22)]
    folded = [
        {"name": f"Rule RULE-{i:03d}", "source": f"modA/core.py:{i}-{i}", "into": "RULE-001"}
        for i in range(2, 22)
    ]
    make_run(tmp_path, "pre-fix", mined=["modA/core.py"], confirmed=confirmed, folded=folded)
    make_run(tmp_path, "clean", mined=["modA/core.py"], confirmed=confirmed[:1])
    home = tmp_path / "home"
    cli = CliRunner()
    assert cli.invoke(app, ["tracker", "init", str(estate), "--home", str(home)]).exit_code == 0

    health = cli.invoke(app, ["tracker", "health", "--home", str(home), "--json"])
    assert health.exit_code == 1, health.output
    flagged = [f for f in json.loads(health.output)["findings"] if f["code"] == "W_CATALOG_FOLDED_CONFIRMED"]
    assert len(flagged) == 1 and flagged[0]["message"].startswith("pre-fix: 20 rule(s)")
    assert "RULE-002" in flagged[0]["message"] and "RULE-001," not in flagged[0]["message"]

    build = cli.invoke(app, ["tracker", "build", "--home", str(home), "--json"])
    assert build.exit_code == 0, build.output
    assert any(f["code"] == "W_CATALOG_FOLDED_CONFIRMED" for f in json.loads(build.output)["findings"])
    assert "W_CATALOG_FOLDED_CONFIRMED: pre-fix: 20 rule(s)" in (home / STATUS_FILENAME).read_text(
        encoding="utf-8"
    )


def test_a_tracker_toml_that_is_not_utf8_is_a_setup_error(tmp_path: Path) -> None:
    from derive_spec_v2.tracker import read_tracker_toml

    home = tmp_path / "tracker"
    home.mkdir()
    (home / "tracker.toml").write_bytes(b'[source]\nroot = "caf\xe9"\n')
    config, findings = read_tracker_toml(home / "tracker.toml")
    assert config is None and [f.code for f in findings] == ["E_CONFIG"]
