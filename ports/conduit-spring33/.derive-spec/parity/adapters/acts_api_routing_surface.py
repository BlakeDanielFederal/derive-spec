"""Acts for derive-api-routing-surface (config/routes.rb).

Legacy renders its debug exception page as the body of a 404/500; only the status of those
answers is compared. `scope :api` routes both surfaces to the same controllers; an API-only app
has no new/edit routes.
"""
from _http import auth, create_article, signed_up

ARTICLE = {"article": {"title": "Top Level", "description": "d", "body": "b", "tagList": ["top"]}}


def _r(response):
    status, body = response
    return [status, body] if status < 400 or status in (401, 422) else [status]


def rule_065(client, side, scenario):
    a = signed_up(client, 1)
    create_article(client, a, title="Hello World", tags=["x"])
    client.call("POST", "/api/articles/hello-world/comments", json={"body": "c"}, headers=auth(a))
    h = auth(a)
    calls = [
        # articles: every action needs a token; index/create as under /api; member routes read
        # params[:slug], which /articles/:id never sets (500); no feed/favorite/edit route here
        ("GET", "/articles", None, {}),
        ("POST", "/articles", ARTICLE, {}),
        ("GET", "/articles/1", None, {}),
        ("DELETE", "/articles/1", None, {}),
        ("GET", "/articles", None, h),
        ("GET", "/articles.json", None, h),
        ("POST", "/articles", ARTICLE, h),
        ("GET", "/articles/1", None, h),
        ("GET", "/articles/hello-world", None, h),
        ("GET", "/articles/new", None, h),
        ("GET", "/articles/feed", None, h),
        ("GET", "/articles/1.json", None, h),
        ("PUT", "/articles/1", {"article": {"title": "X"}}, h),
        ("PATCH", "/articles/hello-world", {"article": {"title": "X"}}, h),
        ("DELETE", "/articles/1", None, h),
        ("GET", "/articles/1/edit", None, h),
        ("POST", "/articles/hello-world/favorite", None, h),
        ("GET", "/api/articles/hello-world", None, h),
        # comments: index/create/destroy -> 401, then find_by_slug!(nil) -> 404; show/update -> 404
        ("GET", "/comments", None, {}),
        ("POST", "/comments", {"body": "x"}, {}),
        ("DELETE", "/comments/1", None, {}),
        ("GET", "/comments", None, h),
        ("GET", "/comments.json", None, h),
        ("POST", "/comments", {"body": "x"}, h),
        ("DELETE", "/comments/1", None, h),
        ("GET", "/comments/1", None, {}),
        ("PUT", "/comments/1", {"body": "y"}, {}),
        ("PATCH", "/comments/1", {"body": "y"}, h),
        ("GET", "/comments/new", None, h),
        ("GET", "/comments/1/edit", None, h),
        # tags: index is public; the write routes name actions TagsController lacks (404)
        ("GET", "/tags", None, {}),
        ("GET", "/tags.json", None, h),
        ("POST", "/tags", {"tag": {"name": "y"}}, h),
        ("PUT", "/tags/1", {"tag": {"name": "y"}}, h),
        ("PATCH", "/tags/1", {"tag": {"name": "y"}}, {}),
        ("DELETE", "/tags/1", None, h),
        ("GET", "/tags/1", None, {}),
        ("GET", "/tags/new", None, h),
        ("GET", "/articles", None, h),
    ]
    return [_r(client.call(m, p, json=j, headers=hd)) for m, p, j, hd in calls]


def rule_066(client, side, scenario):
    out = [_r(client.call("POST", "/api/users", json={"user": {
        "username": "user1", "email": "user1@example.com", "password": "secret123"}}))]
    st, body = client.call("POST", "/api/auth/login",
                           json={"email": "user1@example.com", "password": "secret123"})
    out.append([st])
    a = body.get("token") if isinstance(body, dict) else None
    signed_up(client, 2)
    h = auth(a)
    calls = [
        ("GET", "/api/user", None, h),
        ("GET", "/api/user", None, {}),
        ("PUT", "/api/user", {"user": {"bio": "b", "password": "secret123"}}, h),
        ("POST", "/api/articles", {"article": {"title": "Hello World", "description": "d", "body": "b",
                                               "tagList": ["x"]}}, h),
        ("GET", "/api/articles/hello-world", None, h),
        ("GET", "/api/articles/1", None, h),
        ("PATCH", "/api/articles/hello-world", {"article": {"body": "n"}}, h),
        ("POST", "/api/articles/hello-world/favorite", None, h),
        ("DELETE", "/api/articles/hello-world/favorite", None, h),
        ("GET", "/api/articles/feed", None, h),
        ("POST", "/api/articles/hello-world/comments", {"body": "c"}, h),
        ("GET", "/api/articles/hello-world/comments", None, h),
        ("GET", "/api/profiles/user2", None, h),
        ("POST", "/api/profiles/user2/follow", None, h),
        ("DELETE", "/api/profiles/user2/follow", None, h),
        ("GET", "/api/tags", None, {}),
        # users: only show (no action -> 404) and create are routed
        ("GET", "/api/users", None, h),
        ("GET", "/api/users/1", None, h),
        ("PUT", "/api/users/1", {"user": {"bio": "x"}}, h),
        ("PATCH", "/api/users/1", {"user": {"bio": "x"}}, h),
        ("DELETE", "/api/users/1", None, h),
        # unmatched
        ("GET", "/nothing", None, h),
        ("GET", "/api/nothing", None, h),
        ("GET", "/api/tags/1", None, h),
        ("POST", "/api/tags", {"tag": {"name": "y"}}, h),
        ("GET", "/api/articles/hello-world/edit", None, h),
        ("GET", "/api/articles/hello-world/comments/1", None, h),
        ("PUT", "/api/articles/hello-world/comments/1", {"body": "y"}, h),
        ("GET", "/api/articles/hello-world/favorite", None, h),
        ("GET", "/api/auth/login", None, h),
        ("DELETE", "/api/user", None, h),
        ("DELETE", "/api/articles/hello-world/comments/1", None, h),
    ]
    out += [_r(client.call(m, p, json=j, headers=hd)) for m, p, j, hd in calls]
    return out


ACTS = {"RULE-065": rule_065, "RULE-066": rule_066}
