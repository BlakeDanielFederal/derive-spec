"""Acts for derive-article-discovery-and-presentation (every key is HTTP-observable).

Legacy renders its debug exception page as the body of a 400/404/500; only the status of
those answers is compared. Every ArticlesController action requires a token, so the listing
and the feed are read with one; the anonymous listing (401) is the deferred check of the
authentication change.
"""
from _http import auth, create_article, signed_up


def _r(response):
    status, body = response
    return [status, body] if status < 400 or status in (401, 422) else [status]


def _get(client, token, path):
    return _r(client.call("GET", path, headers=auth(token)))


def rule_002(client, side, scenario):
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    c = signed_up(client, 3)
    create_article(client, a, title="Shown", tags=["dragons", "angular"])
    create_article(client, a, title="Plain", tags=[])
    return [
        _r(client.call("POST", "/api/articles/shown/favorite", headers=auth(b))),  # viewer favorited
        _r(client.call("POST", "/api/articles/shown/favorite", headers=auth(c))),
        _get(client, b, "/api/articles/shown"),   # favorited true, count 2
        _get(client, a, "/api/articles/shown"),   # favorited false
        _get(client, b, "/api/articles"),         # listing: no viewer, favorited false everywhere
        _get(client, b, "/api/articles/plain"),
    ]


def rule_050(client, side, scenario):
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    c = signed_up(client, 3)
    create_article(client, a, title="By One", tags=[])
    create_article(client, b, title="By Two", tags=["t"])
    create_article(client, b, title="By Two Again", tags=[])
    create_article(client, c, title="By Three", tags=[])
    client.call("POST", "/api/profiles/user1/follow", headers=auth(b))  # user2 follows user1
    client.call("POST", "/api/profiles/user3/follow", headers=auth(a))  # user1 follows user3
    return [
        _get(client, a, "/api/articles/feed"),   # user1.followers = [user2]: user2's articles
        _get(client, b, "/api/articles/feed"),   # nobody follows user2: empty
        _get(client, c, "/api/articles/feed"),   # user3.followers = [user1]
        _get(client, a, "/api/articles/feed?offset=0&limit=1"),  # never paged
        _r(client.call("GET", "/api/articles/feed")),
    ]


def rule_051(client, side, scenario):
    a = signed_up(client, 1)
    for title in ("First", "Second", "Third", "Fourth"):
        create_article(client, a, title=title, tags=[])
    out = [_r(client.call("GET", "/api/articles"))]  # deferred auth check: 401 without a token
    for q in ("", "?offset=1&limit=2", "?offset=0&limit=0", "?limit=1", "?offset=2",
              "?offset=&limit=1", "?offset=abc&limit=1", "?offset=-1&limit=2", "?offset=1&limit=-1",
              "?offset=0&limit=010", "?offset=0&limit=abc", "?offset=0&limit=1.5",
              "?limit=1&offset=0&limit=3", ".json"):
        out.append(_get(client, a, "/api/articles" + q))
    return out


def rule_055(client, side, scenario):
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    signed_up(client, 3)
    create_article(client, a, title="Dragons", tags=["dragons", "Fantasy"])
    create_article(client, a, title="Angular", tags=["angular"])
    create_article(client, b, title="Doubled", tags=["dup", "dup"])
    client.call("POST", "/api/articles/dragons/favorite", headers=auth(b))
    client.call("POST", "/api/articles/doubled/favorite", headers=auth(b))
    client.call("POST", "/api/articles/doubled/favorite", headers=auth(a))
    out = []
    for q in ("tag=dragons", "tag=drag", "tag=fantasy", "tag=Fantasy", "tag=dup", "tag=dup&offset=1&limit=5",
              "author=user1", "author=USER1", "author=user", "favorited=user2", "favorited=user1",
              "favorited=nobody", "tag=dup&author=user2", "author=user1&favorited=user2",
              "author=user2&favorited=user2", "tag=dragons&favorited=user2", "tag=&author="):
        out.append(_get(client, a, "/api/articles?" + q))
    return out


def rule_069(client, side, scenario):
    a = signed_up(client, 1)
    create_article(client, a, title="One", tags=["zeta", "alpha", "Beta"])
    create_article(client, a, title="Two", tags=["beta", "alpha", "_x", "10"])
    return [
        _r(client.call("GET", "/api/tags")),
        _r(client.call("GET", "/api/tags", headers=auth(a))),
        _r(client.call("GET", "/api/tags", headers={"Authorization": "Token garbage"})),
    ]


ACTS = {
    "RULE-002": rule_002,
    "RULE-050": rule_050,
    "RULE-051": rule_051,
    "RULE-055": rule_055,
    "RULE-069": rule_069,
}
