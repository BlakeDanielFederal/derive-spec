"""Parity adapter - the seed seam (operator-owned; filled in by hand).

align(side, seed_sql) -> None
    Empties every table of one system (legacy SQLite, modernized PostgreSQL),
    resets id sequences so both start at 1, then applies the change's seed.sql
    when it holds real statements (the drafted templates still carry
    "DS2-PARITY: fill" placeholders and are skipped: the acts create their own
    rows over HTTP, so the same logical row gets the same id on both systems).
"""
from _db import reset


def align(side, seed_sql):  # noqa: ANN001
    reset(side, seed_sql)
