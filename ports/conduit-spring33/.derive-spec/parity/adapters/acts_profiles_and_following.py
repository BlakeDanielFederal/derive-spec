"""Acts for derive-profiles-and-following (all four keys are HTTP-observable).

Legacy renders its debug exception page as the body of a 404/500; only the status of
those answers is compared (the port answers the same status with its own error body).
"""
from _http import auth, signed_up


def _r(response):
    status, body = response
    return [status, body] if status < 400 or status in (401, 422) else [status]


def rule_028(client, side, scenario):
    a = signed_up(client, 1)
    signed_up(client, 2)
    h = auth(a)
    return [
        _r(client.call("POST", "/api/profiles/user2/follow", headers=h)),
        _r(client.call("DELETE", "/api/profiles/user2/follow", headers=h)),
        # legacy: an unknown username raises (500) in both actions
        _r(client.call("POST", "/api/profiles/nobody/follow", headers=h)),
        _r(client.call("DELETE", "/api/profiles/nobody/follow", headers=h)),
    ]


def rule_034(client, side, scenario):
    a = signed_up(client, 1)
    signed_up(client, 2)
    signed_up(client, 3)
    h = auth(a)
    return [
        _r(client.call("POST", "/api/profiles/user2/follow", headers=h)),
        _r(client.call("POST", "/api/profiles/user2/follow", headers=h)),  # repeat: no duplicate row
        _r(client.call("POST", "/api/profiles/user3/follow", headers=h)),
        _r(client.call("DELETE", "/api/profiles/user2/follow", headers=h)),
        _r(client.call("DELETE", "/api/profiles/user2/follow", headers=h)),  # not followed any more
    ]


def rule_037(client, side, scenario):
    a = signed_up(client, 1)
    signed_up(client, 2)
    h = auth(a)
    return [
        _r(client.call("POST", "/api/profiles/user2/follow", headers=h)),
        _r(client.call("POST", "/api/profiles/user2/follow")),  # follow requires a token
        _r(client.call("POST", "/api/profiles/profiles/user2/follow", headers=h)),  # no /profiles prefix
        _r(client.call("POST", "/api/profiles/user2/follow.json", headers=h)),
        _r(client.call("DELETE", "/api/profiles/user2/follow", headers=h)),
        _r(client.call("DELETE", "/api/profiles/user2/follow")),
    ]


def rule_068(client, side, scenario):
    a = signed_up(client, 1)
    signed_up(client, 2)
    client.call("POST", "/api/profiles/user2/follow", headers=auth(a))
    return [
        _r(client.call("GET", "/api/profiles/user2")),
        _r(client.call("GET", "/api/profiles/user2", headers=auth(a))),  # a follower still sees false
        _r(client.call("GET", "/api/profiles/user2", headers={"Authorization": "Token garbage"})),
        _r(client.call("GET", "/api/profiles/user2.json")),
        _r(client.call("GET", "/api/profiles/nobody")),
    ]


ACTS = {
    "RULE-028": rule_028,
    "RULE-034": rule_034,
    "RULE-037": rule_037,
    "RULE-068": rule_068,
}
