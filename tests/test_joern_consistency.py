"""@joern: regenerate fixture exports with real Joern and compare them to the checked-in index."""

from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "shop-legacy"

pytestmark = pytest.mark.joern


@pytest.fixture(scope="module")
def joern_home():
    from derive_spec.doctor import locate_joern

    joern = locate_joern()
    if joern is None:
        pytest.skip("Joern not installed")
    return joern.parent if joern.parent.name == "joern-cli" else joern.parent / "joern-cli"


@pytest.fixture(scope="module")
def regenerated(tmp_path_factory, joern_home):
    import json

    from derive_spec.extract import run_all
    from derive_spec.index import Index, joern_java, joern_js
    from derive_spec.index.link import link
    from derive_spec.joern import classpath, runner

    out = tmp_path_factory.mktemp("joern-regen")
    stats = runner.Stats(joern_version=runner.joern_version(joern_home))
    cp = classpath.build(FIXTURE)
    runner.parse_java(
        joern_home,
        FIXTURE,
        out / "java.cpg.bin",
        stats,
        jars=cp.jars or None,
        exclude_regex=r".*(/src/test/|/target/|/node_modules/|/src/main/angular/).*",
        log=None,
    )
    runner.export(
        joern_home,
        ROOT / "src/derive_spec/joern/scripts/export_all.sc",
        out / "java.cpg.bin",
        out / "java.raw.json",
        stats,
        flows=True,
        log=None,
    )
    runner.parse_js(
        joern_home,
        FIXTURE,
        out / "js.cpg.bin",
        stats,
        exclude_regex=r".*(node_modules|/target/|\.min\.js).*",
        log=None,
    )
    runner.export(
        joern_home,
        ROOT / "src/derive_spec/joern/scripts/export_all.sc",
        out / "js.cpg.bin",
        out / "js.raw.json",
        stats,
        flows=False,
        log=None,
    )
    idx = Index()
    idx.add(joern_java.normalize(json.loads((out / "java.raw.json").read_text()), FIXTURE))
    idx.add(joern_js.normalize(json.loads((out / "js.raw.json").read_text()), FIXTURE))
    idx.add(run_all(FIXTURE))
    return link(idx, FIXTURE)


def test_symbols_match_checked_in_index(regenerated, fixture_index):
    assert {s.id for s in regenerated.symbols} == {s.id for s in fixture_index.symbols}


def test_entrypoints_match(regenerated, fixture_index):
    assert {e.id for e in regenerated.entrypoints} == {e.id for e in fixture_index.entrypoints}


def test_edges_match(regenerated, fixture_index):
    def triples(idx):
        return {(e.kind, e.src, e.dst) for e in idx.edges}

    assert triples(regenerated) == triples(fixture_index)
