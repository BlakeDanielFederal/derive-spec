"""The decision-site inventory: finders, the build, the citation join, dispositions by
selector, and `ds2 sites build|set|status` (group 9)."""

from __future__ import annotations

import json
import re
import textwrap
from pathlib import Path
from typing import Any

import pytest
from conftest import StubRunner
from pydantic import ValidationError
from typer.testing import CliRunner

from derive_spec_v2.cli import app
from derive_spec_v2.config import SitesConfig
from derive_spec_v2.extract.pipeline import snapshot_source
from derive_spec_v2.models.sites import load_site_dispositions, load_sites, site_dispositions_path, sites_path
from derive_spec_v2.sites.finders import (
    LANGUAGES,
    ConfigPattern,
    config_sites,
    language_of,
    pattern_sites,
    python_sites,
)
from derive_spec_v2.textio import write_text_atomic

VIEWS = textwrap.dedent(
    """\
    from flask import Blueprint
    blueprint = Blueprint("user", __name__)

    @blueprint.route("/api/users", methods=("POST",))
    def register(email, **kwargs):
        user = find(email)
        # if user is None:
        if user is not None:
            raise Duplicate("taken")
        elif not email:
            raise Invalid()
        label = "x" if kwargs else "y"
        while pending():
            step()
        assert email, "if this were a branch it would be in a string"
        db.session.add(user)
        return label
    """
)
PLUMBING = "import click\n\n\ndef lint(fix):\n    if fix:\n        run()\n    raise SystemExit(0)\n"


def rule(rid: str, source: str, also: list[str] | None = None) -> dict:
    return {
        "name": f"Rule {rid}",
        "category": "Validation",
        "priority": "P1",
        "source": source,
        "plainEnglish": "p",
        "given": "g",
        "when": "w",
        "then": "t",
        "confidence": "High",
        "ruleId": rid,
        "alsoCited": also or [],
    }


def make_sites_run(
    parent: Path,
    files: dict[str, str] | None = None,
    rules: list[dict] | None = None,
    *,
    mined: list[str] | None = None,
    lens: bool = False,
    partial: bool = False,
    rejected: list[dict] | None = None,
) -> Path:
    files = {"conduit/user/views.py": VIEWS, "conduit/commands.py": PLUMBING} if files is None else files
    legacy = parent / "legacy"
    for rel, text in files.items():
        (legacy / rel).parent.mkdir(parents=True, exist_ok=True)
        (legacy / rel).write_text(text, encoding="utf-8")
    run = parent / "run"
    (run / "analysis").mkdir(parents=True)
    (run / ".derive-spec").mkdir(parents=True)
    mined = sorted(files) if mined is None else mined
    catalog: dict[str, Any] = {
        "system": "legacy",
        "mode": "lenses" if lens else "modules",
        "confirmed": rules if rules is not None else [rule("RULE-018", "conduit/user/views.py:6-9")],
        "rejected": rejected or [],
        "partial": partial,
    }
    if lens:
        catalog["progress"] = {"phase": "done", "minedFiles": mined}
    else:
        shards = [{"name": "all", "files": mined}]
        write_text_atomic(run / "analysis" / "extract-rules.modules.json", json.dumps(shards))
    if partial:
        for card in catalog["confirmed"]:
            card.pop("ruleId", None)
    write_text_atomic(run / "analysis" / "rules_result.json", json.dumps(catalog))
    state = {
        "runId": "run-sites",
        "created": "2026-11-09T10:00:00+00:00",
        "system": "legacy",
        "source": str(legacy),
        "outputDir": str(run),
        "sourceSnapshot": snapshot_source(legacy).model_dump(mode="json"),
        "extract": {"status": "done"},
    }
    write_text_atomic(run / ".derive-spec" / "state.json", json.dumps(state))
    return run


def cli(*args: str) -> tuple[int, dict[str, Any]]:
    result = CliRunner().invoke(app, [*args, "--json"])
    return result.exit_code, json.loads(result.output)


def codes(payload: dict[str, Any]) -> list[str]:
    return [f["code"] for f in payload["findings"]]


def built(run: Path, *args: str) -> dict[str, Any]:
    code, payload = cli("sites", "build", str(run), *args)
    assert code in (0, 1), payload
    return payload


def site_ids(run: Path, file: str | None = None) -> list[str]:
    inventory = load_sites(run)
    assert inventory is not None
    return [site.id for site in inventory.sites if file is None or site.file == file]


# -- finders --------------------------------------------------------------------------------


def test_python_sites_come_from_the_syntax_tree() -> None:
    assert python_sites(VIEWS) == [
        (4, "route"),
        (8, "branch"),
        (9, "raise"),
        (10, "branch"),
        (11, "raise"),
        (12, "branch"),
        (13, "branch"),
        (15, "branch"),
    ]


def test_a_commented_out_branch_and_a_string_are_not_sites() -> None:
    assert python_sites('# if user is None:\nif user is None:\n    x = "if y: raise Z"\n') == [(2, "branch")]


def test_match_cases_and_bare_decorators() -> None:
    text = "@app.route\ndef f(x):\n    match x:\n        case 1:\n            pass\n"
    text += "        case _:\n            pass\n"
    assert python_sites(text) == [(4, "branch"), (6, "branch")]  # a decorator with no path is no route
    assert python_sites('@router.get("/x")\nasync def g():\n    pass\n') == [(1, "route")]
    assert python_sites('@get("/x")\ndef h():\n    pass\n') == [(1, "route")]
    assert python_sites('@cache.memoize("key")\ndef i():\n    pass\n') == []


def test_python_that_does_not_parse_falls_back_to_patterns() -> None:
    old = 'print "x"\n# if skipped:\nif total > limit:\n    raise TooMuch\n'
    assert python_sites(old) is None
    language = language_of("legacy/old.py")
    assert language is not None and pattern_sites(old, language) == [(3, "branch"), (4, "raise")]


@pytest.mark.parametrize(
    ("name", "text", "expected"),
    [
        (
            "PAY.cbl",
            "000100 IDENTIFICATION DIVISION.\n000200* IF COMMENTED\n000300     IF HOURS > 40\n"
            "000400     EVALUATE TRUE\n000500        WHEN OTHER\n000600     STOP RUN.\n",
            [(3, "branch"), (4, "branch"), (5, "branch"), (6, "raise")],
        ),
        (
            "Pay.java",
            "// if (x) {}\nif (hours > 40) {\n} else if (hours < 0) {\n  throw new Bad();\n}\n"
            "switch (k) {\n  case 1:\n}\n",
            [(2, "branch"), (3, "branch"), (4, "raise"), (6, "branch"), (7, "branch")],
        ),
        ("Pay.cs", "if (a)\n{\n    throw new Exception();\n}\n", [(1, "branch"), (3, "raise")]),
        ("pay.ts", "if (a) {\n  throw new Error('x');\n}\n/* if (b) */\n", [(1, "branch"), (2, "raise")]),
        ("pay.js", "while (a) { }\n", [(1, "branch")]),
        (
            "pay.go",
            'if err != nil {\n\treturn fmt.Errorf("bad")\n} else if x {\n\tpanic("no")\n}\n'
            "switch v {\ncase 1:\n}\n",
            [(1, "branch"), (2, "raise"), (3, "branch"), (4, "raise"), (6, "branch"), (7, "branch")],
        ),
    ],
)
def test_shipped_line_patterns(name: str, text: str, expected: list) -> None:
    language = language_of(name)
    assert language is not None and pattern_sites(text, language) == expected


def test_every_shipped_extension_has_a_language_and_others_have_none() -> None:
    assert {".py", ".cbl", ".cob", ".cpy", ".java", ".cs", ".js", ".jsx", ".ts", ".tsx", ".go"} == set(
        LANGUAGES
    )
    assert language_of("x.rpgle") is None and language_of("README.md") is None


def test_config_patterns_cover_by_glob() -> None:
    write = ConfigPattern("write", "**/*.py", re.compile(r"db\.session\.(add|delete)\("))
    assert write.covers("conduit/user/views.py") and write.covers("autoapp.py") and not write.covers("a.go")
    assert config_sites("conduit/user/views.py", VIEWS, [write]) == [(16, "write")]
    assert config_sites("a.go", VIEWS, [write]) == []


def test_a_bad_site_pattern_is_a_config_error() -> None:
    with pytest.raises(ValidationError, match="invalid regular expression"):
        SitesConfig(patterns=[{"kind": "write", "regex": "db.(add"}])
    with pytest.raises(ValidationError):
        SitesConfig(patterns=[{"kind": "delete", "regex": "x"}])


# -- build ----------------------------------------------------------------------------------


def test_a_mined_files_sites_are_listed_with_zero_calls(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path)
    payload = built(run)
    assert payload["findings"] == [] and payload["sites"] == 10 and payload["files"] == 2
    assert payload["byFinder"] == {"ast": 10}
    assert site_ids(run, "conduit/commands.py") == [
        "conduit/commands.py:5:branch",
        "conduit/commands.py:7:raise",
    ]
    inventory = load_sites(run)
    assert inventory is not None and inventory.runId == "run-sites"
    first = inventory.sites[2]
    assert (first.id, first.finder, first.text) == (
        "conduit/user/views.py:4:route",
        "ast",
        '@blueprint.route("/api/users", methods=("POST",))',
    )
    assert not (run / ".derive-spec" / "journal.jsonl").exists()


def test_rebuilds_are_identical_apart_from_the_timestamp(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path)
    built(run)
    first = json.loads(sites_path(run).read_text())
    built(run)
    second = json.loads(sites_path(run).read_text())
    assert {**first, "at": ""} == {**second, "at": ""}


def test_a_file_outside_the_runs_slice_is_not_listed(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path, mined=["conduit/user/views.py"])
    built(run)
    assert {site.rsplit(":", 2)[0] for site in site_ids(run)} == {"conduit/user/views.py"}


def test_a_lens_run_uses_the_catalogs_mined_list(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path, lens=True)
    assert built(run)["sites"] == 10


def test_two_sites_on_one_line_get_distinct_ids(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path, {"a.py": "x = (1 if a else 2) + (3 if b else 4)\n"}, rules=[])
    built(run)
    assert site_ids(run) == ["a.py:1:branch", "a.py:1:branch#2"]


def test_an_unknown_language_is_counted_and_warned(tmp_path: Path) -> None:
    run = make_sites_run(
        tmp_path, {"a.rpgle": "IF X;\n", "b.rpgle": "x\n", "c.py": "if a:\n    pass\n"}, rules=[]
    )
    code, payload = cli("sites", "build", str(run))
    assert code == 1 and codes(payload) == ["W_SITES_UNINVENTORIED"]
    assert payload["uninventoried"] == ["a.rpgle", "b.rpgle"] and payload["files"] == 1


def test_a_python_2_file_is_inventoried_by_pattern(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path, {"old.py": 'print "x"\nif total > limit:\n    pass\n'}, rules=[])
    payload = built(run)
    assert payload["byFinder"] == {"pattern": 1} and site_ids(run) == ["old.py:2:branch"]


def test_the_project_declares_its_writes(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path)
    config = tmp_path / "derive-spec.yaml"
    config.write_text(
        "sites:\n  patterns:\n    - kind: write\n      glob: '**/*.py'\n"
        "      regex: 'db\\.session\\.(add|delete)\\('\n"
        "    - kind: branch\n      regex: '^\\s*if user is not None'\n"
    )
    payload = built(run, "--config", str(config))
    assert payload["byFinder"] == {"ast": 10, "config": 1}  # the config branch repeats an ast site: one site
    inventory = load_sites(run)
    assert inventory is not None
    (write,) = [site for site in inventory.sites if site.kind == "write"]
    assert (write.id, write.finder, write.text) == (
        "conduit/user/views.py:16:write",
        "config",
        "db.session.add(user)",
    )


def test_config_patterns_inventory_a_language_without_a_finder(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path, {"a.rpgle": "IF X;\nx\n"}, rules=[])
    config = tmp_path / "c.yaml"
    config.write_text("sites:\n  patterns:\n    - {kind: branch, glob: '*.rpgle', regex: '^\\s*IF\\b'}\n")
    payload = built(run, "--config", str(config))
    assert payload["uninventoried"] == [] and site_ids(run) == ["a.rpgle:1:branch"]


@pytest.mark.parametrize(
    "text",
    [
        "sites:\n  patterns:\n    - {kind: delete, regex: x}\n",
        "sites:\n  patterns:\n    - {kind: write, regex: '('}\n",
    ],
)
def test_a_bad_config_writes_nothing(tmp_path: Path, text: str) -> None:
    run = make_sites_run(tmp_path)
    config = tmp_path / "c.yaml"
    config.write_text(text)
    result = CliRunner().invoke(app, ["sites", "build", str(run), "--config", str(config), "--json"])
    assert result.exit_code == 2 and "E_CONFIG" in result.output and not sites_path(run).exists()


def test_edited_legacy_and_a_checkpoint_are_refused(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path / "a")
    (tmp_path / "a" / "legacy" / "conduit" / "commands.py").write_text(PLUMBING + "\n# edited\n")
    code, payload = cli("sites", "build", str(run))
    assert code == 2 and codes(payload) == ["E_SITES_SOURCE_CHANGED"] and not sites_path(run).exists()
    partial = make_sites_run(tmp_path / "b", partial=True)
    code, payload = cli("sites", "build", str(partial))
    assert code == 2 and codes(payload) == ["E_EXTRACT_PARTIAL"] and not sites_path(partial).exists()


# -- classification, dispositions, status -----------------------------------------------------


def status(run: Path, *args: str) -> tuple[int, dict[str, Any]]:
    return cli("sites", "status", str(run), *args)


def set_(run: Path, *args: str) -> tuple[int, dict[str, Any]]:
    return cli("sites", "set", str(run), *args)


def test_status_without_an_inventory_names_the_build(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path)
    code, payload = status(run)
    assert (
        code == 2
        and codes(payload) == ["E_CONFIG"]
        and "ds2 sites build" in payload["findings"][0]["message"]
    )


def test_a_site_is_cited_dismissed_or_open(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path)  # RULE-018 cites views.py:6-9
    built(run)
    code, payload = status(run)
    assert code == 1 and codes(payload) == ["W_SITES_OPEN"]
    assert (payload["sites"], payload["cited"], payload["not-a-rule"], payload["open"]) == (10, 2, 0, 8)
    assert payload["byKind"]["branch"] == {"cited": 1, "not-a-rule": 0, "open": 5}
    assert payload["byKind"]["raise"] == {"cited": 1, "not-a-rule": 0, "open": 2}
    assert payload["files"] == [
        {"file": "conduit/user/views.py", "open": 6, "sites": 8},
        {"file": "conduit/commands.py", "open": 2, "sites": 2},
    ]
    assert payload["openSites"][0] == {
        "id": "conduit/commands.py:5:branch",
        "kind": "branch",
        "finder": "ast",
        "text": "if fix:",
    }
    assert "8 decision site(s)" in payload["findings"][0]["message"]


def test_another_sighting_cites_too_and_a_refuted_one_does_not(tmp_path: Path) -> None:
    rules = [rule("RULE-018", "conduit/user/views.py:8-9", ["conduit/user/views.py:10-11"])]
    refuted = rule("RULE-X", "conduit/user/views.py:12-15")
    rejected = [{"rule": refuted, "rejectionReason": "not there"}]
    run = make_sites_run(tmp_path, rules=rules, rejected=rejected)
    built(run)
    _, payload = status(run, "--file", "conduit/user/*")
    open_ids = [site["id"] for site in payload["openSites"]]
    assert payload["cited"] == 4  # lines 8, 9 (citation) and 10, 11 (the other sighting)
    assert "conduit/user/views.py:12:branch" in open_ids and "conduit/user/views.py:10:branch" not in open_ids


def test_a_plumbing_file_is_dismissed_whole(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path)
    built(run)
    code, payload = set_(
        run, "conduit/commands.py", "not-a-rule", "--note", "CLI plumbing, no business behavior"
    )
    assert code == 0 and payload["covers"] == 2
    code, payload = status(run)
    assert payload["not-a-rule"] == 2 and payload["open"] == 6
    assert [row["file"] for row in payload["files"]] == ["conduit/user/views.py"]
    (entry,) = load_site_dispositions(run).entries
    assert entry.note == "CLI plumbing, no business behavior" and entry.at


def test_a_range_and_a_single_site_can_be_dismissed_and_withdrawn(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path)
    built(run)
    set_(run, "conduit/user/views.py:10-13", "not-a-rule", "--note", "argument plumbing")
    set_(run, "conduit/user/views.py:4:route", "not-a-rule", "--note", "routing table, covered elsewhere")
    assert status(run)[1]["not-a-rule"] == 5
    built(run)  # dispositions follow their selectors across a rebuild
    assert status(run)[1]["not-a-rule"] == 5
    code, payload = set_(run, "conduit/user/views.py:10-13", "open")
    assert code == 0 and payload["covers"] == 4
    assert status(run)[1]["not-a-rule"] == 1
    assert len(load_site_dispositions(run).entries) == 3  # append-only


def test_a_cited_site_stays_cited_under_a_dismissal(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path)
    built(run)
    set_(run, "conduit/user/views.py", "not-a-rule", "--note", "all of it")
    payload = status(run)[1]
    assert payload["cited"] == 2 and payload["not-a-rule"] == 6


@pytest.mark.parametrize(
    "args",
    [
        ("conduit/commands.py", "not-a-rule"),
        ("conduit/commands.py", "not-a-rule", "--note", "  "),
        ("conduit/commands.py", "skip", "--note", "x"),
    ],
)
def test_a_dismissal_without_a_note_or_an_unknown_word_is_refused(tmp_path: Path, args: tuple) -> None:
    run = make_sites_run(tmp_path)
    built(run)
    code, payload = set_(run, *args)
    assert code == 2 and codes(payload) == ["E_SITES_VOCAB"]
    assert not site_dispositions_path(run).exists()


def test_a_selector_covering_nothing_is_recorded_and_reported_stale(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path)
    built(run)
    code, payload = set_(run, "conduit/gone.py", "not-a-rule", "--note", "typo")
    assert code == 1 and codes(payload) == ["W_SITES_STALE_SELECTOR"] and payload["covers"] == 0
    code, payload = status(run)
    assert codes(payload) == ["W_SITES_OPEN", "W_SITES_STALE_SELECTOR"]
    assert payload["findings"][1]["element"] == "conduit/gone.py"
    assert len(load_site_dispositions(run).entries) == 1  # never deleted


def test_everything_accounted_for_is_clean(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path, rules=[rule("RULE-001", "conduit/user/views.py:1-17")])
    built(run)
    set_(run, "conduit/commands.py", "not-a-rule", "--note", "plumbing")
    code, payload = status(run)
    assert code == 0 and payload["open"] == 0 and payload["findings"] == [] and payload["openSites"] == []


def test_the_open_listing_is_capped_unless_all(tmp_path: Path) -> None:
    body = "".join(f"if a{n}:\n    pass\n" for n in range(60))
    run = make_sites_run(tmp_path, {"big.py": body}, rules=[])
    built(run)
    _, capped = status(run)
    _, everything = status(run, "--all")
    assert (capped["open"], capped["openListed"], len(capped["openSites"])) == (60, 50, 50)
    assert everything["openListed"] == 60


def test_unreadable_stores_are_setup_errors(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path)
    built(run)
    site_dispositions_path(run).write_text('{"entries": [')
    code, payload = status(run)
    assert code == 2 and codes(payload) == ["E_CONFIG"]
    assert set_(run, "conduit/commands.py", "not-a-rule", "--note", "x")[0] == 2
    assert site_dispositions_path(run).read_text() == '{"entries": ['


def test_site_text_never_enters_a_prompt_and_a_draft_replays(tmp_path: Path) -> None:
    from test_acts_draft import TEMPLATE, draft, good_reply, make_acts_run

    run = make_acts_run(tmp_path, 2)
    first = StubRunner({TEMPLATE: good_reply})
    draft(run, first)
    (run / "analysis" / "extract-rules.modules.json").write_text(
        json.dumps([{"name": "a", "files": ["app/views.py"]}])
    )
    assert built(run)["sites"] == 2
    again = StubRunner({TEMPLATE: good_reply})
    draft(run, again)
    assert again.calls == []  # building the inventory changed no journal key
    assert all("sites.json" not in call.prompt for call in first.calls)


# -- the report and `ds2 status` (group 10) ---------------------------------------------------


def test_status_and_the_report_carry_sites_only_with_an_inventory(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path)
    code, payload = cli("status", str(run))
    assert code == 0 and "sites" not in payload
    built(run)
    code, payload = cli("status", str(run))
    assert code == 0
    assert (payload["sites"]["sites"], payload["sites"]["open"], payload["sites"]["cited"]) == (10, 8, 2)
    assert payload["sites"]["files"][0] == {"file": "conduit/user/views.py", "open": 6, "sites": 8}
    assert CliRunner().invoke(app, ["report", str(run)]).exit_code == 0
    report = (run / "PIPELINE_REPORT.md").read_text()
    assert "## Decision sites" in report and "- 8 open of 10 (2 cited, 0 not-a-rule)" in report
    assert "  - `conduit/user/views.py`: 6 open of 8" in report and "## Legacy evidence" not in report


def test_status_reports_an_unreadable_inventory(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path)
    sites_path(run).write_text("{half")
    code, payload = cli("status", str(run))
    assert code == 2 and "sites" not in payload and codes(payload) == ["E_CONFIG"]


# -- found by verification ---------------------------------------------------------------------


def test_status_exits_0_with_nothing_open_even_when_a_file_has_no_finder(tmp_path: Path) -> None:
    run = make_sites_run(
        tmp_path, {"a.rpgle": "IF X;\n", "c.py": "if a:\n    pass\n"}, rules=[rule("RULE-001", "c.py:1-2")]
    )
    built(run)
    code, payload = status(run)
    assert code == 0 and payload["open"] == 0 and codes(payload) == ["W_SITES_UNINVENTORIED"]


def test_a_withdrawn_site_selector_leaves_the_file_selector_in_force(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path)
    built(run)
    set_(run, "conduit/commands.py", "not-a-rule", "--note", "plumbing")
    set_(run, "conduit/commands.py:5:branch", "not-a-rule", "--note", "this one too")
    set_(run, "conduit/commands.py:5:branch", "open")  # withdraws only that selector
    payload = status(run)[1]
    assert payload["not-a-rule"] == 2 and "conduit/commands.py:5:branch" not in [
        s["id"] for s in payload["openSites"]
    ]


def test_a_same_size_edit_is_refused_when_the_run_recorded_a_commit(tmp_path: Path) -> None:
    import subprocess

    legacy = tmp_path / "legacy"
    (legacy / "conduit").mkdir(parents=True)
    (legacy / "conduit" / "commands.py").write_text(PLUMBING)

    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(legacy), *args], check=True, capture_output=True)

    git("init", "-q")
    git("-c", "user.name=t", "-c", "user.email=t@example.test", "add", ".")
    git("-c", "user.name=t", "-c", "user.email=t@example.test", "commit", "-q", "-m", "legacy")
    run = make_sites_run(tmp_path, {"conduit/commands.py": PLUMBING}, rules=[])
    state = json.loads((run / ".derive-spec" / "state.json").read_text())
    assert state["sourceSnapshot"]["commit"] and state["sourceSnapshot"]["dirty"] is False
    assert built(run)["sites"] == 2
    # the same size, a different line: the path-and-size fingerprint cannot see it
    (legacy / "conduit" / "commands.py").write_text(PLUMBING.replace("if fix:", "if xif:"))
    code, payload = cli("sites", "build", str(run))
    assert code == 2 and codes(payload) == ["E_SITES_SOURCE_CHANGED"]
