from pathlib import Path

import pytest

from derive_spec.archmap import load as load_map
from derive_spec.index import Index

FIXTURE = Path(__file__).parent / "fixtures" / "shop-legacy"


@pytest.fixture(scope="session")
def fixture_index() -> Index:
    return Index.load(FIXTURE.parent / "shop-legacy-index" / "index.json")


@pytest.fixture(scope="session")
def source_root() -> Path:
    return FIXTURE


@pytest.fixture(scope="session")
def fixture_map():
    return load_map(FIXTURE / "architecture-map.yaml")


def evidence(file: str, start: int, end: int, symbol: str, anchors: list[str]) -> dict:
    return {"file": file, "start_line": start, "end_line": end, "symbol": symbol, "anchors": anchors}


def statement(
    *,
    id: str = "ORD-001",
    module: str = "order",
    fp: str = "place-order",
    kind: str = "validation",
    title: str = "Quantity limit",
    requirement: str = 'The system SHALL reject an order with quantity above 100, with the message "too many".',
    scenarios: list[dict] | None = None,
    evidence: list[dict],
) -> dict:
    return {
        "id": id,
        "module": module,
        "feature_package": fp,
        "kind": kind,
        "title": title,
        "requirement": requirement,
        "scenarios": scenarios
        or [
            {
                "name": "Quantity over limit",
                "when": "a customer places an order with a quantity above 100",
                "then": 'the system rejects the order with the message "too many"',
            }
        ],
        "evidence": evidence,
    }


def doc(
    *statements: dict,
    purpose: str = "Defines how an order is accepted or rejected when a customer places it.",
) -> dict:
    fps = {(s["module"], s["feature_package"]) for s in statements}
    return {
        "packages": [{"module": m, "feature_package": f, "purpose": purpose} for m, f in sorted(fps)],
        "statements": list(statements),
    }


@pytest.fixture()
def fixture_ws(tmp_path):
    """A workspace holding the checked-in index, the arch map, and the placeOrder assignment."""
    import shutil

    from derive_spec.workspace import Workspace

    ws = Workspace(tmp_path)
    ws.index_dir.mkdir(parents=True)
    shutil.copy(FIXTURE.parent / "shop-legacy-index" / "index.json", ws.index_dir / "index.json")
    shutil.copy(FIXTURE / "architecture-map.yaml", ws.arch_map)
    from derive_spec.assign import set_assignment

    set_assignment(ws, "http:OrderController#placeOrder", "order", "place-order", by="test")
    return ws


@pytest.fixture()
def fixture_source_copy(tmp_path_factory):
    import shutil

    dst = tmp_path_factory.mktemp("shop-src") / "shop"
    shutil.copytree(FIXTURE, dst, ignore=shutil.ignore_patterns("target"))
    return dst


PLACE_ORDER = "http:OrderController#placeOrder"
QTY_EVIDENCE = {
    "file": "src/main/java/com/acme/shop/service/impl/OrderServiceImpl.java",
    "start_line": 64,
    "end_line": 65,
    "symbol": "OrderServiceImpl#placeOrder",
    "anchors": ["if (qty > Limits.MAX_QTY)"],
}


def build_bundle(ws, source):
    from derive_spec.assign import load as load_assign
    from derive_spec.config import load as load_config
    from derive_spec.context import build, save_bundle
    from derive_spec.index import Index
    from derive_spec.store import Ledger

    index = Index.load(ws.index_dir / "index.json")
    bundle = build(index, ws, source, PLACE_ORDER, load_assign(ws), Ledger.load(ws), load_config(ws.root))
    save_bundle(ws, bundle)
    return bundle


def submit_sub(ws, source, bundle_id, statements, **extra):
    from derive_spec.archmap import load as load_map
    from derive_spec.config import load as load_config
    from derive_spec.index import Index
    from derive_spec.submit import submit

    sub = {"bundle_id": bundle_id, "statements": statements, **extra}
    return submit(
        ws, Index.load(ws.index_dir / "index.json"), source, load_map(ws.arch_map), sub, load_config(ws.root)
    )


def agent_command() -> list[str] | None:
    """The headless agent launcher for the `agent` suite (the tests append `-p <prompt>` and flags).

    - default: `claude` (needs a working Anthropic key)
    - `DERIVE_SPEC_AGENT=ollamacode`: the user's `ollamacode` zsh function — Claude Code on Ollama models.
      A shell function cannot be exec'd, so it runs through `zsh -i -c 'ollamacode "$@"'`, which passes the
      arguments through untouched.
    - `DERIVE_SPEC_AGENT_CMD`: any other command prefix, shlex-split.
    - `DERIVE_SPEC_AGENT_MODEL`: the model, appended as `--model` (a later `--model` overrides the one the
      ollamacode function bakes in). The ollamacode launcher defaults to `glm-5.3-flash:cloud`.

    Returns None when the launcher is unavailable (the tests skip).
    """
    import os
    import shlex
    import shutil
    import subprocess

    model = os.environ.get("DERIVE_SPEC_AGENT_MODEL")
    custom = os.environ.get("DERIVE_SPEC_AGENT_CMD")
    if custom:
        cmd = shlex.split(custom)
    elif os.environ.get("DERIVE_SPEC_AGENT") == "ollamacode":
        if not shutil.which("zsh"):
            return None
        probe = subprocess.run(
            ["zsh", "-i", "-c", "typeset -f ollamacode >/dev/null"], capture_output=True, timeout=30
        )
        if probe.returncode != 0:
            return None
        cmd = ["zsh", "-i", "-c", 'ollamacode "$@"', "ollamacode"]
        model = model or "glm-5.3-flash:cloud"
    elif shutil.which("claude"):
        cmd = ["claude"]
    else:
        return None
    return [*cmd, "--model", model] if model else cmd
