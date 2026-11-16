"""Acts for derive-ruby-on-rails-realworld-example-app-setup (HTTP-observable keys).

The setup change is models + schema. Model validations are observable through the endpoints
that save the models; schema rules (unique indexes, NOT NULL / foreign keys, join tables,
timestamps) are observable through the rows those acts leave behind, which the harness compares
after every act (read_db), and through the 500 a database-level rejection produces.

No action (not HTTP-observable):
  RULE-045  db/seeds.rb - the seed is not loaded on either side (both databases are emptied
            before every scenario); JUnit covers the port's seed runner.
  RULE-047  signing secret source - each side signs with its own secret by design.
  RULE-057  API-only middleware (no session/cookie/flash) - nothing in a status or body.
  RULE-072  Rails 7.0 framework defaults - configuration, no request-level effect of its own.

Legacy renders its debug exception page as the body of a 400/404/500; only the status of
those answers is compared.
"""
from _http import PASSWORD, auth, create_article, login, register, signed_up, user


def _r(response):
    status, body = response
    return [status, body] if status < 400 or status in (401, 422) else [status]


def _put_user(client, token, fields):
    return _r(client.call("PUT", "/api/user", json={"user": fields}, headers=auth(token)))


def _put_article(client, token, slug, fields):
    return _r(client.call("PUT", f"/api/articles/{slug}", json={"article": fields}, headers=auth(token)))


def _comment(client, token, slug, body):
    return _r(client.call("POST", f"/api/articles/{slug}/comments", json=body, headers=auth(token)))


def rule_009(client, side, scenario):
    # username, email and password required: blank, whitespace-only and missing are rejected
    # on registration and on update; nothing is saved.
    out = []
    for field in ("username", "email", "password"):
        for value in ("", "   ", None):
            u = user(9)
            if value is None:
                del u[field]
            else:
                u[field] = value
            out.append(_r(client.call("POST", "/api/users", json={"user": u})))
    out.append(_r(client.call("POST", "/api/users", json={"user": {}})))
    token = signed_up(client, 1)
    out.append(_put_user(client, token, {"bio": "no password given"}))       # password presence on update
    out.append(_put_user(client, token, {"username": "", "password": PASSWORD}))
    out.append(_put_user(client, token, {"email": " ", "password": PASSWORD}))
    out.append(_put_user(client, token, {"password": ""}))
    out.append(_put_user(client, token, {"bio": "ok", "password": PASSWORD}))
    return out


def rule_010(client, side, scenario):
    # uniqueness of email and username, checked on create only
    out = [_r(register(client, 1))]
    out.append(_r(client.call("POST", "/api/users", json={"user": dict(user(2), email=user(1)["email"])})))
    out.append(_r(client.call("POST", "/api/users", json={"user": dict(user(2), username="user1")})))
    out.append(_r(register(client, 1)))  # both taken
    out.append(_r(register(client, 2)))
    return out


def rule_011(client, side, scenario):
    # unique index on users.email: the update path skips the model check, so the index decides
    out = [_r(register(client, 1)), _r(register(client, 2))]
    token2 = login(client, 2)[2]
    out.append(_put_user(client, token2, {"email": user(1)["email"], "password": PASSWORD}))
    # a case variant is a different value for the validation and the index
    out.append(_r(client.call("POST", "/api/users", json={"user": dict(user(3), email="USER1@example.com")})))
    out.append(_put_user(client, token2, {"email": "User1@Example.com", "password": PASSWORD}))
    out.append(_r(client.call("GET", "/api/user", headers=auth(token2))))
    return out


def rule_019(client, side, scenario):
    # unique index on users.username, reached through update
    out = [_r(register(client, 1)), _r(register(client, 2))]
    token2 = login(client, 2)[2]
    out.append(_put_user(client, token2, {"username": "user1", "password": PASSWORD}))
    out.append(_r(client.call("POST", "/api/users", json={"user": dict(user(3), username="USER1")})))
    out.append(_r(client.call("GET", "/api/user", headers=auth(token2))))
    return out


def rule_012(client, side, scenario):
    # articles.user_id is the authenticated author; without a user there is no article
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    return [
        _r(client.call("POST", "/api/articles", json={"article": {"title": "Anon", "description": "d",
                                                                   "body": "b", "tagList": []}})),
        _r(create_article(client, a, title="By One", tags=[])),
        _r(create_article(client, b, title="By Two", tags=[])),
        _r(client.call("POST", "/api/articles", headers=auth(b), json={"article": {
            "title": "Spoof", "description": "d", "body": "b", "tagList": [], "user_id": 1}})),
    ]


def rule_014(client, side, scenario):
    # title, description and body required, on create and on update
    a = signed_up(client, 1)
    out = []
    for field in ("title", "description", "body"):
        article = {"title": "T " + field, "description": "d", "body": "b", "tagList": []}
        article[field] = ""
        out.append(_r(client.call("POST", "/api/articles", json={"article": article}, headers=auth(a))))
        del article[field]
        out.append(_r(client.call("POST", "/api/articles", json={"article": article}, headers=auth(a))))
    out.append(_r(client.call("POST", "/api/articles", json={"article": {"tagList": []}}, headers=auth(a))))
    out.append(_r(create_article(client, a, title="Kept", tags=[])))
    for field in ("title", "description", "body"):
        out.append(_put_article(client, a, "kept", {field: "  "}))
    out.append(_put_article(client, a, "kept", {"body": "changed"}))
    return out


def rule_015(client, side, scenario):
    # unique title on create only; an update may take another article's title (slugs then repeat)
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    out = [
        _r(create_article(client, a, title="Same", tags=[])),
        _r(create_article(client, b, title="Same", tags=[])),
        _r(create_article(client, a, title="same", tags=[])),  # case variant
        _r(create_article(client, b, title="Other", tags=[])),
        _put_article(client, b, "other", {"title": "Same"}),
        _r(client.call("GET", "/api/articles", headers=auth(a))),
    ]
    return out


def rule_016(client, side, scenario):
    # comment body required on create
    a = signed_up(client, 1)
    create_article(client, a, title="Post", tags=[])
    return [
        _comment(client, a, "post", {"body": ""}),
        _comment(client, a, "post", {"body": "  "}),
        _comment(client, a, "post", {}),
        _comment(client, a, "post", {"body": None}),
        _comment(client, a, "post", {"body": "fine"}),
    ]


def rule_017(client, side, scenario):
    # a comment needs its user and article: no article -> 404, no user -> 401, else both ids set
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    create_article(client, a, title="Post", tags=[])
    return [
        _comment(client, b, "missing", {"body": "x"}),
        _r(client.call("POST", "/api/articles/post/comments", json={"body": "anon"})),
        _comment(client, b, "post", {"body": "ok", "user_id": 1, "article_id": 42}),
        _comment(client, a, "post", {"body": "by author"}),
    ]


def rule_020(client, side, scenario):
    # unique index on tags.name: find_or_create_by reuses the row
    a = signed_up(client, 1)
    return [
        _r(create_article(client, a, title="One", tags=["ruby", "rails"])),
        _r(create_article(client, a, title="Two", tags=["rails", "Rails", "ruby"])),
        _r(client.call("GET", "/api/tags")),
    ]


def rule_021(client, side, scenario):
    # comments.article_id / user_id NOT NULL with foreign keys and no cascade: an article that has
    # comments cannot be destroyed; once its comments are gone it can
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    create_article(client, a, title="Post", tags=["t"])
    create_article(client, a, title="Bare", tags=["t"])
    _comment(client, b, "post", {"body": "c1"})
    out = [
        _r(client.call("DELETE", "/api/articles/post", headers=auth(a))),
        _r(client.call("DELETE", "/api/articles/bare", headers=auth(a))),
        _r(client.call("GET", "/api/articles/post/comments", headers=auth(a))),
        _r(client.call("DELETE", "/api/articles/post/comments/1", headers=auth(b))),
        _r(client.call("DELETE", "/api/articles/post", headers=auth(a))),
    ]
    return out


def rule_022(client, side, scenario):
    # join rows always carry both ids; duplicate pairs are allowed (no unique index)
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    return [
        _r(create_article(client, a, title="Dup", tags=["x", "x"])),
        _r(client.call("POST", "/api/articles/dup/favorite", headers=auth(b))),
        _r(client.call("POST", "/api/articles/dup/favorite", headers=auth(b))),
        _r(client.call("POST", "/api/articles/dup/favorite", headers=auth(a))),
    ]


def rule_038(client, side, scenario):
    # following writes a followers row (follower_id, following_id); unfollow removes it
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    signed_up(client, 3)
    return [
        _r(client.call("POST", "/api/profiles/user2/follow", headers=auth(a))),
        _r(client.call("POST", "/api/profiles/user2/follow", headers=auth(a))),
        _r(client.call("POST", "/api/profiles/user3/follow", headers=auth(a))),
        _r(client.call("POST", "/api/profiles/user1/follow", headers=auth(b))),
        _r(client.call("POST", "/api/profiles/user1/follow", headers=auth(a))),  # self
        _r(client.call("DELETE", "/api/profiles/user3/follow", headers=auth(a))),
    ]


def rule_039(client, side, scenario):
    # tagging writes articles_tags rows; destroying the article removes its links, not the tags
    a = signed_up(client, 1)
    return [
        _r(create_article(client, a, title="First", tags=["a", "b"])),
        _r(create_article(client, a, title="Second", tags=["b", "c", "c"])),
        _r(create_article(client, a, title="Third", tags=["a"])),
        _r(client.call("DELETE", "/api/articles/third", headers=auth(a))),
        _r(client.call("GET", "/api/articles?tag=b", headers=auth(a))),
    ]


def rule_040(client, side, scenario):
    # favoriting writes articles_users rows; unfavorite and article destroy remove them
    a = signed_up(client, 1)
    b = signed_up(client, 2)
    create_article(client, a, title="Liked", tags=[])
    create_article(client, a, title="Gone", tags=[])
    return [
        _r(client.call("POST", "/api/articles/liked/favorite", headers=auth(b))),
        _r(client.call("POST", "/api/articles/liked/favorite", headers=auth(a))),
        _r(client.call("POST", "/api/articles/gone/favorite", headers=auth(b))),
        _r(client.call("DELETE", "/api/articles/liked/favorite", headers=auth(a))),
        _r(client.call("DELETE", "/api/articles/gone", headers=auth(a))),
        _r(client.call("GET", "/api/articles?favorited=user2", headers=auth(a))),
    ]


def rule_042(client, side, scenario):
    # created_at / updated_at set on create and refreshed on update (users, articles, comments, tags)
    a = signed_up(client, 1)
    out = [
        _r(create_article(client, a, title="Stamp", tags=["t"])),
        _comment(client, a, "stamp", {"body": "c"}),
        _put_article(client, a, "stamp", {"body": "updated"}),
        _put_user(client, a, {"bio": "updated", "password": PASSWORD}),
        _put_article(client, a, "stamp", {}),  # nothing changed
        _r(client.call("GET", "/api/articles/stamp", headers=auth(a))),
        _r(client.call("GET", "/api/articles/stamp/comments", headers=auth(a))),
    ]
    return out


def rule_048(client, side, scenario):
    # only a password digest is stored; the password itself verifies at login
    out = [_r(register(client, 1))]
    out.append([login(client, 1)[0]])
    out.append(_r(client.call("POST", "/api/auth/login", json={"email": user(1)["email"], "password": "wrong"})))
    token = login(client, 1)[2]
    out.append(_put_user(client, token, {"password": "changed1"}))
    out.append(_r(client.call("POST", "/api/auth/login", json={"email": user(1)["email"], "password": PASSWORD})))
    out.append([client.call("POST", "/api/auth/login",
                            json={"email": user(1)["email"], "password": "changed1"})[0]])
    out.append(_r(client.call("GET", "/api/user", headers=auth(token))))
    return out


def rule_085(client, side, scenario):
    # image and bio are optional: empty, null or omitted is accepted
    out = [
        _r(client.call("POST", "/api/users", json={"user": dict(user(1), image="", bio="")})),
        _r(client.call("POST", "/api/users", json={"user": dict(user(2), image=None, bio=None)})),
        _r(register(client, 3)),
    ]
    token = login(client, 3)[2]
    out.append(_put_user(client, token, {"image": "", "bio": "", "password": PASSWORD}))
    out.append(_put_user(client, token, {"image": "i.png", "bio": "b", "password": PASSWORD}))
    out.append(_put_user(client, token, {"image": None, "bio": None, "password": PASSWORD}))
    out.append(_r(client.call("GET", "/api/profiles/user1", headers=auth(token))))
    return out


ACTS = {
    "RULE-009": rule_009,
    "RULE-010": rule_010,
    "RULE-011": rule_011,
    "RULE-012": rule_012,
    "RULE-014": rule_014,
    "RULE-015": rule_015,
    "RULE-016": rule_016,
    "RULE-017": rule_017,
    "RULE-019": rule_019,
    "RULE-020": rule_020,
    "RULE-021": rule_021,
    "RULE-022": rule_022,
    "RULE-038": rule_038,
    "RULE-039": rule_039,
    "RULE-040": rule_040,
    "RULE-042": rule_042,
    "RULE-048": rule_048,
    "RULE-085": rule_085,
}
