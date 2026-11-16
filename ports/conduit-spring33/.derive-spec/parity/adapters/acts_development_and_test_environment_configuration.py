"""Acts for derive-development-and-test-environment-configuration (HTTP-observable keys).

Legacy on :3000 runs in development. These keys are development behavior, so they are compared
against the port booted with the dev profile, not the default profile on :8080:

    java -jar build/libs/conduit-0.1.0.jar --spring.profiles.active=dev --server.port=8081
    DS2_PARITY_MODERN_URL=http://localhost:8081 scripts/parity.sh \
        openspec/changes/derive-development-and-test-environment-configuration

RULE-073  Server-Timing header on every answer, and the detailed (debug) error report.
RULE-074  without tmp/caching-dev.txt (legacy has none) static files are served with no
          2-day Cache-Control.

No action (not HTTP-observable): RULE-041 code reloading, RULE-018 pending migrations (none
are pending on either side), RULE-075 mail errors / deprecation logging, and the test-
environment keys RULE-062, RULE-063, RULE-004, RULE-080, RULE-081 (no system under the
harness runs the test environment). JUnit covers each (see tests/test-plan.md).
"""


def _report(client, method, path):
    # An API client's Accept header: legacy renders its HTML debug page to a request that sends
    # no Accept header at all (the port always answers with the API-format report).
    status, body = client.call(method, path, headers={"Accept": "application/json"})
    timing = "server-timing" in client.last_headers
    if not isinstance(body, dict):
        return [status, timing, body]
    traces = body.get("traces") or {}
    return [status, timing, sorted(body), body.get("status"), body.get("error"), body.get("exception"),
            sorted(traces), bool(traces.get("Full Trace"))]


def rule_073(client, side, scenario):
    status, _ = client.call("GET", "/api/tags")
    out = [[status, "server-timing" in client.last_headers]]
    out.append(_report(client, "GET", "/no/such/route"))   # routing error
    out.append(_report(client, "DELETE", "/api/tags"))     # verb not routed
    out.append(_report(client, "GET", "/api/profiles/nobody"))  # NoMethodError on nil -> 500
    return out


def rule_074(client, side, scenario):
    status, body = client.call("GET", "/robots.txt")
    cache = client.last_headers.get("cache-control", "")
    return [[status, body, "max-age=172800" in cache, "public" in cache]]


ACTS = {"RULE-073": rule_073, "RULE-074": rule_074}
