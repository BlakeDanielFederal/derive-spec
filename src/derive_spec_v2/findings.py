"""Findings — the pipeline's error and warning vocabulary.

Findings are the pipeline's lingua franca for anything that went wrong or needs
human attention. They never abort a run by themselves (stage code decides), and
every finding surfaces in PIPELINE_REPORT.md. Rendered form:

    [where: ]ERROR E_CODE [element]: message
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal

Level = Literal["error", "warning"]

# Codes and one-line descriptions; the report uses this as its vocabulary.
CODES: dict[str, str] = {
    # errors — setup problems that abort, or failures that degrade a unit
    "E_SOURCE_MISSING": "the source directory does not exist",
    "E_TOO_BROAD": "the source directory is too broad to be one system (root, home)",
    "E_NO_SHARDS": "sharding matched no source files; nothing to extract",
    "E_SHARD_CAP": "the estate exceeds the configured shard cap; raise it or slice with a module pattern",
    "E_SCHEMA": "a runner reply failed schema validation",
    "E_RUNNER_FAILED": "a runner invocation exited non-zero or produced no reply",
    "E_RETRY_EXHAUSTED": "a call exhausted its repair retries",
    "E_RUNNER_UNAVAILABLE": "the runner could not reach its model (rate limit, outage, credits); "
    "the run stopped resumable with nothing journaled for the call",
    "E_RUNNER_TIMEOUT": "every attempt of a call timed out; raise runner.timeout_s and resume "
    "(nothing was journaled for the call)",
    "E_EXTRACT_PARTIAL": "the catalog is a mid-run checkpoint (partial); this consumer needs a "
    "completed extraction",
    # disposition packets (optional steering)
    "E_PACKET_UNKNOWN": "a packet answer names a rule this run's catalog does not have",
    "E_PACKET_TAMPERED": "a packet's markers are missing, duplicated, or disagree",
    "E_PACKET_ANSWER": "a packet item has more than one checked box",
    "E_PACKET_NOTE_REQUIRED": "a change or skip answer came without its required note",
    "E_PACKET_VOCAB": "a checked box is outside the keep/change/skip/not-sure vocabulary",
    # parity (change 4)
    "E_PARITY_UNKNOWN": "a parity verdict names a rule or change this run does not have",
    "E_PARITY_VOCAB": "a parity verdict is outside the same/meets/expected_diff/failed vocabulary",
    "E_PARITY_UNBACKED": "an expected_diff verdict lacks a recorded change disposition",
    "E_PLAN_CYCLE": "authored dependency edges form a cycle",
    "E_TESTPLAN": "tests/test-plan.md cannot be read as a ledger (columns, cell count, state, or key)",
    "E_OPENSPEC_MISSING": "the openspec CLI is not available",
    "E_OPENSPEC_VERSION": "the openspec CLI is older than the version this command needs",
    "E_GATE_FAILED": "openspec validate --strict failed for a change",
    "E_GROUP_PARTITION": "rule groupings failed the partition check",
    "E_CONFIG": "the configuration file is invalid",
    # target handoff (change 6)
    "E_HANDOFF_TARGET": "the handoff target is unusable (missing, inside or containing the run, or "
    "linked to another run)",
    "E_HANDOFF_UNPREPARED": "the run has no gate-passed change prepared for parity; run "
    "`ds2 parity prepare <run>` first",
    "E_HANDOFF_FROZEN": "the run was handed off; its changes are frozen and --force would discard them",
    # handoff reconciliation (change 7)
    "E_HANDOFF_KEY": "a port change's evidence keys do not pair: a requirement without a key, a key "
    "with two entries, a hand key borrowed from another change, or a requirement key with no entry",
    # answer carry-over (change 8)
    "E_CARRY_SOURCE_CHANGED": "the two runs read different legacy code (source fingerprints differ); "
    "answers carry only between runs of the same code",
    # drafted acts and legacy evidence
    "E_ACTS_UNKNOWN": "an evidence entry names a rule or key this run does not have",
    "E_ACTS_VOCAB": "an evidence entry's kind or result is outside the evidence vocabulary",
    # the decision-site inventory
    "E_SITES_SOURCE_CHANGED": "the legacy tree is not the one the run read; the site inventory's line "
    "numbers would not match the citations",
    "E_SITES_VOCAB": "a site disposition is outside not-a-rule/open, or not-a-rule came without a note",
    # warnings — recorded, never fatal
    "W_RESET_TABLE_DROPPED": "a drafted reset table is not a plain table name, or is found in no mined file; "
    "it is left out of the reset",
    "W_RESET_MISSING": "no reset table list survived (no valid reply, or every name was dropped); "
    "align.py is not generated",
    "W_RESET_UNDECLARED": "a reset table list exists but the workspace declares no database to reset "
    "(parity.legacyDatabase); align.py is not generated",
    "W_SITES_OPEN": "decision sites are neither cited by a confirmed rule nor marked not-a-rule",
    "W_SITES_STALE_SELECTOR": "a not-a-rule selector covers no site of the inventory",
    "W_SITES_UNINVENTORIED": "mined files have no site finder; their decisions are not in the inventory",
    "W_SITES_PARSE_PARTIAL": "a parsed file holds regions the grammar could not read; their sites may be "
    "missing, and a file mostly unreadable fell back to line patterns or no finder",
    "W_SITES_PARSER_MISSING": "mined files are in a language ds2 can parse but whose grammar is not "
    "installed (ds2 sites parsers install adds it)",
    "W_SITES_PARSER_UNUSABLE": "a grammar is installed but will not load; its language's files fell back",
    "W_SITES_PARSER_INSTALL_FAILED": "a grammar package could not be installed; its language's files "
    "fall back",
    "W_SITES_FINDER_CHANGED": "a language's finder or grammar version differs from the last inventory's, "
    "so its sites may differ for that reason alone",
    "W_SKILLS_KEPT": "an installed skill was edited after ds2 wrote it; install kept it as it is",
    "W_SKILLS_AGENT_UNSET": "no skills.agent is set; the skills were targeted at the agents whose copies "
    "the workspace's record already holds (set skills.agent to choose)",
    "W_SKILLS_NOT_TARGETED": "copies for an agent that is not targeted are left as they are (never "
    "deleted) and no longer upgraded",
    "W_SKILLS_RUN_DIR": "skills were installed into a run directory; they belong in the workspace "
    "that holds the runs",
    "W_ACT_MISSING": "a rule has no drafted act (the reply omitted it, the call exhausted its repairs, "
    "or a budget ran out)",
    "W_ACT_HAND": "the runner answered that a rule's act cannot be expressed as HTTP steps; it needs a "
    "hand-written act",
    "W_ACT_REJECTED": "a drafted act failed a mechanical check (a path leaving the system, or its size) "
    "and was not stored",
    "W_ACT_MUTANT_DROPPED": "a drafted mutation did not match the rule's cited source and was dropped; "
    "the act was kept",
    "W_ACTS_IGNORED": "the workspace declares the state interface, so the run's drafted acts were not "
    "written into its changes",
    "W_ACT_BROKEN": "an act could not run to its end on legacy (a capture found no value)",
    "W_LEGACY_CONTRADICTS": "the legacy outcome contradicts an expectation drafted from the rule's THEN",
    "W_ACT_UNREACHED": "an act executed none of its rule's cited lines",
    "W_ACT_SURVIVED": "an act's outcome did not change when its rule's cited line was mutated",
    "W_EVIDENCE_STALE": "recorded evidence witnessed a scenario or an act that has since changed; it no "
    "longer counts",
    "W_EVIDENCE_MISSING": "rules with an act have no current evidence of some kind",
    "W_SOURCE_CHANGED": "the source tree changed since the run started",
    "W_CONFIG_CHANGED": "the configuration changed since the run started",
    "W_PANEL_REKEYED": "journaled per-rule P0 panel results were not reusable (the panel is now one "
    "compliance call plus fidelity for survivors); the panel runs again",
    "W_P0_UNJUDGED": "a P0 rule was not judged by both panel judges",
    "W_GROUP_FALLBACK": "grouping needed the mechanical fallback",
    "W_UNVERIFIED_RULES": "candidate rules no referee judged",
    "W_BUDGET_TRUNCATED": "work was skipped because a budget ran out",
    "W_INJECTION_FLAGS": "instruction-shaped content was found in the source",
    # tracker health lint
    "W_TRACKER_UNASSIGNED": "an inventory item belongs to no feature",
    "W_TRACKER_STALE_SELECTION": "a feature selection matches no inventory item",
    "W_TRACKER_STALE_EXCLUSION": "an exclusion matches no inventory item",
    "W_TRACKER_SIGNOFF_STALE": "a feature was signed off before the newest run touching it",
    "W_TRACKER_RUN_SKIPPED": "a discovered run was skipped (mismatched system, unreadable state)",
    "W_TRACKER_RUN_STALLED": "a run's stages are not done and its newest checkpoint or state write is "
    "older than the stall threshold",
    "W_PACKET_OPEN": "flagged rules have no recorded disposition (keep-by-default)",
    "W_PARITY_MISSING": "gate-passed rules have no recorded parity verdict",
    "W_HANDOFF_UNEXPORTED": "a change whose gate did not pass was not handed off",
    "W_HANDOFF_KEPT": "a target file or config key handoff would write was edited there and kept",
    "W_HANDOFF_DEVIATION_UNBACKED": "a requirement was changed (deviation) or dropped (omission) in the "
    "target without its change or skip disposition",
    "W_HANDOFF_SPEC_STALE": "an acceptance entry was corrected in the target but its requirement was not",
    "W_CITATION_UNRESOLVED": "an edited or added acceptance entry cites a range that does not resolve "
    "inside the legacy source root",
    "W_SPEC_CITATION_DRIFT": "a requirement's **Legacy**: line names other ranges than its key's acceptance "
    "entry (Citation: and Also cited:), or names no key or a key the requirement does not carry",
    "W_PARITY_STALE": "a parity verdict witnessed a scenario that has since changed; it no longer counts",
    "W_TESTPLAN_OPEN": "a test-plan row is red, unproven (green or n/a with no proof command), or a key "
    "has no row; the change stays open",
    "W_TESTPLAN_ORPHAN": "a filled test-plan row names a scenario the spec no longer has",
    "W_PARITY_HARNESS_KEPT": "the parity harness set was edited (a filled adapter or the harness itself) "
    "and a newer harness is not installed; all its files were kept",
    "W_CARRY_UNMATCHED": "a prior run's answer matched no rule of the new run (no citation overlap)",
    "W_CARRY_TARGET_UNREAD": "the prior run's handoff target could not be read; its judgments were not "
    "carried (answers were)",
    "W_CARRY_AFTER_PROPOSE": "carried answers arrived after the group's change was drafted; re-draft it "
    "to apply them",
    "W_TRACKER_STALE_RETIRED": "tracker.toml retires a run directory that no longer exists",
    "W_RUNNER_ISOLATION": "the claude CLI does not document --tools or --safe-mode, so read-only calls "
    "cannot be isolated from the repository's and the user's claude configuration",
    "W_CATALOG_FOLDED_CONFIRMED": "the catalog lists rules as both folded into another rule and "
    "confirmed (extracted before merged duplicates were removed); re-derive for a clean catalog",
}


@dataclass(frozen=True)
class Finding:
    """One observation the report (and the run summary) must carry."""

    level: Level
    code: str
    message: str
    element: str | None = None  # the unit it concerns: rule id, shard, change, ...
    where: str | None = None  # a path, when it has one

    def render(self) -> str:
        where = f"{self.where}: " if self.where else ""
        element = f" [{self.element}]" if self.element else ""
        return f"{where}{self.level.upper()} {self.code}{element}: {self.message}"

    def to_dict(self) -> dict[str, str | None]:
        return asdict(self)


def error(code: str, message: str, *, element: str | None = None, where: str | None = None) -> Finding:
    return Finding("error", code, message, element, where)


def warning(code: str, message: str, *, element: str | None = None, where: str | None = None) -> Finding:
    return Finding("warning", code, message, element, where)


def render_findings(findings: list[Finding]) -> str:
    return "\n".join(f.render() for f in findings)
