"""Acts for derive-ruby-on-rails-realworld-example-app-setup (HTTP-observable keys)."""
from _http import user


def rule_009(client, side, scenario):
    # Registration with each required field blank: every one is rejected, nothing saved.
    out = []
    for field in ("username", "email", "password"):
        u = user(9)
        u[field] = ""
        out.append(list(client.call("POST", "/api/users", json={"user": u})))
    return out


ACTS = {"RULE-009": rule_009}
