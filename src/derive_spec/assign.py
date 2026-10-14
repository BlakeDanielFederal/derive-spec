"""Entry-point/class assignment to the target architecture (manual in MVP; scoring arrives in Phase 6).

``.derive-spec/assignment.json``: ``{symbol_id: {module, feature_package, status, by, at}}`` where the
key is an entry-point id (``http:OrderController#placeOrder``) or a java type symbol id. Statuses:
manual | auto | needs-review | propose-new | unassigned.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from derive_spec.workspace import Workspace, atomic_write_json, read_json


def load(ws: Workspace) -> dict[str, dict[str, Any]]:
    return read_json(ws.assignment, {}) or {}


def save(ws: Workspace, data: dict[str, dict[str, Any]]) -> None:
    with ws.lock():
        atomic_write_json(ws.assignment, data)


def set_assignment(ws: Workspace, symbol: str, module: str, fp: str, by: str = "human") -> None:
    data = load(ws)
    data[symbol] = {
        "module": module,
        "feature_package": fp,
        "status": "manual",
        "by": by,
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    save(ws, data)


def get(data: dict[str, dict[str, Any]], symbol: str) -> dict[str, Any] | None:
    return data.get(symbol)
