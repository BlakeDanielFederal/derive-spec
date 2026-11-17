"""Acts for derive-article-authoring-and-ownership (every key is HTTP-observable).

Legacy renders its debug exception page as the body of a 400/404/500; only the status of
those answers is compared (the port answers the same status with its own error body). The
database state after each act is compared by the harness as well.
"""
from _http import auth, create_article, signed_up


def _r(response):
    status, body = response
    return [status, body] if status < 400 or status in (401, 422) else [status]


def _put(client, token, slug, article):
    return client.call("PUT", f"/api/articles/{slug}", json={"article": article}, headers=auth(token))


def rule_001(client, side, scenario):
    a = signed_up(client, 1)
    return [
        _r(create_article(client, a, title="Hello World Again", tags=[])),
        _r(create_article(client, a, title="Ünïcödé — Straße & ½ !!_x_", tags=[])),
        _r(create_article(client, a, title="  --Foo__Bar--  ", tags=[])),
        _r(_put(client, a, "hello-world-again", {"title": "New Title"})),
        _r(client.call("GET", "/api/articles/hello-world-again", headers=auth(a))),  # old slug is gone
        _r(client.call("GET", "/api/articles/new-title", headers=auth(a))),
    ]


def rule_005(client, side, scenario):
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    create_article(client, a, title="Mine", tags=["t"])
    return [
        _r(_put(client, b, "mine", {"title": "Hijack", "body": "x"})),
        _r(client.call("PATCH", "/api/articles/mine", json={"article": {"body": "x"}}, headers=auth(b))),
        _r(client.call("PUT", "/api/articles/mine", json={"article": {"body": "x"}})),
        _r(_put(client, a, "mine", {"body": "new body", "description": "d2"})),
        _r(_put(client, a, "mine", {"body": ""})),
        _r(_put(client, a, "mine", {"tagList": ["x"]})),  # legacy: unknown attribute, 500
        _r(client.call("PUT", "/api/articles/mine", json={}, headers=auth(a))),  # missing article: 400
        _r(client.call("PUT", "/api/articles/mine", json={"body": "wrapped"}, headers=auth(a))),
    ]


def rule_013(client, side, scenario):
    a = signed_up(client, 1)
    create_article(client, a, title="First", tags=[])
    create_article(client, a, title="Second", tags=["x"])
    return [
        _r(client.call("GET", "/api/articles/second", headers=auth(a))),
        _r(client.call("GET", "/api/articles/second")),  # show requires a token too
        _r(_put(client, a, "first", {"body": "changed"})),
        _r(client.call("GET", "/api/articles/nope", headers=auth(a))),
        _r(_put(client, a, "nope", {"title": "X"})),
        _r(client.call("DELETE", "/api/articles/nope", headers=auth(a))),
    ]


def rule_023(client, side, scenario):
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    create_article(client, a, title="Mine", tags=["t"])
    create_article(client, a, title="Kept", tags=["t"])
    return [
        _r(client.call("DELETE", "/api/articles/mine", headers=auth(b))),
        _r(client.call("DELETE", "/api/articles/mine")),
        _r(client.call("DELETE", "/api/articles/mine", headers=auth(a))),
        _r(client.call("GET", "/api/articles/mine", headers=auth(a))),
    ]


def rule_025(client, side, scenario):
    a = signed_up(client, 1)
    return [
        _r(create_article(client, a, title="How to train your dragon", tags=["dragons", "training"])),
        _r(create_article(client, a, title="How to train your dragon", tags=[])),  # title taken
        _r(create_article(client, a, title="", description="", body="", tags=[])),
        _r(client.call("POST", "/api/articles", json={}, headers=auth(a))),
        _r(client.call("POST", "/api/articles", json={"article": {}}, headers=auth(a))),
        _r(client.call("POST", "/api/articles", json={"article": "str"}, headers=auth(a))),
        _r(create_article(client, a, title="No Tags")),  # saved, then sync_tags(nil) raises
        _r(client.call("POST", "/api/articles", json={"title": "Wrapped", "description": "d", "body": "b",
                                                       "tagList": ["x"]}, headers=auth(a))),
        _r(client.call("POST", "/api/articles", json={"article": {"title": "x"}})),  # no token
    ]


def rule_030(client, side, scenario):
    a = signed_up(client, 1)
    return [
        _r(create_article(client, a, title="One", tags=["dragons", "angular"])),
        _r(create_article(client, a, title="Two", tags=["dragons", "new", 5, True, None, "dragons"])),
        _r(create_article(client, a, title="Three", tags="notarray")),
    ]


def rule_043(client, side, scenario):
    a = signed_up(client, 1)
    create_article(client, a, title="Gone", tags=["t"])
    return [
        _r(client.call("DELETE", "/api/articles/gone", headers=auth(a))),
        _r(client.call("GET", "/api/articles/gone", headers=auth(a))),
    ]


def rule_044(client, side, scenario):
    a = signed_up(client, 1)
    created = create_article(client, a, title="Stamped", tags=[])
    updated = _put(client, a, "stamped", {"body": "later"})
    same = _put(client, a, "stamped", {"body": "later"})
    out = [_r(created), _r(updated), _r(same)]
    try:
        c, u, s = created[1]["article"], updated[1]["article"], same[1]["article"]
        out.append([c["created_at"] == c["updated_at"], u["created_at"] == c["created_at"],
                    u["updated_at"] > c["updated_at"], s["updated_at"] == u["updated_at"]])
    except (TypeError, KeyError):
        out.append(None)
    return out


def rule_049(client, side, scenario):
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    create_article(client, a, title="Owned", tags=[])
    return [
        _r(_put(client, a, "owned", {"description": "by owner"})),
        _r(_put(client, b, "owned", {"description": "by other"})),
        _r(client.call("DELETE", "/api/articles/owned", headers=auth(b))),
    ]


def rule_067(client, side, scenario):
    a = signed_up(client, 1)
    create_article(client, a, title="Same Title", tags=[])
    create_article(client, a, title="Other", tags=[])
    return [
        _r(_put(client, a, "other", {"title": "Same Title"})),
        _r(client.call("GET", "/api/articles/same-title", headers=auth(a))),  # the first one
        _r(create_article(client, a, title="!!!", tags=[])),  # empty slug
    ]


ACTS = {
    "RULE-001": rule_001,
    "RULE-005": rule_005,
    "RULE-013": rule_013,
    "RULE-023": rule_023,
    "RULE-025": rule_025,
    "RULE-030": rule_030,
    "RULE-043": rule_043,
    "RULE-044": rule_044,
    "RULE-049": rule_049,
    "RULE-067": rule_067,
}
