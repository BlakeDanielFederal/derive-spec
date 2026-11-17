"""Parity adapter - the action seam (operator-owned; filled in by hand).

Drafted acts in parity/acts.json run in the harness itself. OVERRIDES are the keys
whose drafted act is wrong for legacy; each is corrected in the target's
parity/acts.json after handoff, and acted here by hand meanwhile:

- RULE-028: the drafted act reads the comment id from the comment list, but legacy's
  comment JSON hides `id`; the id is in the create response's Location header.
- RULE-030: the owner's update sends `tagList`, which legacy always answers 500, so
  the act never reaches the ownership check; update without tagList.
- RULE-045: the comment is posted with the viewer's token and the act then expects the
  article's author as the comment's author; post it with the author's token.
"""

OVERRIDES: set = {"RULE-028"}  # RULE-030/045 fixed in their drafted acts; 028 needs the Location header
_PW = "pw-r003"


def _user(client, name):
    client.call("POST", "/api/users", json={"user": {"username": name, "email": f"{name}@example.com", "password": _PW}})
    _, body = client.call("POST", "/api/auth/login", json={"email": f"{name}@example.com", "password": _PW})
    return {"Authorization": f"Bearer {body.get('token') if isinstance(body, dict) else ''}"}


def _article(client, auth, title):
    _, body = client.call("POST", "/api/articles", json={"article": {"title": title, "description": "d", "body": "b", "tagList": []}}, headers=auth)
    return body["article"]["slug"] if isinstance(body, dict) and "article" in body else "missing"


def _rule_028(client):
    a, b = _user(client, "r003a"), _user(client, "r003b")
    slug = _article(client, a, "r003 article")
    created = client.call("POST", f"/api/articles/{slug}/comments", json={"body": "r003 comment"}, headers=b)
    cid = client.last_headers.get("location", "").rstrip("/").rsplit("/", 1)[-1] or "missing"
    by_other = client.call("DELETE", f"/api/articles/{slug}/comments/{cid}", headers=a)
    by_owner = client.call("DELETE", f"/api/articles/{slug}/comments/{cid}", headers=b)
    return [created[0], by_other[0], by_owner[0]]


def _rule_030(client):
    a, b = _user(client, "r005a"), _user(client, "r005b")
    slug = _article(client, a, "r005 article")
    other = client.call("PUT", f"/api/articles/{slug}", json={"article": {"body": "changed by b"}}, headers=b)
    owner = client.call("PUT", f"/api/articles/{slug}", json={"article": {"body": "changed by a"}}, headers=a)
    return [list(other), [owner[0], (owner[1] or {}).get("article", {}).get("body")]]


def _rule_045(client):
    author = _user(client, "r003author")
    _user(client, "r003viewer")
    slug = _article(client, author, "r003 article")
    status, body = client.call("POST", f"/api/articles/{slug}/comments", json={"body": "comment r003"}, headers=author)
    body = body if isinstance(body, dict) else {}
    return [status, sorted(body), (body.get("author") or {}).get("username"), body.get("following")]


def perform(client, side, scenario):  # noqa: ANN001
    return {"RULE-028": _rule_028, "RULE-030": _rule_030, "RULE-045": _rule_045}[scenario["key"]](client)
