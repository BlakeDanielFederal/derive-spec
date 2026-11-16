"""Acts for derive-article-favorites (every key is HTTP-observable).

An unknown slug raises in legacy (nil.favorite, 500); only the status of a 400/404/500 is
compared. The articles_users rows after each act are compared by the harness as well.
"""
from _http import auth, create_article, signed_up


def _r(response):
    status, body = response
    return [status, body] if status < 400 or status in (401, 422) else [status]


def _fav(client, token, method, slug="liked", suffix=""):
    return _r(client.call(method, f"/api/articles/{slug}/favorite{suffix}", headers=auth(token)))


def rule_026(client, side, scenario):
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    create_article(client, a, title="Liked", tags=["t"])
    return [
        _fav(client, b, "POST"),
        _fav(client, b, "DELETE"),
        _fav(client, b, "POST", slug="nope"),
        _fav(client, b, "DELETE", slug="nope"),
        _r(client.call("POST", "/api/articles/liked/favorite")),
        _r(client.call("DELETE", "/api/articles/liked/favorite")),
    ]


def rule_031(client, side, scenario):
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    create_article(client, a, title="Liked", tags=[])
    return [
        _fav(client, b, "POST"),
        _fav(client, b, "POST"),   # already included: no second row
        _fav(client, a, "POST"),   # the author may favorite too
        _r(client.call("GET", "/api/articles/liked", headers=auth(b))),
    ]


def rule_032(client, side, scenario):
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    create_article(client, a, title="Liked", tags=[])
    return [
        _fav(client, b, "DELETE"),  # never favorited: no-op, article returned
        _fav(client, a, "POST"),
        _fav(client, b, "POST"),
        _fav(client, b, "DELETE"),
        _fav(client, b, "DELETE"),
    ]


def rule_036(client, side, scenario):
    a = signed_up(client, 1)
    create_article(client, a, title="Liked", tags=[])
    return [
        _fav(client, a, "POST"),
        _fav(client, a, "POST", suffix=".json"),
        _fav(client, a, "GET"),     # not routed: 404
        _fav(client, a, "PUT"),     # not routed: 404
        _fav(client, a, "DELETE"),
        _fav(client, a, "DELETE", suffix=".json"),
        _r(client.call("GET", "/api/articles/liked", headers=auth(a))),
    ]


ACTS = {
    "RULE-026": rule_026,
    "RULE-031": rule_031,
    "RULE-032": rule_032,
    "RULE-036": rule_036,
}
