"""Parity adapter - the state seam (operator-owned; filled in by hand).

read(side, seed_sql) -> {table: [row, ...]}
    Reads every table of the legacy schema from one system, rows ordered by
    key and keyed by column (the column lists live in _db.COLUMNS, identical on
    both sides). Timestamps are normalized by the harness; bcrypt digests keep
    only their cost.
"""
from _db import read_all


def read(side, seed_sql):  # noqa: ANN001
    return read_all(side)
