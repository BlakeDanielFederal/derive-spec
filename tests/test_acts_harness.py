"""The generated harness with drafted acts: the step interpreter, input cases,
OVERRIDES, the legacy-only check, the coverage guard and the mutation guard.

Two local standard-library servers stand in for the legacy and the modernized
system. Each serves a tiny app whose two rules live in a real source file
(``app/rules.py``) that the server re-reads on ``POST /__reload`` - so a mutant
the harness writes into that file changes what the server does.
"""

from __future__ import annotations

import hashlib
import json
import textwrap
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest
from test_parity_harness import SEED, run

from derive_spec_v2.acts import act_hash
from derive_spec_v2.parity.templates import harness_files

RULES = """LIMIT = 100
def taken(existing):
    return existing is not None
def too_long(title):
    return len(title) > LIMIT
"""
TAKEN_LINE, LONG_LINE = 3, 5


class App(BaseHTTPRequestHandler):
    def log_message(self, *args: Any) -> None:
        pass

    def _send(self, status: int, body: Any = None) -> None:
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("X-Side", self.server.side)  # type: ignore[attr-defined]
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _ran(self, line: int) -> None:
        server = self.server
        if server.trace is not None:  # type: ignore[attr-defined]
            server.trace.append(line)  # type: ignore[attr-defined]

    def do_GET(self) -> None:  # noqa: N802
        server: Any = self.server
        if server.down:
            return self.connection.close()
        if self.path == "/__state":
            return self._send(200, {"users": sorted(server.users), "articles": list(server.articles)})
        if self.path == "/__trace":
            lines, server.trace = server.trace or [], None
            return self._send(200, {"app/rules.py": sorted(set(lines)), "app/other.py": [1, 2]})
        server.requests.append(("GET", self.path, None))
        if self.path == "/api/me":
            token = (self.headers.get("Authorization") or "").removeprefix("Token ")
            name = server.tokens.get(token)
            return (
                self._send(200, {"user": {"username": name}}) if name else self._send(401, {"errors": "no"})
            )
        return self._send(200, {"path": self.path})

    def do_POST(self) -> None:  # noqa: N802
        server: Any = self.server
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        if self.path == "/__up":
            server.down = False
            return self._send(200, {})
        if server.down:
            return self.connection.close()
        if self.path == "/__down":
            server.down = True
            return self._send(200, {})
        if self.path == "/__reset":
            server.users, server.tokens, server.articles = {}, {}, []
            return self._send(200, {})
        if self.path == "/__reload":
            server.load()
            return self._send(200, {})
        if self.path == "/__trace":
            server.trace = []
            return self._send(200, {})
        body = json.loads(raw) if raw else None
        server.requests.append(("POST", self.path, body))
        if self.path == "/api/users":
            if server.fail_register:
                return self._send(500, {"errors": "boom"})
            user = body["user"]
            self._ran(TAKEN_LINE)
            if server.rules["taken"](server.users.get(user["email"])):
                return self._send(422, {"errors": {"email": ["has already been taken"]}})
            server.users[user["email"]] = user["username"]
            token = f"tok-{server.side}-{user['username']}"
            server.tokens[token] = user["username"]
            return self._send(201, {"user": {"username": user["username"], "token": token}})
        if self.path == "/api/articles":
            self._ran(LONG_LINE)
            if server.rules["too_long"](body["title"]):
                return self._send(422, {"errors": {"title": ["is too long"]}})
            server.articles.append(len(body["title"]))
            return self._send(201, {"article": {"length": len(body["title"])}})
        return self._send(201, {"echo": body})


class Apps:
    def __init__(self, root: Path) -> None:
        self.servers: dict[str, Any] = {}
        self.src: dict[str, Path] = {}
        for side in ("legacy", "modernized"):
            src = root / f"{side}_src"
            (src / "app").mkdir(parents=True)
            (src / "app" / "rules.py").write_text(RULES)
            server: Any = ThreadingHTTPServer(("127.0.0.1", 0), App)
            server.side, server.rules_path = side, src / "app" / "rules.py"
            server.users, server.tokens, server.articles, server.requests = {}, {}, [], []
            server.trace, server.down, server.fail_register = None, False, False

            def load(server: Any = server) -> None:
                namespace: dict[str, Any] = {}
                exec(server.rules_path.read_text(), namespace)  # noqa: S102 - the test's own fixture file
                server.rules = namespace

            server.load = load
            load()
            threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
            self.servers[side], self.src[side] = server, src

    def url(self, side: str) -> str:
        return f"http://127.0.0.1:{self.servers[side].server_address[1]}"

    @property
    def legacy(self) -> Any:
        return self.servers["legacy"]

    @property
    def modern(self) -> Any:
        return self.servers["modernized"]

    def set_rules(self, side: str, text: str) -> None:
        self.servers[side].rules_path.write_text(text)
        self.servers[side].load()

    def paths(self, side: str) -> list[str]:
        return [f"{method} {path}" for method, path, _ in self.servers[side].requests]

    def close(self) -> None:
        for server in self.servers.values():
            server.shutdown()
            server.server_close()


# the `apps` fixture (both systems, their URLs in the environment) lives in conftest.py


WIRED = {
    "align.py": """
        import os, urllib.request
        VARS = {"legacy": "DS2_PARITY_LEGACY_URL", "modernized": "DS2_PARITY_MODERN_URL"}
        def align(side, seed_sql):
            request = urllib.request.Request(os.environ[VARS[side]] + "/__reset", data=b"", method="POST")
            urllib.request.urlopen(request).read()
    """,
    "read_db.py": """
        import json, os, urllib.request
        VARS = {"legacy": "DS2_PARITY_LEGACY_URL", "modernized": "DS2_PARITY_MODERN_URL"}
        def read(side, seed_sql):
            return json.loads(urllib.request.urlopen(os.environ[VARS[side]] + "/__state").read())
    """,
}
TRACE = """
    import json, os, urllib.request
    BASE = os.environ["DS2_PARITY_LEGACY_URL"]
    def start(side, scenario):
        urllib.request.urlopen(urllib.request.Request(BASE + "/__trace", data=b"", method="POST")).read()
    def stop(side, scenario):
        return json.loads(urllib.request.urlopen(BASE + "/__trace").read())
"""
RELOAD = """
    import os, urllib.request
    BASE = os.environ["DS2_PARITY_LEGACY_URL"]
    def reload(side):
        urllib.request.urlopen(urllib.request.Request(BASE + "/__reload", data=b"", method="POST")).read()
"""


def user(name: str, email: str | None = None) -> dict:
    return {"user": {"username": name, "email": email or f"{name}@parity.local", "password": "pw"}}


def duplicate_act(key: str = "RULE-018", **over: Any) -> dict:
    """Register, then register the same email again: the rule is the 422."""
    act = {
        "key": key,
        "steps": [
            {"id": "owner", "method": "POST", "path": "/api/users", "json": user("r018")},
            {
                "id": "by_email",
                "method": "POST",
                "path": "/api/users",
                "json": user("r018b", "r018@parity.local"),
                "compare": True,
            },
        ],
        "expect": [
            {"at": "by_email.status", "op": "equals", "value": 422},
            {"at": "by_email.body.errors.email[0]", "op": "contains", "value": "taken"},
        ],
        "mutation": {"file": "app/rules.py", "line": TAKEN_LINE, "before": "is not None", "after": "is None"},
    }
    act.update(over)
    return act


def token_act(key: str = "RULE-001") -> dict:
    return {
        "key": key,
        "steps": [
            {
                "id": "register",
                "method": "POST",
                "path": "/api/users",
                "json": user("r001"),
                "capture": {"token": "body.user.token"},
            },
            {
                "id": "me",
                "method": "GET",
                "path": "/api/me",
                "headers": {"Authorization": "Token {{token}}"},
                "compare": True,
            },
        ],
        "expect": [{"at": "me.body.user.username", "op": "equals", "value": "r001"}],
    }


def title_act(key: str = "RULE-031", **over: Any) -> dict:
    act = {
        "key": key,
        "params": {"title": "short"},
        "steps": [
            {
                "id": "post",
                "method": "POST",
                "path": "/api/articles",
                "json": {"title": "{{title}}"},
                "compare": True,
            }
        ],
        "expect": [{"at": "post.status", "op": "equals", "value": 201}],
        "cases": [
            {
                "id": "at_limit",
                "why": "100 characters are allowed",
                "params": {"title": "x" * 100},
                "expect": [{"at": "post.status", "op": "equals", "value": 201}],
            },
            {
                "id": "over_limit",
                "why": "101 characters are rejected",
                "params": {"title": "x" * 101},
                "expect": [{"at": "post.status", "op": "equals", "value": 422}],
            },
        ],
        "mutation": {"file": "app/rules.py", "line": LONG_LINE, "before": ">", "after": "<"},
    }
    act.update(over)
    return act


def workspace(
    tmp_path: Path,
    acts: list[dict] | None,
    *,
    interface: str = "http",
    adapters: dict[str, str] | None = None,
    keys: tuple[str, ...] | None = None,
    citation: str = "app/rules.py:2-3",
) -> tuple[Path, Path]:
    root = tmp_path / "ws"
    home = root / ".derive-spec" / "parity"
    for rel, text in harness_files(interface).items():
        (home / rel).parent.mkdir(parents=True, exist_ok=True)
        (home / rel).write_text(text, encoding="utf-8")
    for name, text in {**WIRED, **(adapters or {})}.items():
        (home / "adapters" / name).write_text(textwrap.dedent(text), encoding="utf-8")
    change = root / "openspec" / "changes" / "derive-x"
    (change / "parity").mkdir(parents=True)
    keys = keys or tuple(act["key"] for act in acts or [])
    scenarios = [
        {
            "key": key,
            "given": "g",
            "act": "w",
            "expected": "t",
            "citation": citation,
            "alsoCited": ["app/also.py:1-2"],
            "hash": f"h-{key}",
        }
        for key in keys
    ]
    (change / "parity" / "scenarios.json").write_text(
        json.dumps({"change": "derive-x", "scenarios": scenarios})
    )
    (change / "parity" / "seed.sql").write_text(SEED)
    if acts is not None:
        document = {"runId": "run-x", "interface": "http", "acts": {act["key"]: act for act in acts}}
        (change / "parity" / "acts.json").write_text(json.dumps(document))
    return home, change


def verdicts(out: str) -> dict[str, dict]:
    return {v["ruleId"]: v for v in json.loads(out)["verdicts"]}


def evidence(out: str, kind: str = "legacy") -> dict[str, dict]:
    return {e["key"]: e for e in json.loads(out)["evidence"] if e["kind"] == kind}


# ---------------------------------------------------------------------------
# group 3: parity with drafted acts


def test_a_drafted_act_runs_with_an_untouched_action_adapter(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, [duplicate_act(), token_act()])
    code, out, err = run(home, [change], monkeypatch, capsys)
    assert code == 0, err
    assert {key: v["verdict"] for key, v in verdicts(out).items()} == {"RULE-018": "same", "RULE-001": "same"}
    assert apps.paths("legacy") == apps.paths("modernized")
    assert apps.paths("legacy").count("POST /api/users") == 3 and "GET /api/me" in apps.paths("legacy")


def test_captures_do_not_cross_systems(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    # each system issues its own token and accepts only its own: `same` needs per-system captures
    home, change = workspace(tmp_path, [token_act()])
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 0 and verdicts(out)["RULE-001"]["verdict"] == "same"
    assert apps.modern.tokens == {"tok-modernized-r001": "r001"}


def test_an_override_wins_over_a_drafted_act(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    act = """
        OVERRIDES = {"RULE-018"}
        def perform(client, side, scenario):
            return [client.call("GET", "/api/by-hand")]
    """
    home, change = workspace(tmp_path, [duplicate_act()], adapters={"act.py": act})
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 0 and verdicts(out)["RULE-018"]["verdict"] == "same"
    assert apps.paths("legacy") == ["GET /", "GET /api/by-hand"]  # the probe, then the hand act


def test_a_key_without_a_drafted_act_goes_to_the_adapter(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    hand = {"key": "RULE-028", "hand": "needs a forged token"}
    home, change = workspace(tmp_path, [duplicate_act(), hand], keys=("RULE-018", "RULE-028", "RULE-099"))
    code, _, err = run(home, [change], monkeypatch, capsys)
    assert code == 2 and "adapters/act.py is not filled in" in err  # the shipped stub, asked for RULE-028


def test_an_absolute_url_is_refused_before_any_request(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    bad = duplicate_act("RULE-007")
    bad["steps"][0]["path"] = "http://other.test/x"
    home, change = workspace(tmp_path, [duplicate_act(), bad])
    code, out, err = run(home, [change], monkeypatch, capsys)
    assert code == 2 and out == ""
    assert "RULE-007: step 'owner' is refused" in err and "scheme" not in out
    assert apps.legacy.requests == [] and apps.modern.requests == []


@pytest.mark.parametrize("path", ["//evil.test/x", "api/users", "/a\\b"])
def test_other_paths_that_leave_the_system_are_refused(tmp_path, apps, monkeypatch, capsys, path) -> None:  # noqa: ANN001
    bad = duplicate_act()
    bad["steps"][1]["path"] = path
    home, change = workspace(tmp_path, [bad])
    assert run(home, [change], monkeypatch, capsys)[0] == 2 and apps.legacy.requests == []


def test_a_broken_drafted_act_fails_its_verdict_and_the_run_continues(
    tmp_path, apps, monkeypatch, capsys
) -> None:  # noqa: ANN001
    apps.modern.fail_register = True
    home, change = workspace(tmp_path, [token_act(), {**title_act(), "cases": []}])
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 1
    failed = verdicts(out)["RULE-001"]
    assert failed["verdict"] == "failed"
    assert (
        "modernized" in failed["reason"]
        and "step 'register'" in failed["reason"]
        and "'token'" in failed["reason"]
    )
    assert verdicts(out)["RULE-031"]["verdict"] == "same"


def test_a_reference_nobody_provides_breaks_the_act(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    act = token_act()
    del act["steps"][0]["capture"]
    home, change = workspace(tmp_path, [act])
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 1 and "{{token}}" in verdicts(out)["RULE-001"]["reason"]


def test_the_state_interface_ignores_drafted_acts(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    act = "def perform(client, side, scenario):\n    return None\n"
    home, change = workspace(tmp_path, [duplicate_act()], interface="state", adapters={"act.py": act})
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 0 and verdicts(out)["RULE-018"]["verdict"] == "same"
    assert apps.legacy.requests == []


# -- input cases (D16) ------------------------------------------------------------------------


def test_every_case_runs_on_both_systems(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, [title_act()])
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 0 and verdicts(out)["RULE-031"]["verdict"] == "same"
    lengths = [len(body["title"]) for _, path, body in apps.legacy.requests if path == "/api/articles"]
    assert lengths == [5, 100, 101]
    assert apps.paths("modernized").count("POST /api/articles") == 3


def test_the_port_differs_only_at_the_boundary(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    apps.set_rules("modernized", RULES.replace("LIMIT = 100", "LIMIT = 101"))
    home, change = workspace(tmp_path, [title_act()])
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 1
    reason = verdicts(out)["RULE-031"]["reason"]
    # state is compared first, as for any scenario: the port stored the article legacy rejected
    assert reason.startswith("case over_limit: state.articles: legacy has 0 item(s), modernized 1")
    assert "see app/rules.py:2-3" in reason


def test_no_cases_performs_the_default_run_only(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    apps.set_rules("modernized", RULES.replace("LIMIT = 100", "LIMIT = 101"))
    home, change = workspace(tmp_path, [title_act()])
    code, out, _ = run(home, [change, "--no-cases"], monkeypatch, capsys)
    assert code == 0 and verdicts(out)["RULE-031"]["verdict"] == "same"
    assert apps.paths("legacy").count("POST /api/articles") == 1


def test_a_check_reads_a_case_outcome(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    apps.set_rules("modernized", RULES.replace("LIMIT = 100", "LIMIT = 101"))
    check = """
        def _boundary_moved(legacy, modern):
            old = legacy["cases"]["over_limit"]["responses"][0].status
            new = modern["cases"]["over_limit"]["responses"][0].status
            return (old, new) == (422, 201), "the limit was raised to 101 on purpose"
        CHECKS = {"RULE-031": _boundary_moved}
    """
    home, change = workspace(tmp_path, [title_act()], adapters={"checks.py": check})
    code, out, _ = run(home, [change], monkeypatch, capsys)
    assert code == 0
    assert (verdicts(out)["RULE-031"]["verdict"], verdicts(out)["RULE-031"]["reason"]) == (
        "meets",
        "the limit was raised to 101 on purpose",
    )


def test_a_numeric_parameter_stays_a_number(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    act = {
        "key": "RULE-040",
        "params": {"limit": 20, "tag": "a b"},
        "steps": [
            {
                "id": "list",
                "method": "POST",
                "path": "/api/echo/{{tag}}",
                "json": {"limit": "{{limit}}", "note": "limit={{limit}}", "nested": [{"tag": "{{tag}}"}]},
                "compare": True,
            }
        ],
        "cases": [{"id": "zero", "params": {"limit": 0}}, {"id": "none", "params": {"limit": None}}],
    }
    home, change = workspace(tmp_path, [act])
    assert run(home, [change], monkeypatch, capsys)[0] == 0
    sent = [(path, body) for _, path, body in apps.legacy.requests if path.startswith("/api/echo")]
    assert [path for path, _ in sent] == ["/api/echo/a%20b"] * 3
    assert [body["limit"] for _, body in sent] == [20, 0, None]
    assert [body["note"] for _, body in sent] == ["limit=20", "limit=0", "limit=null"]
    assert sent[0][1]["nested"] == [{"tag": "a b"}]


# ---------------------------------------------------------------------------
# group 4: the legacy-only check


def test_legacy_only_needs_no_port(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    monkeypatch.delenv("DS2_PARITY_MODERN_URL")
    home, change = workspace(tmp_path, [duplicate_act(), token_act()])
    code, out, err = run(home, [change, "--legacy-only", "--run-id", "ev-1"], monkeypatch, capsys)
    assert code == 0, err
    document = json.loads(out)
    assert set(document) == {"evidence"} and [e["kind"] for e in document["evidence"]] == ["legacy", "legacy"]
    entry = evidence(out)["RULE-018"]
    assert (entry["result"], entry["reason"], entry["cases"]) == ("holds", "", [])
    assert (entry["scenarioHash"], entry["runId"]) == ("h-RULE-018", "ev-1") and entry["date"]
    assert apps.modern.requests == []


def test_the_harness_and_ds2_hash_an_act_alike(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    acts = [duplicate_act(), title_act(), {"key": "RULE-028", "hand": "a forged token"}]
    hand = "def perform(client, side, scenario):\n    return [client.call('GET', '/api/x')]\n"
    home, change = workspace(tmp_path, acts, adapters={"act.py": hand})
    code, out, _ = run(home, [change, "--legacy-only"], monkeypatch, capsys)
    assert code == 0
    stored = json.loads((change / "parity" / "acts.json").read_text())["acts"]
    found = evidence(out)
    for key in ("RULE-018", "RULE-031"):
        assert found[key]["actHash"] == act_hash(stored[key]) and len(found[key]["actHash"]) == 64
    assert found["RULE-028"]["actHash"] == "" == act_hash(stored["RULE-028"])
    assert found["RULE-028"]["result"] == "unchecked"


def test_legacy_disagrees_with_the_rule(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    act = duplicate_act(expect=[{"at": "by_email.status", "op": "equals", "value": 409}])
    home, change = workspace(tmp_path, [act, token_act()])
    code, out, err = run(home, [change, "--legacy-only"], monkeypatch, capsys)
    assert code == 1
    assert len(json.loads(out)["evidence"]) == 2  # every entry is still printed
    entry = evidence(out)["RULE-018"]
    assert entry["result"] == "contradicts"
    assert entry["reason"] == "by_email.status equals 409: observed 422"
    assert "RULE-018: legacy contradicts" in err


def test_no_expectation_is_unchecked(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, [duplicate_act(expect=[])])
    code, out, _ = run(home, [change, "--legacy-only"], monkeypatch, capsys)
    assert code == 0 and evidence(out)["RULE-018"]["result"] == "unchecked"


def test_a_missing_capture_is_broken(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    apps.legacy.fail_register = True
    home, change = workspace(tmp_path, [token_act()])
    code, out, _ = run(home, [change, "--legacy-only"], monkeypatch, capsys)
    entry = evidence(out)["RULE-001"]
    assert code == 1 and entry["result"] == "broken"
    assert "capture 'token' found no value at body.user.token (status 500)" in entry["reason"]


def test_only_the_boundary_case_contradicts(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    apps.set_rules("legacy", RULES.replace("LIMIT = 100", "LIMIT = 500"))  # legacy never rejects at 101
    home, change = workspace(tmp_path, [title_act()])
    code, out, _ = run(home, [change, "--legacy-only"], monkeypatch, capsys)
    entry = evidence(out)["RULE-031"]
    assert code == 1 and entry["result"] == "contradicts"
    assert entry["reason"] == "case over_limit: post.status equals 422: observed 201"
    assert [(c["id"], c["result"]) for c in entry["cases"]] == [
        ("at_limit", "holds"),
        ("over_limit", "contradicts"),
    ]


@pytest.mark.parametrize(
    ("expectation", "holds"),
    [
        ({"at": "by_email.status", "op": "in", "value": [409, 422]}, True),
        ({"at": "by_email.status", "op": "in", "value": [200, 201]}, False),
        ({"at": "by_email.status", "op": "equals", "value": 422.0}, True),
        ({"at": "by_email.status", "op": "equals", "value": "422"}, False),
        ({"at": "by_email.body.errors.email", "op": "exists"}, True),
        ({"at": "by_email.body.user", "op": "absent"}, True),
        ({"at": "by_email.body.errors", "op": "absent"}, False),
        ({"at": "by_email.body.errors.email", "op": "contains", "value": "has already been taken"}, True),
        ({"at": "by_email.body.errors", "op": "contains", "value": "email"}, True),
        ({"at": "by_email.body.errors.email[0]", "op": "contains", "value": "missing"}, False),
        ({"at": "by_email.headers.X-Side", "op": "equals", "value": "legacy"}, True),
        ({"at": "owner.body.user.token", "op": "contains", "value": "tok-legacy"}, True),
        ({"at": "state.users", "op": "equals", "value": ["r018@parity.local"]}, True),
        ({"at": "state.users[1]", "op": "exists"}, False),
        ({"at": "state.articles", "op": "equals", "value": []}, True),
    ],
)
def test_every_operator_and_location(tmp_path, apps, monkeypatch, capsys, expectation, holds) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, [duplicate_act(expect=[expectation])])
    code, out, _ = run(home, [change, "--legacy-only"], monkeypatch, capsys)
    assert evidence(out)["RULE-018"]["result"] == ("holds" if holds else "contradicts")
    assert code == (0 if holds else 1)


@pytest.mark.parametrize(
    "expectation",
    [
        {"at": "nowhere.status", "op": "equals", "value": 1},
        {"at": "by_email.status", "op": "matches", "value": 1},
    ],
)
def test_a_malformed_expectation_is_a_setup_error(tmp_path, apps, monkeypatch, capsys, expectation) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, [duplicate_act(expect=[expectation])])
    code, out, err = run(home, [change, "--legacy-only"], monkeypatch, capsys)
    assert code == 2 and out == "" and "RULE-018" in err


def test_long_observed_values_are_cut(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    act = title_act(cases=[], expect=[{"at": "post.body", "op": "equals", "value": "x" * 500}], mutation=None)
    home, change = workspace(tmp_path, [act])
    _, out, _ = run(home, [change, "--legacy-only"], monkeypatch, capsys)
    assert len(evidence(out)["RULE-031"]["reason"]) < 260


# ---------------------------------------------------------------------------
# group 6: the coverage guard


def test_coverage_reports_the_cited_files_lines(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, [duplicate_act()], adapters={"trace.py": TRACE})
    code, out, err = run(home, [change, "--coverage"], monkeypatch, capsys)
    assert code == 0, err
    entry = evidence(out, "coverage")["RULE-018"]
    assert entry["executed"] == {"app/rules.py": [TAKEN_LINE]}  # app/other.py is not cited: dropped
    assert "result" not in entry and entry["actHash"] == evidence(out)["RULE-018"]["actHash"]
    assert evidence(out)["RULE-018"]["result"] == "holds"  # --coverage implies --legacy-only


def test_coverage_is_the_union_over_cases(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(
        tmp_path, [title_act()], adapters={"trace.py": TRACE}, citation="app/rules.py:4-5"
    )
    _, out, _ = run(home, [change, "--coverage"], monkeypatch, capsys)
    assert evidence(out, "coverage")["RULE-031"]["executed"] == {"app/rules.py": [LONG_LINE]}


def test_an_act_that_never_reaches_its_file_reports_nothing(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(
        tmp_path, [token_act()], adapters={"trace.py": TRACE}, citation="app/views.py:1-9"
    )
    _, out, _ = run(home, [change, "--coverage"], monkeypatch, capsys)
    assert evidence(out, "coverage")["RULE-001"]["executed"] == {}


def test_hand_written_acts_are_traced_too(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    call = f"client.call('POST', '/api/users', json={user('h')!r})"
    hand = f"def perform(client, side, scenario):\n    return [{call}]\n"
    home, change = workspace(tmp_path, None, keys=("RULE-050",), adapters={"trace.py": TRACE, "act.py": hand})
    _, out, _ = run(home, [change, "--coverage"], monkeypatch, capsys)
    assert evidence(out, "coverage")["RULE-050"]["executed"] == {"app/rules.py": [TAKEN_LINE]}
    assert evidence(out)["RULE-050"]["result"] == "unchecked"


def test_an_unfilled_trace_adapter_stops_the_run(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, [duplicate_act()])
    code, out, err = run(home, [change, "--coverage"], monkeypatch, capsys)
    assert code == 2 and out == "" and "adapters/trace.py is not filled in" in err


# ---------------------------------------------------------------------------
# group 7: the mutation guard


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mutants(tmp_path, apps, monkeypatch, capsys, acts, **kwargs):  # noqa: ANN001, ANN201
    monkeypatch.setenv("DS2_PARITY_LEGACY_SRC", str(apps.src["legacy"]))
    home, change = workspace(
        tmp_path, acts, adapters={"mutate.py": RELOAD, **kwargs.pop("adapters", {})}, **kwargs
    )
    before = sha(apps.legacy.rules_path)
    code, out, err = run(home, [change, "--mutants"], monkeypatch, capsys)
    assert sha(apps.legacy.rules_path) == before, "the mutated file was not restored"
    return code, out, err


def test_a_mutant_that_moves_the_outcome_is_killed(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    code, out, err = mutants(tmp_path, apps, monkeypatch, capsys, [duplicate_act()])
    assert code == 0, err
    entry = evidence(out, "mutation")["RULE-018"]
    assert entry["result"] == "killed" and "app/rules.py:3" in entry["reason"]
    assert apps.legacy.rules["taken"](None) is False  # legacy serves the restored source again


def test_a_mutant_that_changes_nothing_survives(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    # the act registers duplicates; the mutation flips the title rule it never touches
    act = duplicate_act(mutation={"file": "app/rules.py", "line": LONG_LINE, "before": ">", "after": "<"})
    code, out, _ = mutants(tmp_path, apps, monkeypatch, capsys, [act])
    assert code == 1 and evidence(out, "mutation")["RULE-018"]["result"] == "survived"


def test_a_case_kills_the_mutant(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    # `>` -> `>=` leaves the default run and the 101 case alone and flips only the 100 case
    act = title_act(mutation={"file": "app/rules.py", "line": LONG_LINE, "before": ">", "after": ">="})
    code, out, _ = mutants(tmp_path, apps, monkeypatch, capsys, [act])
    entry = evidence(out, "mutation")["RULE-031"]
    assert code == 0 and entry["result"] == "killed" and "at_limit run" in entry["reason"]


def test_the_same_mutant_survives_without_cases(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    monkeypatch.setenv("DS2_PARITY_LEGACY_SRC", str(apps.src["legacy"]))
    act = title_act(mutation={"file": "app/rules.py", "line": LONG_LINE, "before": ">", "after": ">="})
    home, change = workspace(tmp_path, [act], adapters={"mutate.py": RELOAD})
    _, out, _ = run(home, [change, "--mutants", "--no-cases"], monkeypatch, capsys)
    assert evidence(out, "mutation")["RULE-031"]["result"] == "survived"


def test_an_act_without_a_mutation_gets_no_entry(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    code, out, _ = mutants(tmp_path, apps, monkeypatch, capsys, [token_act()])
    assert code == 0 and evidence(out, "mutation") == {} and "RULE-001" in evidence(out)


def test_source_that_moved_under_the_mutation_is_invalid(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    apps.set_rules("legacy", RULES.replace("is not None", "!= None"))
    code, out, _ = mutants(tmp_path, apps, monkeypatch, capsys, [duplicate_act()])
    entry = evidence(out, "mutation")["RULE-018"]
    assert code == 0 and entry["result"] == "invalid"
    assert "app/rules.py:3 no longer holds 'is not None' exactly once" in entry["reason"]


@pytest.mark.parametrize("file", ["../modernized_src/app/rules.py", "app/missing.py"])
def test_a_mutation_outside_the_source_directory_is_invalid(
    tmp_path, apps, monkeypatch, capsys, file
) -> None:  # noqa: ANN001
    act = duplicate_act()
    act["mutation"]["file"] = file
    before = sha(apps.modern.rules_path)
    _, out, _ = mutants(tmp_path, apps, monkeypatch, capsys, [act])
    assert (
        evidence(out, "mutation")["RULE-018"]["result"] == "invalid" and sha(apps.modern.rules_path) == before
    )


DOWN_WHILE_MUTATED = """
    import os, pathlib, urllib.request
    BASE = os.environ["DS2_PARITY_LEGACY_URL"]
    SRC = pathlib.Path(os.environ["DS2_PARITY_LEGACY_SRC"]) / "app" / "rules.py"
    def post(path):
        urllib.request.urlopen(urllib.request.Request(BASE + path, data=b"", method="POST")).read()
    def reload(side):
        post("/__up")
        post("/__reload")
        if "is None" in SRC.read_text():  # the mutant "crashes" legacy: it stops answering
            post("/__down")
"""


def test_legacy_going_away_under_a_mutant_is_invalid_and_restored(
    tmp_path, apps, monkeypatch, capsys
) -> None:  # noqa: ANN001
    acts = [duplicate_act(), token_act("RULE-002")]
    code, out, err = mutants(
        tmp_path, apps, monkeypatch, capsys, acts, adapters={"mutate.py": DOWN_WHILE_MUTATED}
    )
    assert code == 0, err
    assert evidence(out, "mutation")["RULE-018"]["result"] == "invalid"
    assert evidence(out)["RULE-002"]["result"] == "holds"  # legacy was reloaded before the next scenario


def test_mutants_need_the_source_directory(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, [duplicate_act()], adapters={"mutate.py": RELOAD})
    before = sha(apps.legacy.rules_path)
    code, out, err = run(home, [change, "--mutants"], monkeypatch, capsys)
    assert code == 2 and out == "" and "DS2_PARITY_LEGACY_SRC" in err
    assert sha(apps.legacy.rules_path) == before and apps.legacy.requests == []


def test_an_unfilled_reload_adapter_is_a_setup_error_and_restores(
    tmp_path, apps, monkeypatch, capsys
) -> None:  # noqa: ANN001
    monkeypatch.setenv("DS2_PARITY_LEGACY_SRC", str(apps.src["legacy"]))
    home, change = workspace(tmp_path, [duplicate_act()])
    before = sha(apps.legacy.rules_path)
    code, out, err = run(home, [change, "--mutants"], monkeypatch, capsys)
    assert code == 2 and out == "" and "adapters/mutate.py is not filled in" in err
    assert sha(apps.legacy.rules_path) == before


def test_a_file_that_cannot_be_restored_stops_the_run(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    clobber = (
        RELOAD
        + """
    import pathlib
    _reload = reload
    def reload(side):  # something else rewrites the file while the mutant is in
        path = pathlib.Path(os.environ["DS2_PARITY_LEGACY_SRC"]) / "app" / "rules.py"
        if "is None" in path.read_text():
            path.chmod(0o444)
        _reload(side)
    """
    )
    monkeypatch.setenv("DS2_PARITY_LEGACY_SRC", str(apps.src["legacy"]))
    home, change = workspace(tmp_path, [duplicate_act()], adapters={"mutate.py": clobber})
    code, out, err = run(home, [change, "--mutants"], monkeypatch, capsys)
    apps.legacy.rules_path.chmod(0o644)
    assert code == 2 and out == "" and "could not restore" in err and "rules.py" in err


def test_all_three_kinds_come_out_of_one_run(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    monkeypatch.setenv("DS2_PARITY_LEGACY_SRC", str(apps.src["legacy"]))
    home, change = workspace(tmp_path, [duplicate_act()], adapters={"mutate.py": RELOAD, "trace.py": TRACE})
    code, out, _ = run(home, [change, "--coverage", "--mutants"], monkeypatch, capsys)
    assert code == 0 and [e["kind"] for e in json.loads(out)["evidence"]] == [
        "legacy",
        "coverage",
        "mutation",
    ]
    # the mutated re-run is not traced into the coverage entry
    assert evidence(out, "coverage")["RULE-018"]["executed"] == {"app/rules.py": [TAKEN_LINE]}


def test_the_readmes_trace_adapter_example_works(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    readme = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")
    after = readme.split("<!-- trace-adapter-example -->", 1)[1]
    example = after.split("```python\n", 1)[1].split("```", 1)[0]
    home, change = workspace(tmp_path, [duplicate_act()], adapters={"trace.py": example})
    code, out, err = run(home, [change, "--coverage"], monkeypatch, capsys)
    assert code == 0, err
    assert evidence(out, "coverage")["RULE-018"]["executed"] == {"app/rules.py": [TAKEN_LINE]}


# ---------------------------------------------------------------------------
# found by verification: hand keys, overrides, and a reload that fails under a mutant


def test_a_key_with_no_act_is_unchecked_and_the_run_goes_on(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    # the shipped act.py stub: a hand entry and a key with no entry must not cost the others' evidence
    hand = {"key": "RULE-028", "hand": "needs a forged token"}
    home, change = workspace(tmp_path, [duplicate_act(), hand], keys=("RULE-018", "RULE-028", "RULE-099"))
    code, out, err = run(home, [change, "--legacy-only"], monkeypatch, capsys)
    assert code == 0, err
    found = evidence(out)
    assert found["RULE-018"]["result"] == "holds"
    for key in ("RULE-028", "RULE-099"):
        assert found[key]["result"] == "unchecked" and found[key]["reason"].startswith("no act ran:")
        assert "act.py" in found[key]["reason"] and found[key]["actHash"] == ""


def test_an_adapter_that_really_breaks_is_still_a_setup_error(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    broken = "def perform(client, side, scenario):\n    raise RuntimeError('boom')\n"
    home, change = workspace(tmp_path, None, keys=("RULE-050",), adapters={"act.py": broken})
    code, out, err = run(home, [change, "--legacy-only"], monkeypatch, capsys)
    assert code == 2 and out == "" and "adapters/act.py raised on RULE-050" in err


def test_evidence_for_an_overridden_key_carries_the_stored_acts_hash(
    tmp_path, apps, monkeypatch, capsys
) -> None:  # noqa: ANN001
    by_hand = "OVERRIDES = {'RULE-018'}\n\n"
    by_hand += "def perform(client, side, scenario):\n    return [client.call('GET', '/x')]\n"
    home, change = workspace(tmp_path, [duplicate_act()], adapters={"act.py": by_hand, "trace.py": TRACE})
    code, out, _ = run(home, [change, "--coverage"], monkeypatch, capsys)
    stored = json.loads((change / "parity" / "acts.json").read_text())["acts"]["RULE-018"]
    assert code == 0
    for kind in ("legacy", "coverage"):
        assert evidence(out, kind)["RULE-018"]["actHash"] == act_hash(stored)  # ds2 can call it current
    assert evidence(out)["RULE-018"]["result"] == "unchecked"  # a hand act has no drafted expectations
    assert apps.paths("legacy") == ["GET /", "GET /x"]


RELOAD_FAILS_WHEN_MUTATED = (
    RELOAD
    + """
    import pathlib
    _reload = reload
    def reload(side):
        path = pathlib.Path(os.environ["DS2_PARITY_LEGACY_SRC"]) / "app" / "rules.py"
        if "is None" in path.read_text():
            raise TimeoutError("legacy did not start within 30 s")
        _reload(side)
"""
)


def test_a_reload_that_fails_under_the_mutant_is_invalid(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    acts = [duplicate_act(), token_act("RULE-002")]
    code, out, err = mutants(
        tmp_path, apps, monkeypatch, capsys, acts, adapters={"mutate.py": RELOAD_FAILS_WHEN_MUTATED}
    )
    assert code == 0, err
    entry = evidence(out, "mutation")["RULE-018"]
    assert entry["result"] == "invalid" and "did not come back" in entry["reason"]
    assert evidence(out)["RULE-002"]["result"] == "holds"


# ---------------------------------------------------------------------------
# add-database-reset-and-act-checks 2 (D1): the read adapter under --legacy-only

SHIPPED_READ = harness_files("http")["adapters/read_db.py"]


def test_the_legacy_only_check_runs_with_the_shipped_reader(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, [duplicate_act(), title_act()], adapters={"read_db.py": SHIPPED_READ})
    code, out, err = run(home, [change, "--legacy-only"], monkeypatch, capsys)
    assert code == 0, err
    assert {key: e["result"] for key, e in evidence(out).items()} == {
        "RULE-018": "holds",
        "RULE-031": "holds",
    }


def test_the_legacy_only_check_runs_with_no_reader_at_all(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, [duplicate_act()])
    (home / "adapters" / "read_db.py").unlink()
    code, out, err = run(home, [change, "--legacy-only"], monkeypatch, capsys)
    assert code == 0, err
    assert evidence(out)["RULE-018"]["result"] == "holds"


def test_an_act_that_reads_state_still_needs_the_reader(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    reads = title_act(
        cases=[{"id": "c", "params": {"title": "x"}, "expect": [{"at": "state.articles", "op": "exists"}]}]
    )
    home, change = workspace(tmp_path, [duplicate_act(), reads], adapters={"read_db.py": SHIPPED_READ})
    code, out, err = run(home, [change, "--legacy-only"], monkeypatch, capsys)
    assert code == 2 and out == ""
    assert "adapters/read_db.py is not filled in, and RULE-031 expects database state" in err


def test_parity_mode_still_needs_the_reader(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    home, change = workspace(tmp_path, [duplicate_act()], adapters={"read_db.py": SHIPPED_READ})
    code, out, err = run(home, [change], monkeypatch, capsys)
    assert code == 2 and out == "" and "adapters/read_db.py is not filled in" in err
    (home / "adapters" / "read_db.py").unlink()
    code, out, err = run(home, [change], monkeypatch, capsys)
    assert code == 2 and "adapters/read_db.py is missing" in err


def test_a_missing_reader_names_the_act_that_reads_state(tmp_path, apps, monkeypatch, capsys) -> None:  # noqa: ANN001
    reads = title_act(cases=[], expect=[{"at": "state.articles", "op": "exists"}])
    home_dir, change = workspace(tmp_path, [reads])
    (home_dir / "adapters" / "read_db.py").unlink()
    code, out, err = run(home_dir, [change, "--legacy-only"], monkeypatch, capsys)
    assert code == 2 and "read_db.py is missing, and RULE-031 expects database state" in err
