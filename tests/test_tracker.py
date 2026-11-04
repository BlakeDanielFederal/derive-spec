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
) -> Path:
    """A synthetic run output directory under `parent` (the tracker home's sibling)."""
    run_dir = parent / name
    analysis = run_dir / "analysis"
    analysis.mkdir(parents=True)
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
        "propose": {
            "status": "done",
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
    (analysis / "extract-rules.modules.json").write_text(
        json.dumps(
            [
                {"name": shard, "files": files}
                for shard, files in {f"shard-{i}": [f] for i, f in enumerate(mined or [])}.items()
            ]
        ),
        encoding="utf-8",
    )
    confirmed = confirmed or []
    (analysis / "rules_result.json").write_text(
        json.dumps(
            {
                "system": system,
                "mode": "modules",
                "confirmed": [
                    {
                        "name": c.get("name", f"Rule {c['ruleId']}"),
                        "category": "Validation",
                        "priority": "P1",
                        "source": c["source"],
                        "plainEnglish": "p",
                        "given": "g",
                        "when": "w",
                        "then": "t",
                        "confidence": "High",
                        "ruleId": c["ruleId"],
                        "suspectedDefect": c.get("suspectedDefect"),
                    }
                    for c in confirmed
                ],
            }
        ),
        encoding="utf-8",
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
    assert core.rules["confirmed"] == ["RULE-001"]
    assert core.rules["proposed"] == ["RULE-001"]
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
    assert alpha.files_per_rung == {"discovered": 0, "mined": 0, "confirmed": 1, "grouped": 0, "proposed": 0}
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
    assert core.flaggedRuleIds == ["RULE-001"]
    assert core.dispositions == {"RULE-001": "keep"}
    written = write_views(tmp_path / "home", result)
    status = next(p for p in written if p.name == STATUS_FILENAME).read_text(encoding="utf-8")
    assert "| Alpha |" in status and " | 1 | 1 |" in status  # Calls | Decided columns render
