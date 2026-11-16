"""Parity adapter - per-rule checks. Fill this in; ds2 never overwrites an edited copy.

CHECKS maps a scenario key to fn(legacy, modern) -> (ok, reason). Each outcome is
the RAW {"responses": [...], "state": {object: [rows]}} of one system; a drafted
act with input cases adds "cases": {case id: {"responses": [...], "state": {...}}}.
A check runs on every scenario of its key: rejecting fails the scenario even when the
normalized outcomes match, and accepting turns a remaining difference into
`meets`. A key without a check passes only when the normalized outcomes are equal.

    def _same_count(legacy, modern):
        old, new = legacy["responses"][0].body, modern["responses"][0].body
        return old["articlesCount"] == new["articlesCount"], "the page counts are equal"

    CHECKS = {"RULE-005": _same_count}
"""

CHECKS: dict = {}
