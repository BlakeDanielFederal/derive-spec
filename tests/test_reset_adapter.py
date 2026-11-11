"""The generated PostgreSQL reset (add-database-reset-and-act-checks group 5): the
adapter itself, how ds2 installs and keeps it, and the harness running it.

A fake `psql` placed first on PATH records every call; for the harness tests it also
resets the local test app over HTTP, so a "truncate" really empties the app.
"""

from __future__ import annotations

import importlib.util
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

import pytest
from conftest import FakeOpenSpec
from test_acts_draft import TEMPLATE, draft, good_reply, make_acts_run, with_reset
from test_acts_harness import duplicate_act, evidence, run, title_act, workspace
from test_parity_prepare import cli, codes, harness_text, home, put_old_set, run_with_config

from derive_spec_v2.models.reset import ResetFile, write_reset
from derive_spec_v2.parity import GENERATED_FILENAME, edited_harness_files, install_reset
from derive_spec_v2.parity.templates import harness_files, reset_adapter

URL = "postgresql://parity:s3cret-pw@localhost:5433/conduit_legacy"
FAKE_PSQL = f"""#!{sys.executable}
import json, os, sys, urllib.request
entry = {{"argv": sys.argv[1:], "stdin": sys.stdin.read() if "-f" in sys.argv else None,
         "connect_timeout": os.environ.get("PGCONNECT_TIMEOUT")}}
with open(os.environ["FAKE_PSQL_LOG"], "a") as handle:
    handle.write(json.dumps(entry) + "\\n")
if os.environ.get("FAKE_PSQL_FAIL"):
    sys.stderr.write("psql: error: connection to " + sys.argv[1] + " failed\\nFATAL: database is locked\\n")
    sys.exit(2)
app = os.environ.get("FAKE_PSQL_APP")
if app and any("TRUNCATE" in arg for arg in sys.argv):
    urllib.request.urlopen(urllib.request.Request(app + "/__reset", data=b"", method="POST")).read()
"""


@pytest.fixture
def psql(tmp_path, monkeypatch):  # noqa: ANN001, ANN201
    """A fake psql first on PATH; returns a reader of its recorded calls."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    program = bin_dir / "psql"
    program.write_text(FAKE_PSQL)
    program.chmod(program.stat().st_mode | stat.S_IEXEC)
    log = tmp_path / "psql.jsonl"
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKE_PSQL_LOG", str(log))
    monkeypatch.setenv("DS2_PARITY_LEGACY_DB", URL)
    return lambda: [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def adapter(tmp_path: Path, tables: list[str], databases: dict[str, str]) -> Any:
    path = tmp_path / "generated_align.py"
    path.write_text(reset_adapter(tables, databases))
    spec = importlib.util.spec_from_file_location(f"generated_align_{abs(hash(path))}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SKELETON = (
    "-- seed\nINSERT INTO USER ( /* columns */ ) VALUES\n  ( /* DS2-PARITY: fill the seeded row */ );\n"
)
FILLED = "-- seed\nINSERT INTO users (id, username) VALUES (990001, 'seeded');\n"


# -- the adapter (5.1) -----------------------------------------------------------------------


def test_it_truncates_the_tables_in_the_declared_database(tmp_path, psql) -> None:  # noqa: ANN001
    adapter(tmp_path, ["users", "tags", "followers_assoc"], {"legacy": "conduit_legacy"}).align(
        "legacy", SKELETON
    )
    (call,) = psql()  # the skeleton seed is not applied
    assert call["argv"] == [
        URL,
        "-w",
        "-v",
        "ON_ERROR_STOP=1",
        "-q",
        "-c",
        "SET lock_timeout = '10s'; TRUNCATE TABLE users, tags, followers_assoc RESTART IDENTITY CASCADE;",
    ]


def test_a_filled_seed_is_applied_after_the_truncate(tmp_path, psql) -> None:  # noqa: ANN001
    adapter(tmp_path, ["users"], {"legacy": "conduit_legacy"}).align("legacy", FILLED)
    calls = psql()
    assert [c["argv"][5] for c in calls] == ["-c", "-f"] and calls[1]["stdin"] == FILLED


@pytest.mark.parametrize("seed", ["", "-- only comments\n\n", SKELETON])
def test_a_seed_with_nothing_real_is_skipped(tmp_path, psql, seed: str) -> None:  # noqa: ANN001
    adapter(tmp_path, ["users"], {"legacy": "conduit_legacy"}).align("legacy", seed)
    assert len(psql()) == 1


def refused(tmp_path, psql, side="legacy", databases=None) -> str:  # noqa: ANN001
    with pytest.raises(RuntimeError) as excinfo:
        adapter(tmp_path, ["users"], databases or {"legacy": "conduit_legacy"}).align(side, SKELETON)
    assert psql() == []  # nothing ran
    message = str(excinfo.value)
    assert "s3cret" not in message and URL not in message
    return message


def test_a_url_naming_another_database_is_refused(tmp_path, psql, monkeypatch) -> None:  # noqa: ANN001
    monkeypatch.setenv("DS2_PARITY_LEGACY_DB", URL.replace("conduit_legacy", "conduit_prod"))
    message = refused(tmp_path, psql)
    assert "'conduit_prod'" in message and "'conduit_legacy'" in message and "nothing was reset" in message


def test_an_unset_variable_is_refused(tmp_path, psql, monkeypatch) -> None:  # noqa: ANN001
    monkeypatch.delenv("DS2_PARITY_LEGACY_DB")
    assert "set DS2_PARITY_LEGACY_DB" in refused(tmp_path, psql)


def test_an_undeclared_side_is_refused(tmp_path, psql) -> None:  # noqa: ANN001
    assert "parity.modernDatabase" in refused(tmp_path, psql, side="modernized")


def test_a_url_that_is_not_postgresql_is_refused(tmp_path, psql, monkeypatch) -> None:  # noqa: ANN001
    monkeypatch.setenv("DS2_PARITY_LEGACY_DB", "mysql://u:s3cret@h/conduit_legacy")
    assert "postgresql://" in refused(tmp_path, psql)


def test_a_failing_psql_never_echoes_the_url(tmp_path, psql, monkeypatch) -> None:  # noqa: ANN001
    monkeypatch.setenv("FAKE_PSQL_FAIL", "1")
    with pytest.raises(RuntimeError) as excinfo:
        adapter(tmp_path, ["users"], {"legacy": "conduit_legacy"}).align("legacy", "")
    assert str(excinfo.value) == "psql failed: FATAL: database is locked"


def test_psql_missing_from_path_is_named(tmp_path, monkeypatch) -> None:  # noqa: ANN001
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    monkeypatch.setenv("DS2_PARITY_LEGACY_DB", URL)
    with pytest.raises(RuntimeError, match="psql is not on PATH"):
        adapter(tmp_path, ["users"], {"legacy": "conduit_legacy"}).align("legacy", "")


# -- installing and keeping it (5.2) ---------------------------------------------------------


def reset_file(*tables: str) -> ResetFile:
    return ResetFile(runId="r", tables=list(tables))


def test_install_writes_records_and_replaces_only_its_own_text(tmp_path: Path) -> None:
    parity = tmp_path / "parity"
    for rel, text in harness_files("http").items():  # the shipped set, align.py the stub
        (parity / rel).parent.mkdir(parents=True, exist_ok=True)
        (parity / rel).write_text(text)
    first = install_reset(parity, reset_file("users"), {"legacy": "conduit_legacy"})
    align = parity / "adapters" / "align.py"
    assert first.written == [align] and "TABLES = ['users']" in align.read_text()
    record = json.loads((parity / GENERATED_FILENAME).read_text())
    assert list(record) == ["adapters/align.py"]
    assert edited_harness_files(parity) == []  # a generated adapter is not an edit
    # a new declaration regenerates the untouched adapter
    second = install_reset(
        parity, reset_file("users"), {"legacy": "conduit_legacy", "modernized": "conduit_port"}
    )
    assert second.written == [align] and "'modernized': 'conduit_port'" in align.read_text()
    # unchanged inputs write nothing
    assert (
        install_reset(
            parity, reset_file("users"), {"legacy": "conduit_legacy", "modernized": "conduit_port"}
        ).written
        == []
    )
    # an edited adapter is the operator's
    align.write_text(align.read_text() + "\n# tuned by hand\n")
    edited = align.read_bytes()
    kept = install_reset(parity, reset_file("users", "tags"), {"legacy": "conduit_legacy"})
    assert kept.written == [] and kept.kept == [align] and align.read_bytes() == edited
    assert edited_harness_files(parity) == ["adapters/align.py"]


def test_a_hand_written_adapter_is_never_touched(tmp_path: Path) -> None:
    parity = tmp_path / "parity"
    (parity / "adapters").mkdir(parents=True)
    hand = parity / "adapters" / "align.py"
    hand.write_text("def align(side, seed_sql):\n    pass  # run 4's own reset\n")
    outcome = install_reset(parity, reset_file("users"), {"legacy": "conduit_legacy"})
    assert outcome.kept == [hand] and "run 4's own reset" in hand.read_text()
    assert not (parity / GENERATED_FILENAME).exists()


def test_no_tables_or_no_declaration_generates_nothing(tmp_path: Path) -> None:
    parity = tmp_path / "parity"
    assert install_reset(parity, None, {"legacy": "x"}).written == []
    assert install_reset(parity, reset_file(), {"legacy": "x"}).written == []
    undeclared = install_reset(parity, reset_file("users"), {})
    assert undeclared.written == [] and [f.code for f in undeclared.findings] == ["W_RESET_UNDECLARED"]


def test_drafting_generates_the_reset_for_a_declared_run(tmp_path: Path) -> None:
    run_dir = make_acts_run(tmp_path, 1)  # declares legacy_db
    outcome, _ = draft(run_dir, with_reset({TEMPLATE: good_reply}))
    align = run_dir / ".derive-spec" / "parity" / "adapters" / "align.py"
    assert align in outcome.written and "TABLES = ['users', 'user_follows']" in align.read_text()
    assert "DATABASES = {'legacy': 'legacy_db'}" in align.read_text()
    assert outcome.findings == []


def test_drafting_an_undeclared_run_warns_and_keeps_the_stub(tmp_path: Path) -> None:
    run_dir = make_acts_run(tmp_path, 1, declared=False)
    outcome, _ = draft(run_dir, with_reset({TEMPLATE: good_reply}))
    align = run_dir / ".derive-spec" / "parity" / "adapters" / "align.py"
    assert align.read_text() == harness_files("http")["adapters/align.py"]
    assert [f.code for f in outcome.findings] == ["W_RESET_UNDECLARED"]


def test_prepare_generates_and_the_harness_still_upgrades(tmp_path: Path) -> None:
    run_dir = run_with_config(tmp_path, "schema: spec-driven\n")
    put_old_set(home(run_dir))  # the previous release's untouched set
    write_reset(run_dir, reset_file("users"))
    code, payload = cli(run_dir, "--legacy-database", "conduit_legacy")
    assert code == 0, payload
    assert "TRUNCATE TABLE" in (home(run_dir) / "adapters" / "align.py").read_text()
    assert "--legacy-only" in harness_text(run_dir)  # the current harness was installed
    assert "W_PARITY_HARNESS_KEPT" not in codes(payload)
    code, payload = cli(run_dir)  # a later prepare over the generated adapter changes nothing
    assert code == 0 and str(home(run_dir) / "adapters" / "align.py") not in payload["written"]


def test_prepare_without_a_declaration_warns(tmp_path: Path) -> None:
    run_dir = run_with_config(tmp_path, "schema: spec-driven\n")
    write_reset(run_dir, reset_file("users"))
    code, payload = cli(run_dir)
    assert code == 1 and codes(payload) == ["W_RESET_UNDECLARED"]


def test_a_target_generates_its_own_and_handoff_carries_none(tmp_path: Path, fake: FakeOpenSpec) -> None:
    from test_acts_prepare import legacy_files
    from test_handoff import make_run, make_target

    from derive_spec_v2.handoff import run_handoff

    run_dir = make_run(tmp_path, failed=False)
    write_reset(run_dir, reset_file("users"))
    cli(run_dir, "--legacy-database", "run_db")
    run_home = run_dir / ".derive-spec" / "parity"
    assert "run_db" in (run_home / "adapters" / "align.py").read_text()
    (run_home / "adapters" / "read_db.py").write_text(
        "def read(side, seed_sql):\n    return {}\n"
    )  # an edited set
    legacy_files(tmp_path)
    target = make_target(tmp_path)
    run_handoff(run_dir, target)
    target_home = target / ".derive-spec" / "parity"
    assert "run_db" not in (target_home / "adapters" / "align.py").read_text()  # not the run's
    assert not (target_home / GENERATED_FILENAME).exists()
    code, payload = cli(target, "--legacy-database", "target_db")
    assert code in (0, 1), payload
    assert "DATABASES = {'legacy': 'target_db'}" in (target_home / "adapters" / "align.py").read_text()


# -- the harness running it (5.3) ------------------------------------------------------------


def generated_workspace(tmp_path: Path, acts: list[dict], databases: dict[str, str]) -> tuple[Path, Path]:
    home_dir, change = workspace(tmp_path, acts)
    (home_dir / "adapters" / "align.py").write_text(reset_adapter(["users", "article"], databases))
    return home_dir, change


def test_the_harness_resets_before_every_run_of_every_act(tmp_path, apps, psql, monkeypatch, capsys) -> None:  # noqa: ANN001
    monkeypatch.setenv("FAKE_PSQL_APP", apps.url("legacy"))
    home_dir, change = generated_workspace(
        tmp_path, [duplicate_act(), title_act()], {"legacy": "conduit_legacy"}
    )
    code, out, err = run(home_dir, [change, "--legacy-only"], monkeypatch, capsys)
    assert code == 0, err
    assert {k: e["result"] for k, e in evidence(out).items()} == {"RULE-018": "holds", "RULE-031": "holds"}
    truncates = [c for c in psql() if "TRUNCATE" in c["argv"][-1]]
    assert len(truncates) == 1 + 3  # RULE-018 runs once; RULE-031 runs its default and two cases


def test_a_mismatched_database_stops_the_harness_with_no_evidence(
    tmp_path, apps, psql, monkeypatch, capsys
) -> None:  # noqa: ANN001
    monkeypatch.setenv("DS2_PARITY_LEGACY_DB", URL.replace("conduit_legacy", "conduit_prod"))
    home_dir, change = generated_workspace(tmp_path, [duplicate_act()], {"legacy": "conduit_legacy"})
    code, out, err = run(home_dir, [change, "--legacy-only"], monkeypatch, capsys)
    assert code == 2 and out == "" and "nothing was reset" in err and "s3cret" not in err
    assert psql() == [] and not [r for r in apps.legacy.requests if r[1].startswith("/api/")]


def test_parity_mode_needs_the_port_declared(tmp_path, apps, psql, monkeypatch, capsys) -> None:  # noqa: ANN001
    monkeypatch.setenv("FAKE_PSQL_APP", apps.url("legacy"))
    home_dir, change = generated_workspace(tmp_path, [duplicate_act()], {"legacy": "conduit_legacy"})
    code, out, err = run(home_dir, [change], monkeypatch, capsys)
    assert code == 2 and out == "" and "parity.modernDatabase" in err
    assert not [r for r in apps.legacy.requests if r[1].startswith("/api/")]  # no act was performed


# -- verification fixes (2026-11-10) ---------------------------------------------------------


@pytest.mark.parametrize(
    "query", ["?dbname=conduit_prod", "?sslmode=require&DBNAME=x", "?service=prod", "?servicefile=/x"]
)
def test_a_query_that_could_redirect_the_connection_is_refused(tmp_path, psql, monkeypatch, query) -> None:  # noqa: ANN001
    monkeypatch.setenv("DS2_PARITY_LEGACY_DB", URL + query)
    message = refused(tmp_path, psql)
    assert "put the database name in the URL path only" in message


def test_a_harmless_query_is_allowed(tmp_path, psql, monkeypatch) -> None:  # noqa: ANN001
    monkeypatch.setenv("DS2_PARITY_LEGACY_DB", URL + "?sslmode=disable")
    adapter(tmp_path, ["users"], {"legacy": "conduit_legacy"}).align("legacy", "")
    (call,) = psql()
    assert call["argv"][1] == "-w" and call["connect_timeout"] == "10"


def test_a_timeout_never_shows_the_url(tmp_path, psql, monkeypatch) -> None:  # noqa: ANN001
    import subprocess

    module = adapter(tmp_path, ["users"], {"legacy": "conduit_legacy"})

    def hang(argv, **kwargs):  # noqa: ANN001, ANN003, ANN202
        raise subprocess.TimeoutExpired(argv, 120)

    monkeypatch.setattr(module.subprocess, "run", hang)
    with pytest.raises(RuntimeError) as excinfo:
        module.align("legacy", "")
    assert str(excinfo.value) == "psql did not finish within 120 s for the database in DS2_PARITY_LEGACY_DB"
    assert excinfo.value.__cause__ is None and excinfo.value.__context__ is not None
    assert "s3cret" not in repr(excinfo.value)


def test_psql_echoing_a_malformed_password_is_redacted(tmp_path) -> None:  # noqa: ANN001
    module = adapter(tmp_path, ["users"], {"legacy": "conduit_legacy"})
    url = "postgresql://parity:p%zzsecret@localhost/conduit_legacy"
    said = module._redact('invalid percent-encoded token: "p%zzsecret"; user parity:p%zzsecret', url)
    assert "zzsecret" not in said and "<redacted>" in said


def test_a_placeholder_shaped_table_name_stays_literal() -> None:
    text = reset_adapter(["__DS2_DATABASES__", "users"], {"legacy": "x"})
    assert "TABLES = ['__DS2_DATABASES__', 'users']" in text and "DATABASES = {'legacy': 'x'}" in text


def test_only_the_modern_side_declared_keeps_the_stub(tmp_path: Path) -> None:
    parity = tmp_path / "parity"
    outcome = install_reset(parity, reset_file("users"), {"modernized": "conduit_port"})
    assert outcome.written == [] and [f.code for f in outcome.findings] == ["W_RESET_UNDECLARED"]


def test_a_hand_written_adapter_is_not_nagged_about(tmp_path: Path) -> None:
    parity = tmp_path / "parity"
    (parity / "adapters").mkdir(parents=True)
    (parity / "adapters" / "align.py").write_text("def align(side, seed_sql):\n    pass\n")
    outcome = install_reset(parity, reset_file("users"), {})
    assert outcome.findings == [] and outcome.kept == [parity / "adapters" / "align.py"]


def test_install_rechecks_table_names(tmp_path: Path) -> None:
    run_dir = run_with_config(tmp_path, "schema: spec-driven\n")
    reset = ResetFile(runId="r", tables=["users", "users; DROP TABLE x; --"])
    write_reset(run_dir, reset)
    code, payload = cli(run_dir, "--legacy-database", "conduit_legacy")
    assert code == 1 and codes(payload) == ["W_RESET_TABLE_DROPPED"]
    text = (home(run_dir) / "adapters" / "align.py").read_text()
    assert "TABLES = ['users']" in text and "DROP" not in text


def test_an_older_generated_text_still_counts_as_ds2s(tmp_path: Path) -> None:
    parity = tmp_path / "parity"
    install_reset(parity, reset_file("users"), {"legacy": "a"})
    align = parity / "adapters" / "align.py"
    first = align.read_bytes()
    install_reset(parity, reset_file("users"), {"legacy": "b"})
    record = json.loads((parity / GENERATED_FILENAME).read_text())
    assert len(record["adapters/align.py"]) == 2
    align.write_bytes(first)  # e.g. a crash after the record was written, before the new file
    assert edited_harness_files(parity) == []
    again = install_reset(parity, reset_file("users"), {"legacy": "b"})
    assert again.written == [align] and "'legacy': 'b'" in align.read_text()


def test_a_stale_table_list_never_generates(tmp_path: Path) -> None:
    from conftest import StubRunner
    from test_acts_draft import RESET

    run_dir = make_acts_run(tmp_path, 1, declared=False)
    draft(run_dir, with_reset({TEMPLATE: good_reply}))  # tables stored, nothing generated (undeclared)
    align = run_dir / ".derive-spec" / "parity" / "adapters" / "align.py"
    stub = align.read_bytes()
    (run_dir / "openspec").mkdir()
    (run_dir / "openspec" / "config.yaml").write_text("parity:\n  legacyDatabase: legacy_db\n")
    catalog_path = run_dir / "analysis" / "rules_result.json"
    catalog = json.loads(catalog_path.read_text())
    catalog["dataObjects"].append(
        {"name": "Tag", "source": "app/models.py:1-2", "fields": [], "consumedBy": []}
    )
    catalog_path.write_text(json.dumps(catalog))  # a new reset call key
    outcome, _ = draft(run_dir, StubRunner({TEMPLATE: good_reply, RESET: lambda call: "no json"}))
    assert [f.code for f in outcome.findings] == ["W_RESET_MISSING"] and align.read_bytes() == stub


def test_an_unreadable_reset_file_does_not_crash_a_draft(tmp_path: Path) -> None:
    from conftest import StubRunner
    from test_acts_draft import RESET

    run_dir = make_acts_run(tmp_path, 1)
    (run_dir / "analysis" / "reset.json").write_text("{half")
    outcome, _ = draft(run_dir, StubRunner({TEMPLATE: good_reply, RESET: lambda call: "no json"}))
    assert [f.code for f in outcome.findings] == ["W_RESET_MISSING"]


def test_a_draft_drops_an_injection_shaped_name_from_the_generated_file(tmp_path: Path) -> None:
    from conftest import StubRunner
    from test_acts_draft import RESET

    run_dir = make_acts_run(tmp_path, 1)
    reply = {"tables": ["users", "users; DROP TABLE x"]}
    outcome, _ = draft(run_dir, StubRunner({TEMPLATE: good_reply, RESET: lambda call: reply}))
    assert [(f.code, f.element) for f in outcome.findings] == [
        ("W_RESET_TABLE_DROPPED", "users; DROP TABLE x")
    ]
    assert "DROP" not in (run_dir / ".derive-spec" / "parity" / "adapters" / "align.py").read_text()


def test_every_name_dropped_leaves_align_as_it_was(tmp_path: Path) -> None:
    from conftest import StubRunner
    from test_acts_draft import RESET

    run_dir = make_acts_run(tmp_path, 1)  # declared: only the empty list keeps it from generating
    outcome, _ = draft(
        run_dir, StubRunner({TEMPLATE: good_reply, RESET: lambda call: {"tables": ["nowhere"]}})
    )
    assert [f.code for f in outcome.findings] == ["W_RESET_TABLE_DROPPED", "W_RESET_MISSING"]
    align = run_dir / ".derive-spec" / "parity" / "adapters" / "align.py"
    assert align.read_text() == harness_files("http")["adapters/align.py"]


def test_a_later_declaration_regenerates_through_prepare(tmp_path: Path) -> None:
    run_dir = run_with_config(tmp_path, "schema: spec-driven\n")
    write_reset(run_dir, reset_file("users"))
    cli(run_dir, "--legacy-database", "conduit_legacy")
    code, payload = cli(run_dir, "--modern-database", "conduit_port")
    assert code == 0, payload
    assert "'modernized': 'conduit_port'" in (home(run_dir) / "adapters" / "align.py").read_text()


def test_acts_draft_keeps_an_edited_adapter(tmp_path: Path) -> None:
    run_dir = make_acts_run(tmp_path, 1)
    draft(run_dir, with_reset({TEMPLATE: good_reply}))
    align = run_dir / ".derive-spec" / "parity" / "adapters" / "align.py"
    align.write_text(align.read_text() + "\n# tuned\n")
    edited = align.read_bytes()
    draft(run_dir, with_reset({TEMPLATE: good_reply}))
    assert align.read_bytes() == edited


def test_a_generated_adapter_and_an_old_harness_upgrade_cleanly(tmp_path: Path) -> None:
    run_dir = run_with_config(tmp_path, "schema: spec-driven\n")
    write_reset(run_dir, reset_file("users"))
    cli(run_dir, "--legacy-database", "conduit_legacy")
    generated = (home(run_dir) / "adapters" / "align.py").read_bytes()
    put_old_set(home(run_dir))  # the previous release's harness (and its stubs) come back
    (home(run_dir) / "adapters" / "align.py").write_bytes(generated)  # beside the generated reset
    code, payload = cli(run_dir)
    assert code == 0 and "W_PARITY_HARNESS_KEPT" not in codes(payload)
    assert "--legacy-only" in harness_text(run_dir)
    assert (home(run_dir) / "adapters" / "align.py").read_bytes() == generated
