"""Tree-sitter grammars for the decision-site inventory: the registry, loading and
degrading (site-parsers)."""

from __future__ import annotations

import importlib
import json
import sys
import types
from pathlib import Path

import pytest
from test_sites import built, cli, codes, make_sites_run, site_ids

import derive_spec_v2.sites
from derive_spec_v2.models.sites import load_sites, sites_path
from derive_spec_v2.sites import grammars
from derive_spec_v2.sites import parsers as parsers_module
from derive_spec_v2.sites.grammars import (
    BY_LANGUAGE,
    CORE,
    GRAMMARS,
    MISSING,
    ON_DEMAND,
    UNUSABLE,
    Unavailable,
    grammar_of,
)
from derive_spec_v2.sites.syntax import Parsed, is_rails_routes, syntax_sites

CORE_LANGUAGES = ("java", "csharp", "go", "javascript", "typescript", "tsx", "ruby")


@pytest.fixture(autouse=True)
def _fresh_cache():  # noqa: ANN202
    grammars.forget()
    yield
    grammars.forget()


@pytest.mark.parametrize("language", CORE_LANGUAGES)
def test_every_core_grammar_ships_and_parses(language: str) -> None:
    import tree_sitter

    loaded = grammars.load(language)
    assert isinstance(loaded, tree_sitter.Language), loaded
    tree = grammars.parser_for(language).parse(b"x")
    assert tree.root_node is not None
    assert BY_LANGUAGE[language].source == CORE and grammars.version(BY_LANGUAGE[language])


def test_the_registry_is_core_plus_three_pinned_on_demand_languages() -> None:
    assert {g.language for g in GRAMMARS if g.source == CORE} == set(CORE_LANGUAGES)
    on_demand = {g.language: g for g in GRAMMARS if g.source == ON_DEMAND}
    assert set(on_demand) == {"c", "cpp", "kotlin"}
    assert all(g.pin for g in on_demand.values())
    assert all(g.pin is None for g in GRAMMARS if g.source == CORE)
    assert grammar_of("app/models/order.rb").language == "ruby"
    assert grammar_of("ui/App.tsx").language == "tsx" and grammar_of("billing/calc.H").language == "c"
    assert grammar_of("legacy/PAY.cbl") is None and grammar_of("conduit/app.py") is None


def test_a_missing_on_demand_grammar_is_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    real = importlib.import_module

    def fake(name: str, *args, **kwargs):  # noqa: ANN002, ANN003, ANN202
        if name == "tree_sitter_kotlin":
            raise ModuleNotFoundError("No module named 'tree_sitter_kotlin'")
        return real(name, *args, **kwargs)

    monkeypatch.setattr(grammars.importlib, "import_module", fake)
    loaded = grammars.load("kotlin")
    assert isinstance(loaded, Unavailable) and loaded.reason == MISSING


def test_a_grammar_that_will_not_load_is_unusable(monkeypatch: pytest.MonkeyPatch) -> None:
    def bad() -> int:
        raise ValueError("Incompatible Language version 16. Must be between 13 and 15")

    monkeypatch.setitem(sys.modules, "tree_sitter_c", types.SimpleNamespace(language=bad))
    loaded = grammars.load("c")
    assert isinstance(loaded, Unavailable) and loaded.reason == UNUSABLE
    assert "Incompatible Language version" in loaded.detail


# -- the tree-sitter finder (decision-site-inventory) ----------------------------------------

FIXTURES = Path(__file__).parent / "fixtures" / "sites"
B, R, T = "branch", "raise", "route"
CORE_FIXTURES = {
    # @RestController (1) is no route; the comment (8), the string (9) and the for-each (16) are no sites
    "Orders.java": [(3, T), (6, T), (10, B), (11, R), (12, B), (15, B), (18, B), (19, B), (21, B), (22, B)],
    # foreach (9) is no site; MapGet("health") (19) has no path-shaped string
    "Orders.cs": [(3, T), (6, B), (7, R), (10, B), (11, B), (11, B), (12, B), (12, R), (18, T)],
    # cache.Get (6), errors.New (14), the range loop (16) and fmt.Errorf (25) are no sites
    "orders.go": [(4, T), (5, T), (11, B), (12, R), (13, B), (19, B), (22, B), (23, B)],
    # cache.get (4) is no route; router.route("/orders") (5) is one; for-of (15) is no site
    "orders.js": [(3, T), (5, T), (7, B), (8, R), (10, B), (12, B), (13, B), (16, B)],
    "orders.ts": [(3, T), (5, B), (6, R)],  # @Controller and @Cacheable are no routes
    "App.tsx": [(2, B), (5, B)],
    # gateway.raise (17) is no raise; a bare raise (26) is
    "order.rb": [
        (4, B),
        (5, B),
        (5, R),
        (6, B),
        (8, B),
        (11, B),
        (14, B),
        (15, R),
        (18, B),
        (20, B),
        (26, R),
    ],
    # member/namespace (6, 10) are containers, not routes
    "config/routes.rb": [(2, T), (3, T), (4, T), (5, T), (7, T), (11, T), (13, T), (14, T)],
    "config/routes/billing.rb": [(1, T)],
    "spec/requests/orders_spec.rb": [],  # a request spec's get "orders/1" is no route
    "sinatra.rb": [(1, T), (2, B)],  # get "about" outside a routes file needs a leading slash
}
ON_DEMAND_FIXTURES = {
    "calc.c": [(3, B), (4, R), (6, B), (8, B), (9, B), (11, B)],
    "calc.cpp": [(2, B), (3, R), (6, B), (6, R)],  # the range for (5) is no site
    "Calc.kt": [(3, B), (4, R), (6, B), (8, B), (9, B), (12, B)],  # the for-in (11) is no site
}


def _parse(rel: str) -> Parsed:
    grammar = grammar_of(rel)
    assert grammar is not None
    return syntax_sites(rel, (FIXTURES / rel).read_text(encoding="utf-8"), grammar.language)


@pytest.mark.parametrize(("rel", "expected"), sorted(CORE_FIXTURES.items()))
def test_core_languages_find_branches_raises_and_routes(rel: str, expected: list) -> None:
    parsed = _parse(rel)
    assert parsed.found == expected and parsed.unparsed == []


@pytest.mark.parametrize(("rel", "expected"), sorted(ON_DEMAND_FIXTURES.items()))
def test_on_demand_languages_find_branches_and_raises(rel: str, expected: list) -> None:
    grammar = grammar_of(rel)
    assert grammar is not None
    loaded = grammars.load(grammar.language)
    if isinstance(loaded, Unavailable):
        pytest.skip(f"{grammar.package}=={grammar.pin} is not installed here ({loaded.reason})")
    assert _parse(rel).found == expected


@pytest.mark.parametrize(
    ("rel", "expected"),
    [
        ("config/routes.rb", True),
        ("config/routes/billing.rb", True),
        ("engines/billing/config/routes.rb", True),
        ("config/routes/admin/users.rb", True),
        ("config/routes.yml", False),
        ("app/config/routes_helper.rb", False),
        ("spec/requests/orders_spec.rb", False),
    ],
)
def test_rails_routes_files(rel: str, expected: bool) -> None:
    assert is_rails_routes(rel) is expected


def test_one_bad_region_keeps_the_tree() -> None:
    body = "class A {\n" + "".join(
        f"  int f{i}() {{ if (x) {{ return {i}; }} return 0; }}\n" for i in range(10)
    )
    parsed = syntax_sites("A.java", body + "  int bad() { int y = = ; }\n}\n", "java")
    assert parsed.unparsed == [(12, 12)] and not parsed.fell_back
    assert [kind for _line, kind in parsed.found] == [B] * 10


def test_a_mostly_unreadable_file_falls_back() -> None:
    parsed = syntax_sites("c.rb", "def f\n  if x\n    y\n  end\nend\n" + ")))\n" * 8, "ruby")
    assert parsed.unparsed == [(6, 13)] and parsed.lines == 13 and parsed.fell_back


# -- the build: which finder reads a file (decision-site-inventory) ---------------------------

ORDER_RB = (FIXTURES / "order.rb").read_text(encoding="utf-8")
JAVA = (FIXTURES / "Orders.java").read_text(encoding="utf-8")
CALC_C = (FIXTURES / "calc.c").read_text(encoding="utf-8")


def big_java() -> str:
    """A 400-line Java file whose only unreadable lines are 212-215."""
    lines = ["class Big {"]
    lines += [f"  int f{i}() {{ if (x) {{ return {i}; }} return 0; }}" for i in range(2, 211)]
    lines += ["  void bad() {"] + ["    int y = = ;"] * 4 + ["  }"]
    lines += [f"  int g{i}() {{ return {i}; }}" for i in range(217, 400)] + ["}"]
    assert len(lines) == 400
    return "\n".join(lines) + "\n"


def finders_of(run: Path, file: str) -> set[str]:
    inventory = load_sites(run)
    assert inventory is not None
    return {site.finder for site in inventory.sites if site.file == file}


def unavailable(monkeypatch: pytest.MonkeyPatch, **reasons: str) -> None:
    """Make the build see these languages' grammars as missing or unusable."""
    real = derive_spec_v2.sites.load

    def fake(language: str):  # noqa: ANN202
        if language in reasons:
            return Unavailable(reasons[language], "simulated")
        return real(language)

    monkeypatch.setattr(derive_spec_v2.sites, "load", fake)


def test_a_ruby_file_is_inventoried_by_the_parser(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path, {"app/models/order.rb": ORDER_RB}, rules=[])
    payload = built(run)
    assert payload["uninventoried"] == [] and codes(payload) == []
    assert finders_of(run, "app/models/order.rb") == {"tree-sitter"}
    assert "app/models/order.rb:5:raise" in site_ids(run)


def test_a_partly_parsed_file_keeps_its_tree_and_names_the_lines(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path, {"Big.java": big_java()}, rules=[])
    payload = built(run)
    assert codes(payload) == ["W_SITES_PARSE_PARTIAL"]
    (finding,) = payload["findings"]
    assert "Big.java:212-215" in finding["element"] and "fell back" not in finding["element"]
    assert finders_of(run, "Big.java") == {"tree-sitter"}


def test_a_mostly_unreadable_file_falls_back_to_patterns_or_nothing(tmp_path: Path) -> None:
    junk = "\n".join(["class B {"] + ["  @@@ ### ;;;"] * 8 + ["  if (x) { }", "}"]) + "\n"
    ruby = "def f\n  if x\n    y\n  end\nend\n" + ")))\n" * 8
    run = make_sites_run(tmp_path, {"B.java": junk, "c.rb": ruby}, rules=[])
    payload = built(run)
    inventory = load_sites(run)
    assert inventory is not None and inventory.uninventoried == ["c.rb"]
    assert finders_of(run, "B.java") == {"pattern"}
    partial = next(f for f in payload["findings"] if f["code"] == "W_SITES_PARSE_PARTIAL")
    assert "B.java:2-10 (fell back" in partial["element"] and "c.rb:6-13 (fell back" in partial["element"]


def test_without_the_c_grammar_c_files_are_uninventoried_and_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    unavailable(monkeypatch, c=MISSING)
    run = make_sites_run(tmp_path, {"billing/calc.c": CALC_C}, rules=[])
    payload = built(run)
    assert payload["uninventoried"] == ["billing/calc.c"]
    missing = next(f for f in payload["findings"] if f["code"] == "W_SITES_PARSER_MISSING")
    assert "c (1 file(s))" in missing["element"] and "ds2 sites parsers install" in missing["message"]


def test_a_grammar_that_will_not_load_falls_back_to_the_line_patterns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    unavailable(monkeypatch, java=UNUSABLE)
    run = make_sites_run(tmp_path, {"Orders.java": JAVA}, rules=[])
    payload = built(run)
    assert codes(payload) == ["W_SITES_PARSER_UNUSABLE"]
    assert finders_of(run, "Orders.java") == {"pattern"}
    inventory = load_sites(run)
    assert inventory is not None and inventory.parsers is not None
    assert inventory.parsers["java"].finder == "pattern"


def test_cobol_and_python_keep_their_finders(tmp_path: Path) -> None:
    cobol = "000100 IDENTIFICATION DIVISION.\n000200     IF WS-TOTAL > WS-LIMIT\n"
    run = make_sites_run(tmp_path, {"PAY.cbl": cobol, "app.py": "if x:\n    raise Y\n"}, rules=[])
    built(run)
    assert finders_of(run, "PAY.cbl") == {"pattern"} and finders_of(run, "app.py") == {"ast"}
    assert site_ids(run, "PAY.cbl") == ["PAY.cbl:2:branch"]


# -- the inventory records its parsers --------------------------------------------------------


def test_the_inventory_records_each_languages_finder_and_grammar(tmp_path: Path) -> None:
    files = {
        "Orders.java": JAVA,
        "app/models/order.rb": ORDER_RB,
        "PAY.cbl": "000100     IF A\n",
        "a.py": "x = 1\n",
    }
    run = make_sites_run(tmp_path, files, rules=[])
    payload = built(run)
    java = grammars.BY_LANGUAGE["java"]
    assert payload["parsers"] == {
        "cobol": {"finder": "pattern", "package": None, "version": None},
        "java": {"finder": "tree-sitter", "package": "tree-sitter-java", "version": grammars.version(java)},
        "python": {"finder": "ast", "package": None, "version": None},
        "ruby": {
            "finder": "tree-sitter",
            "package": "tree-sitter-ruby",
            "version": grammars.version(grammars.BY_LANGUAGE["ruby"]),
        },
    }
    first = json.loads(sites_path(run).read_text())
    second_payload = built(run)
    second = json.loads(sites_path(run).read_text())
    assert {**first, "at": ""} == {**second, "at": ""}
    assert "W_SITES_FINDER_CHANGED" not in codes(second_payload)


def test_an_inventory_from_before_the_record_loads_and_warns_per_language(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path, {"Orders.java": JAVA, "a.py": "if x:\n    pass\n"}, rules=[])
    old = {"runId": "run-sites", "files": 2, "byFinder": {"pattern": 3}, "sites": []}
    sites_path(run).write_text(json.dumps(old), encoding="utf-8")
    loaded = load_sites(run)
    assert loaded is not None and loaded.parsers is None
    code, payload = cli("sites", "build", str(run))
    assert code == 1
    changed = next(f for f in payload["findings"] if f["code"] == "W_SITES_FINDER_CHANGED")
    assert "java: unknown -> tree-sitter (tree-sitter-java" in changed["element"]
    assert "python: unknown -> ast" in changed["element"]


def test_an_upgrade_from_patterns_to_the_parser_warns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = make_sites_run(tmp_path, {"Orders.java": JAVA}, rules=[])
    with monkeypatch.context() as patched:
        unavailable(patched, java=UNUSABLE)
        built(run)
    payload = built(run)
    (changed,) = [f for f in payload["findings"] if f["code"] == "W_SITES_FINDER_CHANGED"]
    assert changed["element"].startswith("java: pattern -> tree-sitter (tree-sitter-java ")


def test_status_shows_the_tree_sitter_finder_beside_the_others(tmp_path: Path) -> None:
    files = {"Orders.java": JAVA, "a.py": "if x:\n    db.session.add(y)\n", "PAY.cbl": "000100     IF A\n"}
    run = make_sites_run(tmp_path, files, rules=[])
    config = tmp_path / "derive-spec.yaml"
    config.write_text(
        "sites:\n  patterns:\n    - kind: write\n      glob: '**/*.py'\n"
        "      regex: 'db\\.session\\.add\\('\n",
        encoding="utf-8",
    )
    built(run, "--config", str(config))
    code, payload = cli("sites", "status", str(run), "--all")
    assert code == 1
    assert payload["byFinder"] == {"ast": 1, "config": 1, "pattern": 1, "tree-sitter": 10}
    assert {site["finder"] for site in payload["openSites"]} == {"ast", "config", "pattern", "tree-sitter"}
    _code, status = cli("status", str(run))
    assert status["sites"]["byFinder"]["tree-sitter"] == 10


# -- ds2 sites parsers / parsers install (site-parsers) ---------------------------------------


def not_installed(monkeypatch: pytest.MonkeyPatch, *languages: str) -> None:
    """These on-demand grammars read as not installed (no distribution, import fails)."""
    real_version, real_load = grammars.version, grammars.load

    def version(grammar):  # noqa: ANN001, ANN202
        return None if grammar.language in languages else real_version(grammar)

    def load(language: str):  # noqa: ANN202
        return Unavailable(MISSING, "No module") if language in languages else real_load(language)

    monkeypatch.setattr(grammars, "version", version)
    monkeypatch.setattr(grammars, "load", load)


MIXED = {
    **{f"src/A{i}.java": "class A {}\n" for i in range(3)},
    **{f"src/K{i}.kt": "fun f() {}\n" for i in range(2)},
    "PAY.cbl": "000100     IF A\n",
    "app.py": "x = 1\n",
    "OLD.rpgle": "x\n",
}


def test_parsers_lists_each_mined_language(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    not_installed(monkeypatch, "kotlin")
    run = make_sites_run(tmp_path, MIXED, rules=[])
    before = sorted(p.relative_to(run) for p in run.rglob("*"))
    code, payload = cli("sites", "parsers", str(run))
    assert code == 1 and codes(payload) == ["W_SITES_PARSER_MISSING"]
    rows = {row["language"]: row for row in payload["languages"]}
    assert set(rows) == {"cobol", "java", "kotlin", "python"}
    assert (rows["java"]["finder"], rows["java"]["source"], rows["java"]["installed"]) == (
        "tree-sitter",
        "core",
        True,
    )
    assert rows["kotlin"]["files"] == 2 and rows["kotlin"]["source"] == "on-demand"
    assert (rows["kotlin"]["installed"], rows["kotlin"]["finder"], rows["kotlin"]["pin"]) == (
        False,
        None,
        "1.1.0",
    )
    assert rows["cobol"]["finder"] == "pattern" and rows["cobol"]["package"] is None
    assert rows["python"]["finder"] == "ast"
    assert payload["noParser"] == [{"suffix": ".rpgle", "files": 1}]
    assert payload["interpreter"] == sys.executable
    assert "kotlin (2 file(s), tree-sitter-kotlin==1.1.0)" in payload["findings"][0]["element"]
    assert sorted(p.relative_to(run) for p in run.rglob("*")) == before  # writes nothing
    assert cli("sites", "parsers", "list", str(run))[1]["languages"] == payload["languages"]


def test_parsers_exits_0_with_nothing_missing(tmp_path: Path) -> None:
    run = make_sites_run(tmp_path, {"A.java": "class A {}\n", "app.py": "x = 1\n"}, rules=[])
    code, payload = cli("sites", "parsers", str(run))
    assert code == 0 and payload["findings"] == []


def test_install_adds_only_the_missing_pinned_grammar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    not_installed(monkeypatch, "kotlin")
    calls: list[list[str]] = []

    def installer(argv: list[str]) -> tuple[int, str]:
        calls.append(argv)
        monkeypatch.setattr(grammars, "version", lambda grammar: "1.1.0")
        monkeypatch.setattr(grammars, "load", lambda language: object())
        return 0, "Installed 1 package"

    monkeypatch.setattr(parsers_module, "run_installer", installer)
    monkeypatch.setattr(parsers_module.shutil, "which", lambda name: "/usr/bin/uv" if name == "uv" else None)
    run = make_sites_run(tmp_path, MIXED, rules=[])
    code, payload = cli("sites", "parsers", "install", str(run))
    assert code == 0 and payload["findings"] == [] and payload["failed"] == []
    assert payload["installed"] == [
        {"language": "kotlin", "package": "tree-sitter-kotlin", "version": "1.1.0"}
    ]
    assert calls == [
        [
            "/usr/bin/uv",
            "pip",
            "install",
            "--python",
            sys.executable,
            "--no-deps",
            "tree-sitter-kotlin==1.1.0",
        ]
    ]


def test_install_without_uv_uses_this_interpreters_pip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(parsers_module.shutil, "which", lambda name: None)
    assert parsers_module.installer_argv("tree-sitter-c==0.24.2") == [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--no-deps",
        "tree-sitter-c==0.24.2",
    ]


def test_install_with_nothing_missing_runs_no_installer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def installer(argv: list[str]) -> tuple[int, str]:
        raise AssertionError(f"no install expected: {argv}")

    monkeypatch.setattr(parsers_module, "run_installer", installer)
    run = make_sites_run(tmp_path, {"A.java": "class A {}\n", "OLD.rpgle": "x\n"}, rules=[])
    code, payload = cli("sites", "parsers", "install", str(run))
    assert code == 0 and payload["installed"] == [] and payload["failed"] == []


def test_a_failed_install_warns_and_the_build_still_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    not_installed(monkeypatch, "c")
    unavailable(monkeypatch, c=MISSING)
    monkeypatch.setattr(
        parsers_module,
        "run_installer",
        lambda argv: (1, "error: Failed to fetch: https://pypi.org/simple/\n"),
    )
    run = make_sites_run(tmp_path, {"billing/calc.c": CALC_C}, rules=[])
    code, payload = cli("sites", "parsers", "install", str(run))
    assert code == 1 and codes(payload) == ["W_SITES_PARSER_INSTALL_FAILED"]
    assert "tree-sitter-c==0.24.2" in payload["findings"][0]["element"]
    assert "Failed to fetch" in payload["findings"][0]["element"]
    build = built(run)
    assert build["uninventoried"] == ["billing/calc.c"] and sites_path(run).exists()


def test_an_installed_grammar_that_will_not_load_is_unusable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    not_installed(monkeypatch, "c")

    def installer(argv: list[str]) -> tuple[int, str]:
        monkeypatch.setattr(grammars, "version", lambda grammar: "0.24.2")
        monkeypatch.setattr(
            grammars, "load", lambda language: Unavailable(UNUSABLE, "Incompatible Language version")
        )
        return 0, ""

    monkeypatch.setattr(parsers_module, "run_installer", installer)
    run = make_sites_run(tmp_path, {"billing/calc.c": CALC_C}, rules=[])
    code, payload = cli("sites", "parsers", "install", str(run))
    assert code == 1 and codes(payload) == ["W_SITES_PARSER_UNUSABLE"]
    assert payload["failed"][0]["reason"] == "load"


@pytest.mark.parametrize("sub", [[], ["list"], ["install"]])
def test_parsers_take_the_run_directory_from_the_config(tmp_path: Path, sub: list[str]) -> None:
    run = make_sites_run(tmp_path, {"A.java": "class A {}\n"}, rules=[])
    config = tmp_path / "derive-spec.yaml"
    config.write_text(f"output_dir: {run}\n", encoding="utf-8")
    code, payload = cli("sites", "parsers", *sub, "--config", str(config))
    assert code == 0, payload


def test_an_unloadable_c_grammar_leaves_c_files_uninventoried(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    unavailable(monkeypatch, c=UNUSABLE)
    run = make_sites_run(tmp_path, {"billing/calc.c": CALC_C}, rules=[])
    payload = built(run)
    assert codes(payload) == ["W_SITES_UNINVENTORIED", "W_SITES_PARSER_UNUSABLE"]
    assert "c (1 file(s))" in payload["findings"][1]["element"]
    assert payload["uninventoried"] == ["billing/calc.c"] and sites_path(run).exists()
