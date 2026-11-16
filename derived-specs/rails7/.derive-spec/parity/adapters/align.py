"""Parity adapter - the seed seam. Fill this in; ds2 never overwrites an edited copy.

align(side, seed_sql) -> None
    Put one system ("legacy" or "modernized") at the change's seed: clear the
    seeded objects, apply seed_sql, and reset id sequences to the seed header's
    reserved range, so the same logical row carries the same key on both
    systems. The harness calls it for both systems before every scenario.
    Connection details come from your environment; never write secrets here.
"""


def align(side, seed_sql):  # noqa: ANN001
    raise NotImplementedError("apply the change's seed to one system")
