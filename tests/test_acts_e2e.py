"""End to end with a stub runner and local servers (group 12): extract -> the site
inventory -> drafted acts -> the legacy-only check, coverage and mutation against a
running "legacy" -> recorded evidence; then group -> propose -> parity prepare, with
the same evidence still current, the report's two sections and the tracker's two
columns. No AI CLI; nothing beyond localhost. The second half drafts through the real
openspec CLI, so it carries the ``openspec`` marker."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from test_acts_harness import RELOAD, TRACE, WIRED, duplicate_act, run, title_act
from test_e2e_stub import _card, make_full_stub
from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.models.rules import RuleCatalog

CARDS = {
    "calculations": [_card("Title limit is one hundred", "app/rules.py:1-1", "Calculation")],
    "validations": [
        _card("Duplicate email is rejected", "app/rules.py:2-3", "Validation"),
        _card("Title longer than the limit is rejected", "app/rules.py:4-5", "Validation"),
    ],
    "lifecycle": [_card("A registered user gets a token", "app/rules.py:2-2", "Lifecycle")],
}
PLUMBING = "import sys\n\n\ndef main(argv):\n    if not argv:\n        raise SystemExit(2)\n    return 0\n"
HAND = "def perform(client, side, scenario):\n    return [client.call('GET', '/api/ping')]\n"


def _lens(call) -> dict:  # noqa: ANN001
    lens = next(lens for lens in CARDS if f":{lens}:" in call.label)
    return {"rules": CARDS[lens], "coveredAreas": [lens], "injectionSuspects": []}


def _acts(call) -> dict:  # noqa: ANN001
    acts = []
    for ref in call.inputs["rules"]:
        if "Duplicate" in ref:
            made = duplicate_act()
        elif "longer" in ref:
            made = title_act()
        else:
            made = {"hand": "not reachable through one HTTP request"}
        made.pop("key", None)
        acts.append({"ruleRef": ref, **made})
    return {"acts": acts}


def cli(*args: str, stdin: str | None = None) -> tuple[int, dict[str, Any]]:
    result = CliRunner().invoke(app, [*args, "--json"], input=stdin)
    assert result.output.strip(), (args, result.exception)
    return result.exit_code, json.loads(result.output)


def ids_by_name(out: Path) -> dict[str, str]:
    catalog = RuleCatalog.model_validate_json((out / "analysis" / "rules_result.json").read_text())
    return {rule.name: rule.ruleId or "" for rule in catalog.confirmed}


def through_evidence(tmp_path: Path, apps, monkeypatch, capsys):  # noqa: ANN001, ANN201
    legacy = apps.src["legacy"]
    (legacy / "app" / "cli.py").write_text(PLUMBING)
    (legacy / "app" / "models.py").write_text('class User:\n    __tablename__ = "users"\n')
    stub = make_full_stub()
    stub.scripts["extract_lens"] = _lens
    stub.scripts["draft_acts"] = _acts
    stub.scripts["draft_reset"] = lambda call: {"tables": ["users", "invented_table"], "notes": ""}
    monkeypatch.setattr("derive_spec_v2.cli.get_runner", lambda cfg: stub)
    out = tmp_path / "derived" / "run-1"

    code, payload = cli("extract", str(legacy), "--output", str(out), "-r", "claude")
    assert code == 0, payload
    names = ids_by_name(out)
    assert len(names) == 4
    duplicate, title = names["Duplicate email is rejected"], names["Title longer than the limit is rejected"]

    # the inventory: the plumbing file's branch and raise are open until dismissed
    code, payload = cli("sites", "build", str(out))
    assert code == 0 and payload["sites"] == 2 and payload["files"] == 3
    code, payload = cli("sites", "status", str(out))
    assert code == 1 and payload["open"] == 2 and payload["files"][0]["file"] == "app/cli.py"
    assert cli("sites", "set", str(out), "app/cli.py", "not-a-rule", "--note", "argument plumbing")[0] == 0
    assert cli("sites", "status", str(out)) == (0, cli("sites", "status", str(out))[1])

    # drafted acts: two as steps, two by hand
    code, payload = cli("acts", "draft", str(out), "--legacy-database", "conduit_legacy")  # before propose
    assert code == 1 and (payload["drafted"], payload["hand"], payload["missing"]) == (2, 2, 0)
    generated = out / ".derive-spec" / "parity" / "adapters" / "align.py"
    assert (
        "TABLES = ['users']" in generated.read_text()
    )  # the generated reset (replaced by the test's own below)
    assert sorted(f["code"] for f in payload["findings"]) == [
        "W_ACT_HAND",
        "W_ACT_HAND",
        "W_RESET_TABLE_DROPPED",
    ]
    assert (payload["tables"], payload["tablesDropped"]) == (1, 1)

    # the project's side: adapters, then one harness run on legacy alone
    home = out / ".derive-spec" / "parity"
    for name, text in {**WIRED, "trace.py": TRACE, "mutate.py": RELOAD, "act.py": HAND}.items():
        import textwrap

        (home / "adapters" / name).write_text(textwrap.dedent(text))
    monkeypatch.setenv("DS2_PARITY_LEGACY_SRC", str(legacy))
    before = (legacy / "app" / "rules.py").read_bytes()
    capsys.readouterr()
    code, evidence_json, err = run(
        home, [out / "analysis" / "legacy-check", "--coverage", "--mutants"], monkeypatch, capsys
    )
    assert code == 0, err
    assert (legacy / "app" / "rules.py").read_bytes() == before

    code, payload = cli("acts", "record", "--stdin", str(out), stdin=evidence_json)
    assert code == 0 and payload["recorded"] == 4 + 4 + 2 and payload["rejected"] == 0
    code, payload = cli("acts", "status", str(out))
    found = {row["key"]: row for row in payload["rules"]}
    # the hand acts (one GET that never touches the rules) are caught by the coverage guard
    hand_keys = sorted(key for key, row in found.items() if row["act"] == "hand")
    assert code == 1 and len(hand_keys) == 2
    assert sorted((f["code"], f["element"]) for f in payload["findings"]) == [
        ("W_ACT_UNREACHED", key) for key in hand_keys
    ]
    for key in (duplicate, title):
        assert (found[key]["act"], found[key]["legacy"], found[key]["coverage"], found[key]["mutation"]) == (
            "drafted",
            "holds",
            "reached",
            "killed",
        )
    assert payload["totals"]["acts"] == {"drafted": 2, "hand": 2, "none": 0}
    assert payload["totals"]["legacy"]["unchecked"] == 2
    return out, stub, found


def test_extract_to_recorded_evidence_with_no_ai_cli(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    out, stub, _ = through_evidence(tmp_path, apps, monkeypatch, capsys)
    assert [call.template for call in stub.calls].count("draft_acts") == 1
    # building the inventory and recording evidence changed no journal key
    calls = len(stub.calls)
    assert cli("acts", "draft", str(out))[0] == 1 and len(stub.calls) == calls
    report = CliRunner().invoke(app, ["report", str(out)])
    assert report.exit_code == 0
    text = (out / "PIPELINE_REPORT.md").read_text()
    assert "## Decision sites" in text and "- 0 open of 2 (0 cited, 2 not-a-rule)" in text
    assert "## Legacy evidence" in text and "- acts: 2 drafted, 2 hand, 0 missing" in text


@pytest.mark.openspec
def test_evidence_stays_current_through_propose_and_reaches_the_tracker(  # noqa: ANN001
    tmp_path,
    apps,
    monkeypatch,
    capsys,  # noqa: F811
) -> None:
    out, stub, before = through_evidence(tmp_path, apps, monkeypatch, capsys)
    assert cli("group", str(out), "--resume")[0] == 0
    code, payload = cli("propose", str(out), "--resume")
    assert code == 0, payload
    # the database declared by `acts draft` before propose survives propose's init (D11)
    import yaml

    config = yaml.safe_load((out / "openspec" / "config.yaml").read_text())
    assert config["parity"]["legacyDatabase"] == "conduit_legacy" and config["schema"] == "spec-driven"
    assert (out / "openspec" / "changes").is_dir() and (out / "openspec" / "specs").is_dir()
    calls = len(stub.calls)

    code, payload = cli("parity", "prepare", str(out))
    assert code in (0, 1) and payload["interface"] == "http"
    changes = sorted((out / "openspec" / "changes").glob("derive-*"))
    assert len(changes) == 2 and all((change / "parity" / "acts.json").is_file() for change in changes)

    # the evidence recorded before any change existed still counts
    code, payload = cli("acts", "status", str(out))
    assert {row["key"]: row for row in payload["rules"]} == before

    # today's parity verdict, from the same drafted acts on both systems
    home = out / ".derive-spec" / "parity"
    recorded = 0
    for change in changes:
        capsys.readouterr()
        code, verdicts, err = run(home, [change], monkeypatch, capsys)
        assert code == 0, err
        assert {v["verdict"] for v in json.loads(verdicts)["verdicts"]} == {"same"}
        code, payload = cli("parity", "record", "--stdin", str(out), stdin=verdicts)
        assert code == 0
        recorded += payload["recorded"]
    assert recorded == 4
    code, payload = cli("parity", "status", str(out))
    assert payload["missing"] == 0
    assert sum(change["evidence"]["acts"]["drafted"] for change in payload["changes"]) == 2
    assert sum(change["evidence"]["mutation"]["killed"] for change in payload["changes"]) == 2
    guards = [f["code"] for f in payload["findings"] if f["code"].startswith(("W_ACT", "W_LEGACY", "W_EVID"))]
    assert guards == ["W_ACT_UNREACHED", "W_ACT_UNREACHED"]  # the two hand acts, as before

    # a resume over the finished run spends nothing
    assert cli("resume", str(out))[0] == 0 and len(stub.calls) == calls

    text = (out / "PIPELINE_REPORT.md").read_text()
    assert "## Decision sites" in text and "## Legacy evidence" in text
    assert "- mutation: 2 killed, 0 survived, 0 invalid" in text

    tracker_home = tmp_path / "derived" / "tracker"
    runner = CliRunner()
    assert (
        runner.invoke(
            app, ["tracker", "init", str(apps.src["legacy"]), "--home", str(tracker_home)]
        ).exit_code
        == 0
    )
    runner.invoke(app, ["tracker", "build", "--home", str(tracker_home)])
    status = (tracker_home / "STATUS.md").read_text()
    assert "| Parity | Witnessed | Sites |" in status
    rows = [line for line in status.splitlines() if line.rstrip().endswith("| 2/4 | 0/2 |")]
    assert rows, status
