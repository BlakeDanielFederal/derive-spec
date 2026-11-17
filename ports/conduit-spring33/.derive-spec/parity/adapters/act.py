"""Parity adapter - the action seam (operator-owned; filled in by hand).

perform(client, side, scenario) -> list of the values to compare

No change in this run has drafted acts (parity/acts.json), so every key is
acted by hand. Actions live in one module per change, beside this file:

    acts_<change-slug>.py   with   ACTS = {"RULE-NNN": fn(client, side, scenario) -> list}

where <change-slug> is the change id minus "derive-", dashes as underscores
(e.g. acts_comments.py, acts_authentication_and_token_security.py). Each fn
drives the system over HTTP (client.call(method, path, json=..., headers=...)
-> (status, body)) and returns every response the rule is about, as
[status, body] pairs or reduced dicts. Helpers shared by all modules are in
_http.py. Both systems receive identical requests: the act never branches on
`side`.
"""
import glob
import importlib
import os

OVERRIDES: set = set()

_HERE = os.path.dirname(os.path.abspath(__file__))
_ACTS = {}
for _path in sorted(glob.glob(os.path.join(_HERE, "acts_*.py"))):
    _mod = importlib.import_module(os.path.basename(_path)[:-3])
    for _key, _fn in getattr(_mod, "ACTS", {}).items():
        if _key in _ACTS:
            raise RuntimeError(f"{_key} is defined in two acts_*.py modules")
        _ACTS[_key] = _fn


def perform(client, side, scenario):  # noqa: ANN001
    fn = _ACTS.get(scenario["key"])
    if fn is None:
        raise NotImplementedError(f"no action for {scenario['key']} in any acts_*.py")
    return fn(client, side, scenario)
