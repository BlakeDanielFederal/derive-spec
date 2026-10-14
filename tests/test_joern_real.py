"""@joern_real: run the whole pipeline (no data flow) on ncr-dev and check the known links appear.

ncr-dev is the real target source: Spring 4.1.6 WAR, XML wiring, Thymeleaf, batch XML jobs, PL/SQL.
The test is skipped when the repo is absent; it records timings, memory is left to the harness.
"""

import json
import subprocess
from pathlib import Path

import pytest

NCR = Path.home() / "programs" / "ncr-dev"

pytestmark = pytest.mark.joern_real


@pytest.fixture(scope="module")
def ran(tmp_path_factory):
    if not (NCR / "pom.xml").exists():
        pytest.skip("ncr-dev not present")
    ws = tmp_path_factory.mktemp("ncr-ws")
    proc = subprocess.run(
        ["uv", "run", "derive-spec", "graph", str(NCR), "--root", str(ws), "--no-flows", "--json"],
        capture_output=True,
        text=True,
        timeout=3600,
        cwd=Path(__file__).parents[1],
    )
    assert proc.returncode == 0, proc.stderr[-3000:] + proc.stdout[-1000:]
    data = json.loads(proc.stdout)
    return ws, data


def test_graph_completes_with_stats(ran):
    _, data = ran
    assert data["stats"]["symbols"] > 2000
    assert data["stats"]["entrypoints"] > 100
    print("\nncr-dev:", json.dumps(data["stats"], indent=2))


def test_known_cross_layer_links(ran):
    ws, _ = ran
    from derive_spec.index import Index

    idx = Index.load(ws / ".derive-spec" / "index" / "index.json")
    kinds = {e.kind for e in idx.edges}
    # ncr-dev's spring-security.xml only pins the login URL; authorization comes from @PreAuthorize.
    rules = [s for s in idx.symbols if s.kind == "intercept_url"]
    assert len(rules) >= 3
    eps = [e for e in idx.entrypoints if e.kind == "http"]
    assert sum(1 for e in eps if e.attrs.get("roles")) > 600  # @PreAuthorize extracted at scale
    assert "invokes_procedure" in kinds  # createNamedStoredProcedureQuery → PL/SQL
    assert "runs_step" in kinds  # batch XML chunk refs → tasklets/processors
    assert "renders_view" in kinds  # controller return "x" → Thymeleaf view
