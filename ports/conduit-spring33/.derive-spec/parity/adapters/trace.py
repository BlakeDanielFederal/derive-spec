"""Parity adapter - the trace seam, for `harness.py --coverage`. Fill this in;
ds2 never overwrites an edited copy.

start(side, scenario) -> None
    Begin recording which source lines the LEGACY system executes (side is
    always "legacy"). Called just before one act runs, after the seed is applied.
stop(side, scenario) -> {file: [line numbers]}
    End the recording and return the executed lines per source file, each path
    relative to the legacy source root (the form citations use, for example
    "conduit/user/views.py"). Report only lines that ran between start and stop:
    lines that ran when the system was imported or started do not count.

How you record is yours: a line tracer the legacy process switches on and off
through a debug endpoint, a coverage tool with one context per request, a log
of executed paragraphs. The harness keeps only the files the scenario cites.
"""


def start(side, scenario):  # noqa: ANN001
    raise NotImplementedError("begin recording the lines the legacy system executes")


def stop(side, scenario):  # noqa: ANN001
    raise NotImplementedError("return {file: [line numbers]} executed since start")
