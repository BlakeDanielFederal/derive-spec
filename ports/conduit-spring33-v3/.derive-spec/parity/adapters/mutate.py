"""Parity adapter - the reload seam, for `harness.py --mutants`. Fill this in;
ds2 never overwrites an edited copy.

reload(side) -> None
    Make the LEGACY system (side is always "legacy") serve the source as it now
    stands under DS2_PARITY_LEGACY_SRC, and return only once it answers again:
    restart the process or container, or wait for its auto-reloader. The
    harness calls it after changing one line of one file, and again after
    restoring that file.

DS2_PARITY_LEGACY_SRC must name a COPY of the legacy source that the legacy
system under test is serving. The harness restores every file it changes and
verifies its checksum, but never point it at a tree you cannot afford to lose.
"""


def reload(side):  # noqa: ANN001
    raise NotImplementedError("restart the legacy system so it serves its current source")
