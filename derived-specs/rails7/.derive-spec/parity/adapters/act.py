"""Parity adapter - the action seam. Fill this in; ds2 never overwrites an edited copy.

perform(client, side, scenario) -> list of the values to compare
    side      "legacy" or "modernized": the system this call acts on
    scenario  key, given, act (the rule's WHEN), expected (its THEN), edgeCases,
              citation, hash; dispatch on scenario["key"]
    client    under the http interface, that system's client (None under state):
                  client.call(method, path, json=None, body=None, headers=None)
                      -> (status, body), the body parsed when it is JSON
                  client.last_headers   the last answer's headers, lower-case names
              its cookies last for one scenario and are cleared before the next

Under http, return every response the rule is about (an empty list is a setup
error), plus any headers you compare from client.last_headers. Under state the
return value is ignored.

Drafted acts. When the change's parity/acts.json holds an act with steps for a
key, the harness performs that act itself and never calls perform() for it; a
change whose every key is drafted needs nothing here. To act by hand for a key
that has a drafted act (the draft is wrong, or the systems must be driven
differently), list the key in OVERRIDES and handle it in perform().
"""

OVERRIDES: set = set()


def perform(client, side, scenario):  # noqa: ANN001
    raise NotImplementedError("perform the scenario's action and return what to compare")
