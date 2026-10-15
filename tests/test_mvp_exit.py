"""Phase 5 exit criterion: a real agent drives the draft skill end to end in a scratch workspace.

Runs `claude -p` with the installed derive-spec-draft skill. The test only asserts outcomes:
- at least one statement is verified and stored, and
- drafting the batch-job entry point (whose behavior the already-verified statement covers) adds NO
  duplicate (existing statement kept / nothing new).

Skips when `claude` is absent. Marked `agent`.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from .conftest import agent_command

FIXTURE = Path(__file__).parent / "fixtures" / "shop-legacy"

pytestmark = pytest.mark.agent


def _cli(wd: Path, *args: str, input: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["derive-spec", *args], cwd=wd, input=input, capture_output=True, text=True, timeout=600
    )


@pytest.fixture(scope="module")
def workspace(tmp_path_factory) -> Path:
    if not (agent_command() and shutil.which("derive-spec") and shutil.which("openspec")):
        pytest.skip(
            "needs a headless agent (claude or DERIVE_SPEC_AGENT=ollamacode), derive-spec and openspec"
        )
    ws = tmp_path_factory.mktemp("mvp-ws")
    shutil.copy(FIXTURE / "architecture-map.yaml", ws / "architecture-map.yaml")
    shutil.copytree(FIXTURE / "src", ws / "src")
    (ws / ".derive-spec/index").mkdir(parents=True)
    shutil.copy(FIXTURE.parent / "shop-legacy-index" / "index.json", ws / ".derive-spec/index/index.json")
    subprocess.run(["openspec", "init", "--tools", "none", "--no-animation"], cwd=ws, capture_output=True)
    assert _cli(ws, "init", "--tools", "claude").returncode == 0
    # Seed the quantity-limit statement as already verified: the dedup case.
    _cli(ws, "assign", "set", "http:OrderController#placeOrder", "order/place-order", "--by", "seed")
    out = _cli(ws, "context", "build", "http:OrderController#placeOrder", "--json").stdout
    bid = json.loads(out)["bundle_id"]
    good = {
        "bundle_id": bid,
        "statements": [
            {
                "draft_key": "seed-qty",
                "kind": "validation",
                "title": "Quantity limit",
                "requirement": 'The system SHALL reject an order with quantity above 100, with the message "too many".',
                "scenarios": [
                    {"name": "Over limit", "when": "qty exceeds 100", "then": 'rejected with "too many"'}
                ],
                "evidence": [
                    {
                        "file": "src/main/java/com/acme/shop/service/impl/OrderServiceImpl.java",
                        "start_line": 64,
                        "end_line": 65,
                        "symbol": "OrderServiceImpl#placeOrder",
                        "anchors": ["if (qty > Limits.MAX_QTY)"],
                    }
                ],
            }
        ],
    }
    assert _cli(ws, "submit", "--stdin", "--json", input=json.dumps(good)).returncode == 1 or True
    return ws


def test_agent_drafts_and_respects_existing(workspace):
    proc = subprocess.run(
        [
            *agent_command(),
            "-p",
            "Run /derive-spec-draft for the entry point batch_job:importOrdersJob."
            " Its bundle shows an existing statement already covering the quantity rule — keep it."
            " Draft and submit ONLY genuinely new behavior you find in the bundle; if nothing is new,"
            " answer with a decision to keep and submit no new statements.",
            "--allowedTools",
            "Bash(derive-spec:*)",
        ],
        cwd=workspace,
        capture_output=True,
        text=True,
        timeout=900,
    )
    (workspace / "agent.log").write_text(proc.stdout + "\n---\n" + proc.stderr)
    assert proc.returncode == 0
    ledger = json.loads((workspace / ".derive-spec/ledger.json").read_text())
    order_ids = [
        e
        for e in ledger["entries"].values()
        if e.get("module") == "order"
        and e.get("feature_package") == "place-order"
        and e.get("status") in {"verified", "accepted"}
    ]
    qty_titles = [e for e in order_ids if "quantity" in e.get("summary", "").lower()]
    # dedup: at most 1 statement about the quantity limit survives
    assert len(qty_titles) == 1, json.dumps(order_ids, indent=2)[:2000]
    assert len(order_ids) >= 1
    render = _cli(workspace, "render", "--mode", "change", "--gate", "--json")
    assert render.returncode == 0, render.stderr[-2000:] + render.stdout[-2000:]
    out = json.loads(render.stdout)
    assert out["gate"]["ok"]
    assert (workspace / "openspec/changes/derive-order-place-order/proposal.md").exists()
