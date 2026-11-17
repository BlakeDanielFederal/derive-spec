"""Acts for derive-authentication-and-token-security (HTTP-observable keys).

Not acted here: the expired-token and explicit-expiry halves of RULE-007/RULE-053 and the
deleted-user half of RULE-046 need the signing secret or a user-deletion endpoint, neither of
which is reachable over HTTP; the JUnit tests cover them.
"""
import base64
import json
import time

from _http import PASSWORD, auth, login, register, signed_up, user


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _claims(token):
    seg = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(seg + "=" * (-len(seg) % 4)))


def rule_006(client, side, scenario):
    register(client, 1)
    unknown = client.call("POST", "/api/auth/login", json={"email": "nobody@example.com", "password": PASSWORD})
    wrong = client.call("POST", "/api/auth/login", json={"email": user(1)["email"], "password": "wrong-password"})
    empty = client.call("POST", "/api/auth/login", json={})
    status, body, _ = login(client, 1)
    return [list(unknown), list(wrong), list(empty), [status, body], unknown == wrong]


def rule_007(client, side, scenario):
    token = signed_up(client, 1)
    header, payload, signature = token.split(".")
    claims = _claims(token)
    forged = dict(claims, user_id=2)
    tampered = header + "." + _b64(json.dumps(forged, separators=(",", ":")).encode()) + "." + signature
    none_alg = _b64(b'{"alg":"none"}') + "." + payload + "."
    bad_sig = header + "." + payload + "." + _b64(b"not-the-signature")
    out = [list(client.call("GET", "/api/user", headers=auth(token)))]
    for t in (tampered, none_alg, bad_sig, "garbage"):
        out.append(list(client.call("GET", "/api/user", headers=auth(t))))
    return out


def rule_046(client, side, scenario):
    token = signed_up(client, 1)
    out = [
        list(client.call("GET", "/api/user")),
        list(client.call("GET", "/api/user", headers={"Authorization": "Token garbage"})),
        list(client.call("GET", "/api/user", headers={"Authorization": "Token"})),
        list(client.call("PUT", "/api/user", json={"user": {"bio": "x"}})),
    ]
    for header in (f"Token {token}", f"Bearer {token}", token, f"Foo Bar {token}"):
        out.append(list(client.call("GET", "/api/user", headers={"Authorization": header})))
    return out


def rule_053(client, side, scenario):
    register(client, 1)
    status, _, token = login(client, 1)
    claims = _claims(token)
    header = json.loads(base64.urlsafe_b64decode(token.split(".")[0] + "=="))
    exp = claims.get("exp")
    return [status, header, sorted(claims), claims.get("user_id"), isinstance(exp, int),
            round((exp - time.time()) / 3600)]


def rule_054(client, side, scenario):
    return [
        list(client.call("GET", "/api/tags")),
        list(register(client, 1)),
        list(client.call("POST", "/api/auth/login", json={"email": user(1)["email"], "password": PASSWORD})),
        list(client.call("GET", "/api/tags", headers={"Authorization": "Token garbage"})),
        list(client.call("GET", "/api/user")),
    ]


ACTS = {
    "RULE-006": rule_006,
    "RULE-007": rule_007,
    "RULE-046": rule_046,
    "RULE-053": rule_053,
    "RULE-054": rule_054,
}
