# Proposal

## Why

A re-derived run starts with no answers. The dispositions a person recorded on an earlier
run of the same legacy code are keyed by `RULE-NNN`, which is only a position in the sorted
catalog, so they cannot reach the new run. For the Flask RealWorld port that is 20 written
`change` decisions to make again. Measured on two extractions of that app, no rule name repeats
(0 of 96), but citations do (54 of 96 overlap). The same lines can still be read in
contradicting ways, so a carried answer has to be confirmed by a person, never applied silently.

## What Changes

- **Answers carry from a prior run of the same code** (new capability `answer-carry-over`):
  `ds2 packet build <run-B> --carry-from <run-A>` matches run A's answered rules to run B's
  rules by citation overlap in the same file (a rule's own citation and its other sightings).
  Run A's answers then come back in run B's packet, pre-filled and marked as carried, with both
  runs' readings side by side. Nothing takes effect until the packet is ingested. (D1, D2, D3)
- **Same code only:** the carry is refused with `E_CARRY_SOURCE_CHANGED` when the two runs'
  source fingerprints differ. Mapping citations across changed code is left for a later change. (D4)
- **Splits and merges are expected:** an answer whose rule run B split reaches every matching
  B rule. A B rule matched by several A answers is pre-ticked only when they all agree, and
  otherwise shows them all unticked. (D3)
- **Run A's target judgments become flags:** for a handed-off run A, rules its operator
  refuted, corrected, or added by hand (`ds2 handoff check`) are flagged on the matching B
  rules' packet items, explaining why the rule needs a look. They are never applied. (D5)
- **Nothing is silently lost:** every A answer that matches no B rule is reported
  (`W_CARRY_UNMATCHED`), naming the nearest B rule when one overlaps. An unreadable run A target
  is `W_CARRY_TARGET_UNREAD`, and the answers still carry. (D6)
- **The match is recorded:** run B keeps the match table in `.derive-spec/carry.json`, so
  later packet builds, `packet status`, and the tracker use it without the flag. An ingested
  answer to a carried item records the A rules it was carried from. (D2, D7)
- **A carry after propose names the drafts to redo:** if run B's changes were already drafted,
  `packet build --carry-from` and the ingest warn `W_CARRY_AFTER_PROPOSE`. The warning names
  each affected group with its re-draft command, `ds2 propose <run-B> --only <slug> --redraft`,
  which costs runner calls, or says the group is frozen when run B was handed off. Nothing is
  redrafted automatically. (D11)
- **Re-drafting one change** (modified `disposition-packets`): `ds2 propose <run> --only <slug>
  --redraft` removes that change and drafts it again from the current answers. Calls whose
  prompts didn't change replay from the journal. A handed-off run is refused. Until now no
  command could do this: `--force` wipes the whole run's journal and state, and gate-passed
  changes were never redrafted. This also serves an ordinary packet answered after propose.
  `ds2 status`'s failed-gate hint, which named a command ds2 refuses, now names
  `--only <slug> --resume`. (D13)
- **Carried items are calls:** a B rule with carried answers or judgments is listed on its own
  in the packet, even when clean. It counts toward calls needed in `packet status`, in
  `W_PACKET_OPEN`, and in the tracker. (D8)
- **Retire a run by hand** (modified `extraction-tracker`): a `[[retired]]` entry in
  tracker.toml (run directory and reason) takes a superseded run off the ladder. The runs table
  shows it as retired, and a retired entry naming no run is `W_TRACKER_STALE_RETIRED`. Nothing
  is retired automatically, because run B may be only a `--pattern` slice of run A. (D12)
- **Tracker fix** (modified `extraction-tracker`, `tracker-inventory`, `disposition-packets`):
  per-item rule ids, dispositions, verdicts, and tiers are qualified by their run
  (`<run-dir>:RULE-NNN`). Today two sibling runs' `RULE-001`, which are different rules, merge
  into one. (D9)
- New findings: `E_CARRY_SOURCE_CHANGED`, `W_CARRY_UNMATCHED`, `W_CARRY_TARGET_UNREAD`,
  `W_CARRY_AFTER_PROPOSE`, `W_TRACKER_STALE_RETIRED`.

**Out of scope:**
- Parity verdicts. They witnessed run A's port code, and run B gets a fresh target with a new
  implementation, so its port earns its own verdicts. Deliberate deviations still travel,
  because each `expected_diff` is backed by a `change` answer, and those answers carry. (D10)
- Carrying across changed legacy code (line mapping through a diff), and legacy drift detection.
- Handing run B into run A's target, or moving run A's port work to run B. Run B gets a
  fresh target.
- Any runner call. Matching is citation arithmetic, and a person confirms the meaning.
- Strengthening the same-code check with content hashes. It stays path and size, and every
  carried item is confirmed by a person.
- An adjustable overlap threshold. It is fixed at 0.5 and recorded in each match table.

## Capabilities

### New Capabilities

- `answer-carry-over`: matching a prior run's answered rules and target judgments to a new
  run of the same legacy code by citation, the recorded match table, carried packet items and
  their pre-fill rule, carried provenance on ingest, and the unmatched and refusal findings.

### Modified Capabilities

- `disposition-packets`: a clean rule enters the packet individually when it carries answers
  or judgments from a prior run; the tracker's calls-needed column counts carried items; and
  `propose --only <slug> --redraft` drafts answers recorded after propose into that change.
- `extraction-tracker`: item records carry run-qualified rule ids, so sibling runs never merge;
  tracker.toml can retire a run by hand, and the health lint flags a retired entry naming no run.
- `tracker-inventory`: grouped, proposed, and verified join through the run-qualified rule id.

## Impact

- New carry module (citation ranges and overlap, the match table, reading A's dispositions and,
  for a handed-off run A, its reconciliation); `.derive-spec/carry.json` in run B; a
  `CarryPlan` model; `DispositionEntry` gains an optional `carriedFrom` (additive, so older
  stores load).
- `packet build` gains `--carry-from`, and carried items. Ingest records `carriedFrom`.
  `packet status`, `W_PACKET_OPEN`, and the tracker count carried items as calls. One
  "needs a call" rule now covers labels and carried items.
- The tracker qualifies rule ids by run in item records, feature pages, and `data/tracker.json`.
  Views change shape: ids read `<run-dir>:RULE-NNN`.
- Five new findings codes. No new dependency, and no runner call in the carry itself.
- tracker.toml gains an optional `[[retired]]` list (run, reason). Existing files stay valid.
- Tests: matching on fixtures modelled on the Flask data (a split, a merge, contradicting
  readings at one citation), refusal on a changed source, packet build/ingest round trip,
  judgments from a handed-off run A, the tracker collision, and a CLI end-to-end over two runs.
