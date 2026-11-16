"""Acts for derive-production-runtime-configuration (HTTP-observable keys).

Legacy on :3000 runs in development, the port on :8080 in its default (production-like)
profile, so only behavior both environments share is compared here.

RULE-076  every request gets a request id - the one sent in X-Request-Id, cleaned to
          [A-Za-z0-9_-@] and cut to 255 characters, or a fresh UUID - echoed in the
          X-Request-Id response header; it is the tag on every log line of the request.

No action (not HTTP-observable, or production-only while legacy runs development):
  RULE-035 eager loading / no reload, RULE-058 generic error body (legacy :3000 shows the
  development debug report), RULE-059 static files opt-in (legacy development always serves
  public/), RULE-060 upload storage, RULE-061 schema dump, RULE-064 log parameter filtering,
  RULE-077 i18n fallback / mailer caching, RULE-078 deprecations and log formatter,
  RULE-079 log destination. JUnit covers each (see tests/test-plan.md).
"""
import re

UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def _request_id(client, sent):
    headers = {} if sent is None else {"X-Request-Id": sent}
    status, _ = client.call("GET", "/api/tags", headers=headers)
    return status, client.last_headers.get("x-request-id")


def rule_076(client, side, scenario):
    out = []
    for sent in ("parity-req-123", "a b!c#d@e_f-g", "!!!", "x" * 300):
        status, echoed = _request_id(client, sent)
        out.append([status, echoed])
    status, generated = _request_id(client, None)
    out.append([status, bool(generated and UUID.match(generated))])
    # the id is kept on an error answer too
    client.call("GET", "/no/such/route", headers={"X-Request-Id": "on-error-1"})
    out.append(["404 id", client.last_headers.get("x-request-id")])
    return out


ACTS = {"RULE-076": rule_076}
