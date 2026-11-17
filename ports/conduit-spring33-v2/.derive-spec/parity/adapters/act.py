"""Parity adapter - the action seam (operator-owned; filled in by hand).

Every rule with a drafted act in parity/acts.json is performed by the harness
itself. OVERRIDES lists the keys acted by hand here instead.

RULE-023 (hand act): the drafted note says a comment id cannot be captured over
HTTP because the comment JSON omits it. The create response's Location header
(".../comments/<id>") carries it, so this override reads the id from there: a
second user's delete of the comment, then the author's own delete, then the list.

RULE-012: the drafted act creates its article without "tagList"; legacy answers
that create with 500 (sync_tags(nil)), so the act never reaches the ownership
check it is about. This override is the same act with "tagList": [] and returns
the two update responses the rule is about.
"""

OVERRIDES: set = {"RULE-023"}  # RULE-012 fixed in its drafted act (create now sends "tagList": [])

_PW = "r006pass"


def _login(client, name):
    client.call("POST", "/api/users", json={"user": {"username": name, "email": f"{name}@example.com", "password": _PW}})
    status, body = client.call("POST", "/api/auth/login", json={"email": f"{name}@example.com", "password": _PW})
    return body.get("token") if isinstance(body, dict) else None


def _rule_012(client):
    owner = _login(client, "r006a")
    other = _login(client, "r006b")
    _, created = client.call(
        "POST", "/api/articles",
        json={"article": {"title": "r006 owned article", "description": "d", "body": "b", "tagList": []}},
        headers={"Authorization": f"Bearer {owner}"})
    slug = created["article"]["slug"] if isinstance(created, dict) and "article" in created else "missing"
    by_other = client.call("PUT", f"/api/articles/{slug}", json={"article": {"body": "hijacked"}},
                           headers={"Authorization": f"Bearer {other}"})
    by_owner = client.call("PUT", f"/api/articles/{slug}", json={"article": {"body": "edited by owner"}},
                           headers={"Authorization": f"Bearer {owner}"})
    return [list(by_other), [by_owner[0], (by_owner[1] or {}).get("article", {}).get("body")]]


def _rule_023(client):
    author = _login(client, "r023a")
    other = _login(client, "r023b")
    client.call("POST", "/api/articles",
                json={"article": {"title": "r023 article", "description": "d", "body": "b", "tagList": []}},
                headers={"Authorization": f"Token {author}"})
    created = client.call("POST", "/api/articles/r023-article/comments", json={"body": "r023 comment"},
                          headers={"Authorization": f"Token {author}"})
    comment_id = (client.last_headers.get("location") or "/missing").rstrip("/").rsplit("/", 1)[-1]
    path = f"/api/articles/r023-article/comments/{comment_id}"
    by_other = client.call("DELETE", path, headers={"Authorization": f"Token {other}"})
    by_author = client.call("DELETE", path, headers={"Authorization": f"Token {author}"})
    again = client.call("DELETE", path, headers={"Authorization": f"Token {author}"})
    listed = client.call("GET", "/api/articles/r023-article/comments", headers={"Authorization": f"Token {author}"})
    return [created[0], by_other[0], by_author[0], again[0], list(listed)]


def perform(client, side, scenario):  # noqa: ANN001
    if scenario["key"] == "RULE-012":
        return _rule_012(client)
    if scenario["key"] == "RULE-023":
        return _rule_023(client)
    raise NotImplementedError(f"no hand action for {scenario['key']}")
