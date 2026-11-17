"""Parity adapter - per-rule checks (operator-owned; filled in by hand).

One contract check for every key: the port must match legacy on the API
contract, not on Rails mechanisms (docs: openspec/target-architecture.md, s.1).

Per compared response pair (and per input case):
  * status codes equal, always;
  * 2xx: bodies equal (key order never matters; the harness already maps
    timestamps to <ts> and tokens to <jwt> before this check runs on raw values,
    so this check normalizes the same way);
  * 401 / 403 / 422: the same JSON structure (field names and value types), not
    the same message text;
  * any other 4xx and every 5xx: status only (legacy answers those with a Rails
    debug page whose body is a mechanism, not contract).
Stored state: rows equal per table, ignoring created_at/updated_at values and the
bcrypt cost/salt of password_digest (any bcrypt digest matches any bcrypt digest).

A check that accepts a remaining difference makes the verdict `meets`; equal
outcomes stay `same`.
"""
import json
import os
import re

_TS = {"created_at", "updated_at", "createdat", "updatedat"}
_BCRYPT = re.compile(r"^\$2[aby]?\$\d\d\$")
_JWT = re.compile(r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$")
_SHAPE_STATUSES = {401, 403, 422}


def _norm(value, key=""):
    if key.lower() in _TS and value is not None:
        return "<ts>"
    if isinstance(value, dict):
        return {k: _norm(v, str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_norm(v, key) for v in value]
    if isinstance(value, str):
        if _BCRYPT.match(value):
            return "<bcrypt>"
        if _JWT.match(value) and len(value) > 40:
            return "<jwt>"
    return value


def _shape(value):
    if isinstance(value, dict):
        return {k: _shape(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_shape(value[0])] if value else []
    return type(value).__name__


def _status_body(resp):
    if hasattr(resp, "status"):
        return resp.status, resp.body
    if isinstance(resp, (list, tuple)) and len(resp) == 2 and isinstance(resp[0], int):
        return resp[0], resp[1]
    return None, resp


def _compare_responses(old, new, where):
    if len(old) != len(new):
        return False, f"{where}: legacy compared {len(old)} responses, port {len(new)}"
    for i, (a, b) in enumerate(zip(old, new)):
        sa, ba = _status_body(a)
        sb, bb = _status_body(b)
        if sa != sb:
            return False, f"{where} responses[{i}].status: legacy {sa}, port {sb}"
        if sa is None or 200 <= sa < 300:
            if _norm(ba) != _norm(bb):
                return False, f"{where} responses[{i}].body differs on a success response"
        elif sa in _SHAPE_STATUSES:
            if _shape(ba) != _shape(bb):
                return False, f"{where} responses[{i}]: error body structure differs ({sa})"
    return True, ""


def _compare_state(old, new, where):
    old, new = old or {}, new or {}
    for table in sorted(set(old) | set(new)):
        if _norm(old.get(table, [])) != _norm(new.get(table, [])):
            return False, f"{where} state.{table} differs"
    return True, ""


def contract(legacy, modern):
    parts = [("run", legacy, modern)]
    for case in sorted(set(legacy.get("cases", {})) | set(modern.get("cases", {}))):
        parts.append((f"case {case}", legacy.get("cases", {}).get(case, {}), modern.get("cases", {}).get(case, {})))
    for where, old, new in parts:
        ok, reason = _compare_responses(old.get("responses") or [], new.get("responses") or [], where)
        if not ok:
            return False, reason
        ok, reason = _compare_state(old.get("state"), new.get("state"), where)
        if not ok:
            return False, reason
    return True, "API contract matches (statuses, success bodies, error structure, stored rows)"


def _all_keys():
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "openspec", "changes")
    keys = set()
    for change in os.listdir(root) if os.path.isdir(root) else []:
        path = os.path.join(root, change, "parity", "scenarios.json")
        if os.path.isfile(path):
            keys.update(s["key"] for s in json.load(open(path))["scenarios"])
    return keys


CHECKS: dict = {key: contract for key in _all_keys()}
