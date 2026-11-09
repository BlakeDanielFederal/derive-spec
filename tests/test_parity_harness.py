"""The generated parity harness (change 9): the verdict rule, per-scenario isolation,
normalization, the HTTP client, the exit contract, and the shipped-digest registry.

The harness is the text ds2 writes, loaded from its file and run with fake adapters:
each system's "database" is a JSON file the adapters share, and two local
standard-library servers stand in for the legacy and the modernized system.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import socket
import subprocess
import sys
import textwrap
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from derive_spec_v2.parity.templates import INTERFACES, SHIPPED_DIGESTS, digest, harness_files

SEED = "-- seed for derive-x\nINSERT INTO ITEMS (id, name) VALUES (1, 'seed');\n"


# ---------------------------------------------------------------------------
# two local systems


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args: Any) -> None:  # quiet
        pass

    def _send(self, status: int, body: Any = None, *, raw: bytes | None = None, headers: dict | None = None):
        data = raw if raw is not None else (b"" if body is None else json.dumps(body).encode())
        self.send_response(status)
        if raw is None and body is not None:
            self.send_header("Content-Type", "application/json")
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        side = self.server.side  # type: ignore[attr-defined]
        if self.path.startswith("/status/"):
            code = int(self.path.rsplit("/", 1)[1])
            return self._send(code, {"ok": code < 400})
        if self.path == "/json":
            return self._send(200, {"a": 1})
        if self.path == "/side":
            return self._send(200, {"side": side})
        if self.path == "/raw":
            return self._send(200, raw=b"plain text")
        if self.path == "/empty":
            return self._send(204)
        if self.path == "/headers":
            return self._send(200, {"ok": True}, headers={"X-Trace": "t1"})
        if self.path == "/login":
            return self._send(200, {"ok": True}, headers={"Set-Cookie": f"session={side}; Path=/"})
        if self.path == "/me":
            cookie = self.headers.get("Cookie")
            return (
                self._send(200, {"cookie": cookie}) if cookie else self._send(401, {"errors": "signed out"})
            )
        if self.path == "/following":  # a boolean that became a number
            return self._send(200, {"following": 1 if side == "legacy" else True})
        if self.path == "/count":  # an integer that became a float
            return self._send(200, {"count": 3 if side == "legacy" else 3.0})
        if self.path in ("/home", "/dashboard"):  # equal pages behind different redirects
            return self._send(200, {"page": "welcome"})
        if self.path == "/away":  # a redirect to a host nobody can reach
            return self._send(302, {"moved": True}, headers={"Location": refused_url() + "/elsewhere"})
        return self._send(200, {"path": self.path})

    def do_POST(self) -> None:  # noqa: N802
        data = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.path == "/login":
            side = self.server.side  # type: ignore[attr-defined]
            code, page = (302, "/home") if side == "legacy" else (303, "/dashboard")
            return self._send(code, {"redirecting": True}, headers={"Location": page})
        self._send(
            201,
            {
                "received": data.decode(),
                "contentType": self.headers.get("Content-Type"),
                "auth": self.headers.get("Authorization"),
            },
        )


@pytest.fixture
def systems(monkeypatch):  # noqa: ANN001, ANN201
    servers = []
    for side in ("legacy", "modernized"):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.side = side  # type: ignore[attr-defined]
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        servers.append(server)
    urls = {server.side: f"http://127.0.0.1:{server.server_address[1]}" for server in servers}  # type: ignore[attr-defined]
    monkeypatch.setenv("DS2_PARITY_LEGACY_URL", urls["legacy"])
    monkeypatch.setenv("DS2_PARITY_MODERN_URL", urls["modernized"])
    yield urls
    for server in servers:
        server.shutdown()
        server.server_close()


def refused_url() -> str:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}"


# ---------------------------------------------------------------------------
# a workspace: the generated set, fake adapters, one change


COMMON = """
import json, pathlib
DB = pathlib.Path(__file__).resolve().parents[3] / "db"
def log(*entry):
    DB.mkdir(exist_ok=True)
    with (DB / "calls.jsonl").open("a") as handle:
        handle.write(json.dumps(entry) + "\\n")
def rows(side):
    return json.loads((DB / f"{side}.json").read_text())
def save(side, data):
    DB.mkdir(exist_ok=True)
    (DB / f"{side}.json").write_text(json.dumps(data))
PLAN = json.loads((DB / "plan.json").read_text()) if (DB / "plan.json").is_file() else {}
"""

MEMORY = {
    "align.py": COMMON
    + """
def align(side, seed_sql):
    log("align", side)
    save(side, {"items": [{"id": 1, "name": "seed", "createdAt": "2026-01-01T00:00:00"}]})
""",
    "act.py": COMMON
    + """
def perform(client, side, scenario):
    log("perform", side, scenario["key"])
    plan = PLAN.get(scenario["key"], {}).get(side, {})
    data = rows(side)
    data["items"].extend(plan.get("add", []))
    if plan.get("clear"):
        data["items"] = []
    save(side, data)
    calls = [client.call("GET", path) for path in plan.get("get", [])] if client else []
    calls += [client.call("POST", path, json={}) for path in plan.get("post", [])] if client else []
    return calls + plan.get("return", [])
""",
    "read_db.py": COMMON
    + """
def read(side, seed_sql):
    log("read", side)
    return rows(side)
""",
}


def workspace(
    tmp_path: Path,
    interface: str,
    *,
    adapters: dict[str, str] | None = None,
    plan: dict | None = None,
    keys: tuple[str, ...] = ("RULE-001",),
) -> tuple[Path, Path]:
    root = tmp_path / "ws"
    home = root / ".derive-spec" / "parity"
    for rel, text in harness_files(interface).items():
        (home / rel).parent.mkdir(parents=True, exist_ok=True)
        (home / rel).write_text(text, encoding="utf-8")
    for name, text in (MEMORY if adapters is None else adapters).items():
        (home / "adapters" / name).write_text(textwrap.dedent(text), encoding="utf-8")
    if plan is not None:
        (root / "db").mkdir(exist_ok=True)
        (root / "db" / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
    change = root / "openspec" / "changes" / "derive-x"
    (change / "parity").mkdir(parents=True)
    scenarios = [{"key": key, "given": "g", "act": "w", "expected": "t", "hash": f"h-{key}"} for key in keys]
    (change / "parity" / "scenarios.json").write_text(
        json.dumps({"change": "derive-x", "scenarios": scenarios}), encoding="utf-8"
    )
    (change / "parity" / "seed.sql").write_text(SEED, encoding="utf-8")
    return home, change


def load(home: Path, monkeypatch) -> Any:  # noqa: ANN001
    monkeypatch.setattr(sys, "path", list(sys.path))
    spec = importlib.util.spec_from_file_location(f"ds2_harness_{abs(hash(home))}", home / "harness.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run(home: Path, argv: list[Any], monkeypatch, capsys) -> tuple[int, str, str]:  # noqa: ANN001
    code = load(home, monkeypatch).main([str(arg) for arg in argv])
    out, err = capsys.readouterr()
    return code, out, err


def verdicts(out: str) -> dict[str, dict]:
    return {v["ruleId"]: v for v in json.loads(out)["verdicts"]}


def write(home: Path, name: str, text: str) -> None:
    (home / "adapters" / name).write_text(textwrap.dedent(text), encoding="utf-8")


def both(**plan: Any) -> dict:
    return {"legacy": plan, "modernized": plan}


# ---------------------------------------------------------------------------
# 1.2 the verdict rule (D2), and outcomes per interface (D1)


def test_matching_outcomes_are_same(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={"RULE-001": both(get=["/json"])})
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 0
    verdict = verdicts(out)["RULE-001"]
    assert verdict["verdict"] == "same"
    assert (verdict["change"], verdict["scenarioHash"], verdict["runId"]) == (
        "derive-x",
        "h-RULE-001",
        "parity-local",
    )
    assert verdict["date"]


def test_an_unchecked_response_difference_fails(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={"RULE-001": both(get=["/side"])})
    code, out, err = run(home, [change], monkeypatch, capsys)
    assert code == 1
    verdict = verdicts(out)["RULE-001"]
    assert verdict["verdict"] == "failed"
    assert verdict["reason"] == "responses[0].body.side: legacy 'legacy', modernized 'modernized'"
    assert "RULE-001: failed" in err


def test_a_checked_difference_meets(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={"RULE-005": both(get=["/side"])}, keys=("RULE-005",))
    write(home, "checks.py", 'CHECKS = {"RULE-005": lambda legacy, modern: (True, "both answered 200")}\n')
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 0
    assert (verdicts(out)["RULE-005"]["verdict"], verdicts(out)["RULE-005"]["reason"]) == (
        "meets",
        "both answered 200",
    )


DELIBERATE = """
def _became_422(legacy, modern):
    old, new = legacy["responses"][0].status, modern["responses"][0].status
    return (old == 500 and new == 422), f"legacy {old}, modernized {new} (declared: 500 -> 422)"

DIFFS = {"RULE-021": _became_422}
"""


def test_a_deliberate_difference_is_expected_diff(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    plan = {"RULE-021": {"legacy": {"get": ["/status/500"]}, "modernized": {"get": ["/status/422"]}}}
    home, change = workspace(tmp_path, "http", plan=plan, keys=("RULE-021",))
    write(home, "deliberate.py", DELIBERATE)
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 0
    verdict = verdicts(out)["RULE-021"]
    assert verdict["verdict"] == "expected_diff"
    assert verdict["expectedNote"] == "legacy 500, modernized 422 (declared: 500 -> 422)"


def test_a_deliberate_difference_must_show_on_both_sides(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    plan = {"RULE-021": {"legacy": {"get": ["/status/500"]}, "modernized": {"get": ["/status/500"]}}}
    home, change = workspace(tmp_path, "http", plan=plan, keys=("RULE-021",))
    write(home, "deliberate.py", DELIBERATE)
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 1
    verdict = verdicts(out)["RULE-021"]
    assert verdict["verdict"] == "failed"
    assert verdict["reason"] == "legacy 500, modernized 500 (declared: 500 -> 422)"
    assert verdict["expectedNote"] == ""


def test_the_first_difference_names_state_before_responses(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    plan = {
        "RULE-001": {
            "legacy": {"get": ["/side"], "add": [{"id": 2, "name": "old"}]},
            "modernized": {"get": ["/side"], "add": [{"id": 2, "name": "new"}]},
        }
    }
    home, change = workspace(tmp_path, "http", plan=plan)
    _, out, _ = run(home, [change], monkeypatch, capsys)
    assert verdicts(out)["RULE-001"]["reason"] == "state.items[1].name: legacy 'old', modernized 'new'"


def test_a_rejection_is_witnessed_over_http(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    plan = {"RULE-001": {"legacy": {"get": ["/status/403"]}, "modernized": {"get": ["/status/200"]}}}
    home, change = workspace(tmp_path, "http", plan=plan)
    _, out, _ = run(home, [change], monkeypatch, capsys)
    verdict = verdicts(out)["RULE-001"]
    assert verdict["verdict"] == "failed"
    assert verdict["reason"] == "responses[0].status: legacy 403, modernized 200"


TIMESTAMPS = """
def _one_timestamp(legacy, modern):
    row = modern["state"]["items"][1]
    reason = f"modernized createdAt {row['createdAt']}, updatedAt {row['updatedAt']}"
    return row["createdAt"] == row["updatedAt"], reason

CHECKS = {"RULE-010": _one_timestamp}
"""


def test_a_check_can_fail_matching_outcomes(tmp_path, monkeypatch, capsys) -> None:  # noqa: ANN001
    plan = {
        "RULE-010": {
            "legacy": {
                "add": [{"id": 2, "createdAt": "2026-01-01T10:00:00", "updatedAt": "2026-01-01T10:00:00"}]
            },
            "modernized": {
                "add": [{"id": 2, "createdAt": "2026-01-01T10:00:00", "updatedAt": "2026-01-01T10:01:00"}]
            },
        }
    }
    home, change = workspace(tmp_path, "state", plan=plan, keys=("RULE-010",))
    write(home, "checks.py", TIMESTAMPS)
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 1
    verdict = verdicts(out)["RULE-010"]
    assert verdict["verdict"] == "failed"
    assert verdict["reason"] == "modernized createdAt 2026-01-01T10:00:00, updatedAt 2026-01-01T10:01:00"


def test_state_ignores_responses(tmp_path, monkeypatch, capsys) -> None:  # noqa: ANN001
    # the removed requirement's scenario: same rows, different message text -> same
    plan = {"RULE-001": {"legacy": {"return": ["Saved!"]}, "modernized": {"return": ["saved"]}}}
    home, change = workspace(tmp_path, "state", plan=plan)
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 0
    assert verdicts(out)["RULE-001"]["verdict"] == "same"


def test_a_state_check_can_accept_a_state_difference(tmp_path, monkeypatch, capsys) -> None:  # noqa: ANN001
    plan = {"RULE-001": {"legacy": {"add": [{"id": 2}]}, "modernized": {"add": [{"id": 3}]}}}
    home, change = workspace(tmp_path, "state", plan=plan)
    write(
        home,
        "checks.py",
        'CHECKS = {"RULE-001": lambda l, m: (len(l["state"]["items"]) == len(m["state"]["items"]), "")}\n',
    )
    _, out, _ = run(home, [change], monkeypatch, capsys)
    verdict = verdicts(out)["RULE-001"]
    assert (verdict["verdict"], verdict["reason"]) == ("meets", "state.items[1].id: legacy 2, modernized 3")


# ---------------------------------------------------------------------------
# 1.3 isolation and call order (D3)


def test_every_scenario_starts_from_the_seed_and_acts_on_both(tmp_path, monkeypatch, capsys) -> None:  # noqa: ANN001
    plan = {"RULE-041": {"modernized": {"clear": True}}}
    home, change = workspace(tmp_path, "state", plan=plan, keys=("RULE-041", "RULE-042"))
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 1
    result = verdicts(out)
    assert result["RULE-041"]["verdict"] == "failed"
    assert result["RULE-041"]["reason"] == "state.items: legacy has 1 item(s), modernized 0"
    assert result["RULE-042"]["verdict"] == "same"  # the deletion did not leak
    calls = [json.loads(line) for line in (tmp_path / "ws" / "db" / "calls.jsonl").read_text().splitlines()]
    one_scenario = lambda key: [  # noqa: E731
        ["align", "legacy"],
        ["align", "modernized"],
        ["perform", "legacy", key],
        ["perform", "modernized", key],
        ["read", "legacy"],
        ["read", "modernized"],
    ]
    assert calls == one_scenario("RULE-041") + one_scenario("RULE-042")


# ---------------------------------------------------------------------------
# 1.4 normalization (D5)


SALT_A = "$2b$12$abcdefghijklmnopqrstuu" + "A" * 31
SALT_B = "$2b$12$zyxwvutsrqponmlkjihgff" + "B" * 31
COST_10 = "$2b$10$abcdefghijklmnopqrstuu" + "A" * 31
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2lnbmF0dXJl"


def test_normalization(tmp_path, monkeypatch) -> None:  # noqa: ANN001
    home, _ = workspace(tmp_path, "http")
    harness = load(home, monkeypatch)
    norm = lambda value: harness.normalize(value, {"requestid"})  # noqa: E731
    assert norm(SALT_A) == norm(SALT_B) == "$2b$<cost 12>$<bcrypt>"
    assert norm(COST_10) != norm(SALT_A)
    body = {
        "user": {"token": JWT, "CreatedAt": "2026-01-01", "list": [{"updated_at": "x", "RequestID": "r-1"}]},
        "createdAt": None,
    }
    assert norm(body) == {
        "user": {
            "token": "<jwt>",
            "CreatedAt": "<ts>",
            "list": [{"updated_at": "<ts>", "RequestID": "<volatile>"}],
        },
        "createdAt": None,
    }
    assert norm(harness.Response(201, {"token": JWT})) == {"status": 201, "body": {"token": "<jwt>"}}
    assert norm(("a", ["b"])) == ["a", ["b"]]


def test_volatile_keys_reach_rows_and_responses(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    plan = {
        "RULE-001": {
            "legacy": {"add": [{"id": 2, "password": SALT_A, "nonce": "n-1"}], "return": [{"nonce": "a"}]},
            "modernized": {
                "add": [{"id": 2, "password": SALT_B, "nonce": "n-2"}],
                "return": [{"nonce": "b"}],
            },
        }
    }
    home, change = workspace(tmp_path, "http", plan=plan)
    write(home, "normalize.py", 'VOLATILE_KEYS = {"Nonce"}\n')
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 0 and verdicts(out)["RULE-001"]["verdict"] == "same"


def test_checks_receive_raw_values(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={"RULE-001": both(get=["/json"])})
    write(
        home,
        "checks.py",
        """
def _raw(legacy, modern):
    created = legacy["state"]["items"][0]["createdAt"]
    status = modern["responses"][0].status
    return created == "2026-01-01T00:00:00" and status == 200, f"raw {created} {status}"

CHECKS = {"RULE-001": _raw}
""",
    )
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 0 and verdicts(out)["RULE-001"]["verdict"] == "same"


# ---------------------------------------------------------------------------
# 1.5 the HTTP client and the exit contract (D4, D6)


def test_the_client(tmp_path, systems, monkeypatch) -> None:  # noqa: ANN001
    home, _ = workspace(tmp_path, "http")
    client = load(home, monkeypatch).Client(systems["legacy"] + "/")
    assert client.call("GET", "/json") == (200, {"a": 1})
    answer = client.call("get", "/raw")
    assert (answer.status, answer.body) == (200, "plain text")
    assert client.call("GET", "/empty") == (204, None)
    assert client.call("GET", "/status/404") == (404, {"ok": False})
    assert client.call("GET", "/headers").body == {"ok": True}
    assert client.last_headers["x-trace"] == "t1" and "content-type" in client.last_headers
    posted = client.call("POST", "/echo", json={"x": 1}).body
    assert (posted["received"], posted["contentType"]) == ('{"x": 1}', "application/json")
    raw = client.call("POST", "/echo", body="a=1", headers={"Authorization": "Token t"}).body
    assert (raw["received"], raw["auth"]) == ("a=1", "Token t")


COOKIES = """
def _own_session(legacy, modern):
    old, new = legacy["responses"][1].body["cookie"], modern["responses"][1].body["cookie"]
    return (old, new) == ("session=legacy", "session=modernized"), f"{old} / {new}"

CHECKS = {"RULE-001": _own_session}
"""


def test_cookies_are_per_side_and_per_scenario(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    plan = {"RULE-001": both(get=["/login", "/me"]), "RULE-002": both(get=["/me"])}
    home, change = workspace(tmp_path, "http", plan=plan, keys=("RULE-001", "RULE-002"))
    write(home, "checks.py", COOKIES)
    code, out, _ = run(home, [change], monkeypatch, capsys)
    result = verdicts(out)
    assert result["RULE-001"]["verdict"] == "meets", result["RULE-001"]
    assert result["RULE-002"]["verdict"] == "same"  # signed out again: both 401
    assert code == 0


def test_a_failed_verdict_exits_1_with_every_verdict(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    plan = {"RULE-001": both(get=["/json"]), "RULE-002": both(get=["/side"]), "RULE-003": both(get=["/json"])}
    home, change = workspace(tmp_path, "http", plan=plan, keys=("RULE-001", "RULE-002", "RULE-003"))
    code, out, err = run(home, [change], monkeypatch, capsys)
    assert code == 1
    assert [v["verdict"] for v in json.loads(out)["verdicts"]] == ["same", "failed", "same"]
    assert "3 verdict(s), 1 failed" in err


def test_scenario_and_run_id_flags(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    plan = {"RULE-001": both(get=["/side"]), "RULE-002": both(get=["/json"])}
    home, change = workspace(tmp_path, "http", plan=plan, keys=("RULE-001", "RULE-002"))
    code, out, _ = run(home, [change, "--scenario", "RULE-002", "--run-id", "go-1"], monkeypatch, capsys)
    assert code == 0
    assert [(v["ruleId"], v["runId"]) for v in json.loads(out)["verdicts"]] == [("RULE-002", "go-1")]
    code, out, err = run(home, [change, "--scenario", "RULE-404"], monkeypatch, capsys)
    assert (code, out) == (2, "") and "no scenario RULE-404" in err


def setup_error(home: Path, change: Path, monkeypatch, capsys) -> str:  # noqa: ANN001
    code, out, err = run(home, [change], monkeypatch, capsys)
    assert (code, out) == (2, ""), (code, out, err)
    return err


def test_an_unreachable_url_is_a_setup_error(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={"RULE-001": both(get=["/json"])})
    monkeypatch.setenv("DS2_PARITY_MODERN_URL", refused_url())
    assert "is unreachable" in setup_error(home, change, monkeypatch, capsys)


def test_a_missing_url_variable_is_a_setup_error(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={"RULE-001": both(get=["/json"])})
    monkeypatch.delenv("DS2_PARITY_LEGACY_URL")
    assert "set DS2_PARITY_LEGACY_URL" in setup_error(home, change, monkeypatch, capsys)


def test_a_silent_http_action_is_refused(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={}, keys=("RULE-028",))
    err = setup_error(home, change, monkeypatch, capsys)
    assert "adapters/act.py returned no response for RULE-028" in err


def test_an_unfilled_seam_is_a_setup_error(tmp_path, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "state", adapters={})  # the shipped stubs
    assert "adapters/align.py is not filled in" in setup_error(home, change, monkeypatch, capsys)


def test_unreadable_change_files_are_setup_errors(tmp_path, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "state", plan={})
    (change / "parity" / "seed.sql").unlink()
    assert "cannot read" in setup_error(home, change, monkeypatch, capsys)
    (change / "parity" / "scenarios.json").write_text("{not json", encoding="utf-8")
    assert "cannot read" in setup_error(home, change, monkeypatch, capsys)


def test_an_adapter_that_raises_is_a_setup_error(tmp_path, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "state", plan={})
    write(home, "checks.py", 'CHECKS = {"RULE-001": lambda l, m: 1 / 0}\n')
    assert "adapters/checks.py raised on RULE-001" in setup_error(home, change, monkeypatch, capsys)


# ---------------------------------------------------------------------------
# fix-review-findings 11.1: responses compare with their JSON types (D13)


def test_a_boolean_that_became_a_number_fails(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={"RULE-001": both(get=["/following"])})
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 1
    verdict = verdicts(out)["RULE-001"]
    assert verdict["verdict"] == "failed"
    assert verdict["reason"] == "responses[0].body.following: legacy 1 (integer), modernized True (boolean)"


def test_an_integer_that_became_a_float_fails(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={"RULE-001": both(get=["/count"])})
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 1
    verdict = verdicts(out)["RULE-001"]
    assert verdict["verdict"] == "failed"
    assert verdict["reason"] == "responses[0].body.count: legacy 3 (integer), modernized 3.0 (float)"


def test_state_compares_as_the_adapter_returns_it(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    # an SQLite 1 against a Postgres true: the read-state adapter's types, not a difference
    plan = {
        "RULE-001": {
            "legacy": {"get": ["/json"], "add": [{"id": 2, "active": 1}]},
            "modernized": {"get": ["/json"], "add": [{"id": 2, "active": True}]},
        }
    }
    home, change = workspace(tmp_path, "http", plan=plan)
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 0 and verdicts(out)["RULE-001"]["verdict"] == "same"


def test_a_type_difference_is_named_only_where_types_count(tmp_path, monkeypatch) -> None:  # noqa: ANN001
    home, _ = workspace(tmp_path, "http")
    harness = load(home, monkeypatch)
    assert harness.first_difference({"a": [1]}, {"a": [True]}, "state") == ""  # state: plain equality
    assert harness.first_difference({"a": [1]}, {"a": [True]}, "r", typed=True) == (
        "r.a[0]: legacy 1 (integer), modernized True (boolean)"
    )
    assert (
        harness.first_difference({"a": None}, {"a": "x"}, "r", typed=True)
        == "r.a: legacy None, modernized 'x'"
    )


# ---------------------------------------------------------------------------
# fix-review-findings 11.2: redirects are compared, not followed (D14)


def test_a_redirect_is_the_response(tmp_path, systems, monkeypatch) -> None:  # noqa: ANN001
    home, _ = workspace(tmp_path, "http")
    client = load(home, monkeypatch).Client(systems["legacy"])
    status, body = client.call("POST", "/login", json={"user": "u"})
    assert (status, body) == (302, {"location": "/home"})  # the redirect body is ignored
    assert client.last_headers["location"] == "/home"


def test_different_redirects_to_equal_pages_fail(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={"RULE-001": both(post=["/login"])})
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 1
    verdict = verdicts(out)["RULE-001"]
    assert (verdict["verdict"], verdict["reason"]) == (
        "failed",
        "responses[0].status: legacy 302, modernized 303",
    )


def test_a_redirect_to_an_unreachable_host_is_recorded(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={"RULE-001": both(get=["/away"])})
    write(
        home,
        "checks.py",
        """
def _redirected(legacy, modern):
    old, new = legacy["responses"][0], modern["responses"][0]
    ok = old.status == new.status == 302 and old.body["location"].endswith("/elsewhere")
    return ok, f"both redirect: {old.status} {new.status}"

CHECKS = {"RULE-001": _redirected}
""",
    )
    code, out, err = run(home, [change], monkeypatch, capsys)
    assert code == 0, err
    assert verdicts(out)["RULE-001"]["verdict"] in ("same", "meets")
    assert "setup error" not in err


# ---------------------------------------------------------------------------
# fix-review-findings 11.3: an endpoint that is not HTTP is a setup error


@contextlib.contextmanager
def non_http_server() -> Iterator[str]:
    """A service that answers any connection with a Redis-style error line."""
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(5)
    server.settimeout(0.05)
    stop = threading.Event()

    def serve() -> None:
        while not stop.is_set():
            try:
                connection, _ = server.accept()
            except OSError:
                continue
            with connection:
                connection.recv(4096)
                connection.sendall(b"-ERR unknown command\r\n")

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.getsockname()[1]}"
    finally:
        stop.set()
        thread.join()
        server.close()


def test_a_url_with_a_bad_port_is_a_setup_error(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={"RULE-001": both(get=["/json"])})
    monkeypatch.setenv("DS2_PARITY_LEGACY_URL", "http://localhost:abc")
    err = setup_error(home, change, monkeypatch, capsys)
    assert "http://localhost:abc" in err and "nonnumeric port" in err


def test_a_non_http_endpoint_is_a_setup_error(tmp_path, systems, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={"RULE-001": both(get=["/json"])})
    with non_http_server() as url:
        monkeypatch.setenv("DS2_PARITY_LEGACY_URL", url)
        err = setup_error(home, change, monkeypatch, capsys)
    assert url in err and "BadStatusLine" in err


def test_the_harness_runs_as_a_script(tmp_path) -> None:  # noqa: ANN001
    adapters = {**MEMORY, "act.py": MEMORY["act.py"] + "\nprint('debug from the adapter')\n"}
    home, change = workspace(tmp_path, "state", adapters=adapters, plan={})
    result = subprocess.run(
        [sys.executable, str(home / "harness.py"), str(change)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr
    assert [v["verdict"] for v in json.loads(result.stdout)["verdicts"]] == ["same"]
    assert "debug from the adapter" in result.stderr  # never in the verdicts
    usage = subprocess.run(
        [sys.executable, str(home / "harness.py")], capture_output=True, text=True, check=False
    )
    assert (usage.returncode, usage.stdout) == (2, "") and "usage:" in usage.stderr


# ---------------------------------------------------------------------------
# 1.6 the shipped digests (D8)


def test_every_current_template_is_registered() -> None:
    for interface in INTERFACES:
        for rel, text in harness_files(interface).items():
            assert digest(text.encode("utf-8")) in SHIPPED_DIGESTS[rel], (
                f"{rel} ({interface}) is not registered"
            )


def test_the_historical_texts_stay_registered() -> None:
    # 2b73a71, 2fd48c3, 516e81b: measured from git; 2b73a71 is the real runs' harness
    assert {
        "0b914076c30ea88b247ae5f45976fd5ec01433669ae2ddc0771df4479b5d95f6",
        "c85aefac73517c2e435ca3bdf8f37c6733e05a5f8415fb4409ddc5f0a01d3fc0",
        "67063f0e6e1df2bf481544cd9a89efce1b9473af52c280ce9fec373d40e449d7",
    } <= SHIPPED_DIGESTS["harness.py"]
    assert (
        "877f2c1dd17e25eb3c93d06adeaecef7d025306e4795be363f4ef2f8eb6153fc"
        in SHIPPED_DIGESTS["adapters/act.py"]
    )
    assert (
        "f7130f3a24110b4d2613d84b8dd616f1c8b34cf0999ebf39be087376045f366b"
        in SHIPPED_DIGESTS["adapters/align.py"]
    )
    assert (
        "47a0bdf7efdf80e890f97bd954af093c1eab9c6b95e18876ed507aafd33f2d9a"
        in SHIPPED_DIGESTS["adapters/read_db.py"]
    )
    assert set(SHIPPED_DIGESTS) == set(harness_files("state"))


# ---------------------------------------------------------------------------
# add-test-first-port-closure 9 (D13): a failed verdict points at the legacy code


def _point(change: Path, citation: str, anchor: str) -> None:
    path = change / "parity" / "scenarios.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    for scenario in data["scenarios"]:
        scenario["citation"] = citation
        scenario["anchor"] = anchor
    path.write_text(json.dumps(data), encoding="utf-8")


def test_a_failed_state_verdict_names_its_citation_and_anchor(tmp_path, monkeypatch, capsys) -> None:  # noqa: ANN001
    plan = {"RULE-010": {"legacy": {"add": [{"id": 2}]}, "modernized": {"add": [{"id": 3}]}}}
    home, change = workspace(tmp_path, "state", plan=plan, keys=("RULE-010",))
    _point(change, "conduit/user/views.py:40-52", "update_user")
    code, out, err = run(home, [change], monkeypatch, capsys)
    assert code == 1
    verdict = verdicts(out)["RULE-010"]
    assert verdict["verdict"] == "failed"
    assert verdict["reason"].endswith(" — see conduit/user/views.py:40-52 [update_user]")
    assert verdict["reason"].startswith("state.")  # the difference still comes first
    line = next(ln for ln in err.splitlines() if ln.startswith("RULE-010: failed"))
    assert "conduit/user/views.py:40-52" in line and "update_user" in line


def test_a_failed_http_verdict_names_its_citation_without_an_anchor(
    tmp_path, systems, monkeypatch, capsys
) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, "http", plan={"RULE-001": both(get=["/side"])})
    _point(change, "conduit/user/views.py:40-52", "")
    code, out, err = run(home, [change], monkeypatch, capsys)
    assert code == 1
    verdict = verdicts(out)["RULE-001"]
    assert verdict["reason"] == (
        "responses[0].body.side: legacy 'legacy', modernized 'modernized' — see conduit/user/views.py:40-52"
    )
    line = next(ln for ln in err.splitlines() if ln.startswith("RULE-001: failed"))
    assert line.endswith("see conduit/user/views.py:40-52")  # no anchor, no brackets


def test_passing_verdicts_carry_no_pointer(tmp_path, monkeypatch, capsys) -> None:  # noqa: ANN001
    plan = {"RULE-001": {"legacy": {"add": [{"id": 2}]}, "modernized": {"add": [{"id": 2}]}}}
    home, change = workspace(tmp_path, "state", plan=plan)
    _point(change, "conduit/user/views.py:40-52", "update_user")
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 0 and verdicts(out)["RULE-001"] == {
        **verdicts(out)["RULE-001"],
        "verdict": "same",
        "reason": "",
    }
