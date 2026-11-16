"""Acts for derive-user-account-management (HTTP-observable keys).

RULE-033 (destroying a user destroys their articles and comments) has no action: the legacy
API has no endpoint that deletes a user, so it is not HTTP-observable; JUnit covers it.
"""
from _http import PASSWORD, auth, login, register, signed_up, user


def rule_008(client, side, scenario):
    out = [list(client.call("POST", "/api/users", json={"user": {"username": "", "email": "", "password": ""}}))]
    full = dict(user(1), bio="I work at statefarm", image="https://i.example/j.png", id=99, token="x", admin=True)
    out.append(list(client.call("POST", "/api/users", json={"user": full})))
    out.append(list(register(client, 1)))  # duplicate: uniqueness errors
    out.append(list(register(client, 2)))  # minimal: image and bio omitted
    return out


def rule_029(client, side, scenario):
    token = signed_up(client, 1)
    signed_up(client, 2)
    h = auth(token)
    out = [
        list(client.call("PUT", "/api/user", json={"user": {"bio": "new"}}, headers=h)),
        list(client.call("PUT", "/api/user", json={"user": {"username": "", "password": PASSWORD}}, headers=h)),
        list(client.call("PUT", "/api/user", json={"user": {"id": 2, "bio": "I like to skateboard",
                                                             "image": "i.png", "password": "newpass1"}}, headers=h)),
        list(client.call("GET", "/api/user", headers=h)),
    ]
    out.append(list(client.call("POST", "/api/auth/login", json={"email": user(1)["email"], "password": "newpass1"})))
    out.append(list(client.call("POST", "/api/auth/login", json={"email": user(1)["email"], "password": PASSWORD})))
    return out


def rule_056(client, side, scenario):
    full = dict(user(1), bio="b", image="i")
    created = client.call("POST", "/api/users", json={"user": full})
    status, logged_in, token = login(client, 1)
    current = client.call("GET", "/api/user", headers=auth(token))
    updated = client.call("PUT", "/api/user", json={"user": {"bio": "b2", "password": PASSWORD}}, headers=auth(token))
    return [list(created), [status, logged_in], list(current), list(updated)]


ACTS = {
    "RULE-008": rule_008,
    "RULE-029": rule_029,
    "RULE-056": rule_056,
}
