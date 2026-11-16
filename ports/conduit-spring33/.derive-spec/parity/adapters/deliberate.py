"""Parity adapter - deliberate differences. Fill this in; ds2 never overwrites
an edited copy.

DIFFS maps a scenario key to fn(legacy, modern) -> (ok, note) for a rule the port
changes on purpose. Confirm that EACH system shows its own declared behavior (the
legacy system its old one, the modernized system its new one): ok gives
`expected_diff`, anything else `failed` with the note. ds2 parity record accepts
an expected_diff only for a rule with a recorded `change` disposition.
"""

DIFFS: dict = {}
