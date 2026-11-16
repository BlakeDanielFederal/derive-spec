"""Parity adapter - the state seam. Fill this in; ds2 never overwrites an edited copy.

read(side, seed_sql) -> {object: [row, ...]}
    Read one system's state after the action: at least every object the seed
    names (reading more is stricter, and allowed). Order rows by key, and make
    each row a dict keyed by column, so timestamp columns are normalized and a
    difference names its field. Decode values the way your database returns
    them (for example bytea-encoded password hashes).
"""


def read(side, seed_sql):  # noqa: ANN001
    raise NotImplementedError("read one system's state")
