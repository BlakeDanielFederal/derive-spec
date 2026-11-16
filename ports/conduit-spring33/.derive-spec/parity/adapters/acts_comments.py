"""Acts for derive-comments (every key is HTTP-observable).

Legacy renders its debug exception page as the body of a 400/404/500; only the status of
those answers is compared. The Location header of a created comment is not visible to the
harness (the JUnit tests cover it). Acts never delete the newest comment and then create
another: SQLite would reuse its id, PostgreSQL would not.
"""
from _http import auth, create_article, signed_up


def _r(response):
    status, body = response
    return [status, body] if status < 400 or status in (401, 422) else [status]


def _post(client, token, body, slug="post"):
    return _r(client.call("POST", f"/api/articles/{slug}/comments", json=body, headers=auth(token)))


def rule_003(client, side, scenario):
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    create_article(client, a, title="Post", tags=[])
    client.call("POST", "/api/profiles/user1/follow", headers=auth(b))  # user2 follows user1
    out = [
        _post(client, a, {"body": "by author, no self-follow"}),
        _post(client, b, {"body": "by follower"}),
    ]
    client.call("POST", "/api/profiles/user2/follow", headers=auth(b))  # user2 follows itself
    out.append(_post(client, b, {"body": "after self-follow"}))
    out.append(_r(client.call("GET", "/api/articles/post/comments", headers=auth(b))))  # no viewer
    return out


def rule_024(client, side, scenario):
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    create_article(client, a, title="Post", tags=[])
    create_article(client, a, title="Other", tags=[])
    _post(client, a, {"body": "one"})    # id 1
    _post(client, b, {"body": "two"})    # id 2
    _post(client, a, {"body": "three"})  # id 3
    _post(client, a, {"body": "four"})   # id 4 (kept)
    return [
        _r(client.call("DELETE", "/api/articles/post/comments/2", headers=auth(a))),  # another user's: 404
        _r(client.call("DELETE", "/api/articles/post/comments/1", headers=auth(a))),
        _r(client.call("DELETE", "/api/articles/post/comments/1", headers=auth(a))),  # gone: 404
        _r(client.call("DELETE", "/api/articles/other/comments/3abc", headers=auth(a))),  # other article, to_i id
        _r(client.call("DELETE", "/api/articles/post/comments/abc", headers=auth(a))),
        _r(client.call("DELETE", "/api/articles/nope/comments/4", headers=auth(a))),
        _r(client.call("DELETE", "/api/articles/post/comments/4")),
        _r(client.call("GET", "/api/articles/post/comments", headers=auth(a))),
    ]


def rule_027(client, side, scenario):
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    create_article(client, a, title="Post", tags=[])
    return [
        _post(client, b, {"body": "Nice"}),
        _post(client, b, {"comment": {"body": "nested"}}),  # not permitted at top level: 422
        _post(client, b, {"comment": {"body": "nested"}, "body": "top"}),
        _post(client, b, {"body": "mine", "user_id": 1, "article_id": 99, "id": 77}),
        _post(client, b, {"body": ""}),
        _post(client, b, {"body": "   "}),
        _post(client, b, {}),
        _post(client, b, {"body": 5}),
        _post(client, b, {"body": True}),
        _post(client, b, {"body": ["x"]}),
        _post(client, b, {"body": "x"}, slug="nope"),
        _r(client.call("POST", "/api/articles/post/comments", json={"body": "anon"})),
        _r(client.call("POST", "/api/articles/post/comments.json", json={"body": "fmt"}, headers=auth(b))),
        _r(client.call("POST", "/api/articles/post/comments?body=query", json={"body": "json"}, headers=auth(b))),
    ]


def rule_052(client, side, scenario):
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    create_article(client, a, title="Post", tags=[])
    create_article(client, b, title="Other", tags=[])
    _post(client, b, {"body": "on post"})
    _post(client, a, {"body": "on other"}, slug="other")
    _post(client, a, {"body": "on post again"})
    return [
        _r(client.call("GET", "/api/articles/post/comments", headers=auth(a))),
        _r(client.call("GET", "/api/articles/other/comments.json", headers=auth(b))),
        _r(client.call("GET", "/api/articles/nope/comments", headers=auth(a))),
        _r(client.call("GET", "/api/articles/post/comments")),
    ]


ACTS = {
    "RULE-003": rule_003,
    "RULE-024": rule_024,
    "RULE-027": rule_027,
    "RULE-052": rule_052,
}
