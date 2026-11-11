"""The reset's table list (add-database-reset-and-act-checks group 3): the model,
the call, the mechanical checks, and its place in `ds2 acts draft`."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import StubRunner
from pydantic import ValidationError
from test_acts_draft import (
    RATE_LIMITED,
    RESET,
    TEMPLATE,
    draft,
    good_reply,
    invoke,
    make_acts_run,
    with_reset,
)

from derive_spec_v2.acts import load_acts
from derive_spec_v2.acts.reset import check_tables, reset_call
from derive_spec_v2.budgets import Budgets
from derive_spec_v2.config import BudgetsConfig, Config
from derive_spec_v2.models.reset import ResetTables, load_reset, reset_path
from derive_spec_v2.models.rules import RuleCatalog


def codes(outcome) -> list[tuple[str, str | None]]:  # noqa: ANN001
    return [(f.code, f.element) for f in outcome.findings]


def legacy(tmp_path: Path) -> Path:
    root = tmp_path / "src"
    (root / "app").mkdir(parents=True)
    (root / "app" / "models.py").write_text(
        'class User(Model):\n    __tablename__ = "users"\n\nfollowers_assoc = db.Table("followers_assoc")\n'
        "class Tag(Model):\n    __tablename__ = 'tags'  # tagsx is not tags\n"
    )
    (root / "app" / "notmined.py").write_text('__tablename__ = "audit_log"\n')
    return root


def test_an_empty_reply_fails_for_the_missing_tables_field() -> None:
    with pytest.raises(ValidationError) as excinfo:
        ResetTables.model_validate({})
    assert excinfo.value.errors()[0]["loc"] == ("tables",)


def test_names_are_kept_only_as_identifiers_found_in_mined_files(tmp_path: Path) -> None:
    root = legacy(tmp_path)
    kept, dropped = check_tables(
        [
            "users",
            "followers_assoc",  # an association table, found as a string literal
            "public.tags",  # a schema prefix; the table part is what is searched for
            "users",  # a duplicate collapses
            "audit_log",  # only in a file the run did not mine
            "user",  # not a whole word anywhere ("users" does not count)
            "users; DROP TABLE x",
            "1users",
            "a" * 64,
        ],
        root,
        ["app/models.py"],
    )
    assert kept == ["users", "followers_assoc", "public.tags"]
    assert [(d.name, d.reason) for d in dropped] == [
        ("audit_log", "found in no mined file"),
        ("user", "found in no mined file"),
        ("users; DROP TABLE x", "not a plain table name"),
        ("1users", "not a plain table name"),
        ("a" * 64, "not a plain table name"),
    ]


def test_the_call_is_read_only_and_fences_the_data_objects(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 1)
    catalog = RuleCatalog.model_validate_json((run / "analysis" / "rules_result.json").read_text())
    call = reset_call(catalog, tmp_path / "legacy", Config())
    assert (call.template, call.phase, call.label, call.read_only) == (RESET, "acts", "acts:reset", True)
    assert call.inputs == {"dataObjects": ["User"], "engine": "postgresql"}
    assert "<<<CATALOG" in call.prompt and "- User (app/models.py:1-9)" in call.prompt
    assert "DATABASE ENGINE: postgresql" in call.prompt


def test_draft_stores_the_tables_and_a_second_draft_replays_both_kinds_of_call(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 13)
    stub = with_reset({TEMPLATE: good_reply})
    outcome, state = draft(run, stub)
    assert [c.template for c in stub.calls] == [TEMPLATE] * 3 + [RESET]
    reset = load_reset(run)
    assert reset is not None and reset.tables == ["users", "user_follows"] and reset.runId == "run-acts"
    assert reset.engine == "postgresql" and reset.dropped == []
    assert reset_path(run) in outcome.written and state.acts.counts["tables"] == 2
    before = reset_path(run).read_bytes()
    again = with_reset({TEMPLATE: good_reply})
    draft(run, again)
    assert again.calls == [] and reset_path(run).read_bytes() == before


def test_a_dropped_name_is_recorded_and_warned(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 1)
    stub = StubRunner({TEMPLATE: good_reply, RESET: lambda call: {"tables": ["users", "audit_log"]}})
    outcome, _ = draft(run, stub)
    reset = load_reset(run)
    assert reset is not None and reset.tables == ["users"]
    assert [d.name for d in reset.dropped] == ["audit_log"]
    assert codes(outcome) == [("W_RESET_TABLE_DROPPED", "audit_log")]


def test_every_name_dropped_is_missing(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 1)
    stub = StubRunner({TEMPLATE: good_reply, RESET: lambda call: {"tables": ["audit_log"]}})
    outcome, _ = draft(run, stub)
    assert [code for code, _ in codes(outcome)] == ["W_RESET_TABLE_DROPPED", "W_RESET_MISSING"]
    reset = load_reset(run)
    assert reset is not None and reset.tables == []


def test_an_exhausted_reset_call_is_missing_and_the_acts_are_stored(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 2)
    stub = StubRunner({TEMPLATE: good_reply, RESET: lambda call: "no json at all"})
    outcome, _ = draft(run, stub)
    assert codes(outcome) == [("W_RESET_MISSING", None)] and load_reset(run) is None
    stored = load_acts(run)
    assert stored is not None and len(stored.acts) == 2


def test_a_budget_spent_on_acts_leaves_the_reset_missing(tmp_path: Path) -> None:
    run = make_acts_run(tmp_path, 6)
    outcome, _ = draft(run, with_reset({TEMPLATE: good_reply}), budgets=Budgets(BudgetsConfig(max_calls=1)))
    assert codes(outcome) == [("W_RESET_MISSING", None)] and "budget" in outcome.findings[0].message


def test_an_outage_on_the_reset_call_stops_resumable_with_the_acts_written(
    tmp_path: Path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    run = make_acts_run(tmp_path, 2)
    stopped = invoke(
        monkeypatch, StubRunner({TEMPLATE: good_reply, RESET: lambda call: RATE_LIMITED}), str(run)
    )
    assert stopped.exit_code == 2, stopped.output
    payload = json.loads(stopped.output)
    assert payload["stopped"] == "runner unavailable" and payload["drafted"] == 2
    assert load_acts(run) is not None and load_reset(run) is None
    healthy = with_reset({TEMPLATE: good_reply})
    done = invoke(monkeypatch, healthy, str(run))
    assert done.exit_code == 0, done.output
    assert [c.template for c in healthy.calls] == [RESET]  # the act call replays
    assert load_reset(run) is not None

