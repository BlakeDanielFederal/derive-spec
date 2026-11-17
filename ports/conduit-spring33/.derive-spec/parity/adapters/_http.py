"""Shared HTTP helpers for the acts_*.py modules (operator-owned).

The legacy API's own shapes are used on both systems: register is POST
/api/users {"user": {...}}; login is POST /api/auth/login with top-level
{"email", "password"} and returns the user fields plus "token"; the token is
sent as "Authorization: Token <jwt>" (legacy takes the header's last word).
"""

PASSWORD = "secret123"


def user(n):
    return {"username": f"user{n}", "email": f"user{n}@example.com", "password": PASSWORD}


def register(client, n):
    return client.call("POST", "/api/users", json={"user": user(n)})


def login(client, n):
    status, body = client.call("POST", "/api/auth/login",
                               json={"email": user(n)["email"], "password": PASSWORD})
    token = body.get("token") if isinstance(body, dict) else None
    return status, body, token


def auth(token):
    return {"Authorization": f"Token {token}"} if token else {}


def signed_up(client, n):
    """Register user n and log in; return the token (None if either step failed)."""
    register(client, n)
    return login(client, n)[2]


def create_article(client, token, title="Hello World", tags=None, description="desc", body="body"):
    article = {"title": title, "description": description, "body": body}
    if tags is not None:
        article["tagList"] = tags
    return client.call("POST", "/api/articles", json={"article": article}, headers=auth(token))
