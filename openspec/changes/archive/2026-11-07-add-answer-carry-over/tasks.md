# Tasks

## 1. Findings, model, and matching

- [x] 1.1 Register `E_CARRY_SOURCE_CHANGED`, `W_CARRY_UNMATCHED`, `W_CARRY_TARGET_UNREAD`, `W_CARRY_AFTER_PROPOSE`, and `W_TRACKER_STALE_RETIRED` in the findings registry, verified by the registry test that every emitted code is registered
- [x] 1.2 Add the `CarryPlan` model stored at `<run>/.derive-spec/carry.json` (source run path, id, fingerprint, the overlap threshold used; per run B rule its run A keys with overlap, reading, answer, judgment; unmatched run A answers) and the optional `DispositionEntry.carriedFrom`, verified by a round-trip test and by loading a dispositions store written before the field existed (D2, D7)
- [x] 1.3 Implement citation ranges and overlap: parse a rule's `source` and `alsoCited` into same-file line ranges, score a pair by the best Jaccard overlap, match at ≥ 0.5 and call any overlap above 0 nearby, verified by unit tests for a renamed rule at the same lines, distant lines in one file, a different file, a match found only through `alsoCited`, and the 0.5 boundary (D1)
- [x] 1.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 2. Building the carry

- [x] 2.1 Refuse a carry, writing nothing, with `E_CARRY_SOURCE_CHANGED` naming both fingerprints when the runs' `manifestSha` differ and with `E_EXTRACT_PARTIAL` when either catalog is a checkpoint, verified by tests for each refusal and for a `--pattern`-sliced run B with the same fingerprint proceeding (D4)
- [x] 2.2 Build the match table from run A's latest answers: every matching run B rule receives the answer (splits fan out), several answers can land on one run B rule, and each unmatched answer is `W_CARRY_UNMATCHED` naming the nearest overlapping run B rule, verified by tests over a fixture modelled on the Flask data — a split, a merge, contradicting readings at `views.py:70-75`, and an answer with no home (D1, D3, D6)
- [x] 2.3 For a handed-off run A, reconcile its target and flag matching run B rules: `refuted`, `correction`, and `evidence-only` keys by run A's catalog citation, hand-added keys by their target entry's citation, with answers on hand keys carried like any other; an unresolvable target is `W_CARRY_TARGET_UNREAD` and the answers still carry, verified by tests that hand off with the faked openspec, edit the target, and delete it (D5, D6)
- [x] 2.4 Write the match table to run B's `.derive-spec/carry.json`, replacing any earlier one; the carry makes no runner call and leaves run A and its target byte-identical, verified by tree-hash tests and by a second carry from another run replacing the table (D2)
- [x] 2.5 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 3. The packet

- [x] 3.1 Define one needs-a-call predicate (a label, or a rule in the stored match table) and use it for packet item selection, `packet status`, and `W_PACKET_OPEN`, verified by tests: a carried clean rule is listed on its own and left out of its group's bulk question, `packet status` counts it as a call, and `propose` warns `W_PACKET_OPEN` for an unconfirmed carry (D8)
- [x] 3.2 Render carried items: the label "carried from run <run-id>", each run A key's name, Given/When/Then reading, and answer beside run B's own card, judgment flags, and the pre-fill rule (tick only when all carried dispositions agree; notes only for exactly one distinct note), verified by tests for a single carry, conflicting answers, a split, agreeing dispositions with differing notes (ticked, empty notes, ingest refuses until a note is written), and a rebuild without `--carry-from` reusing the stored table (D3, D5)
- [x] 3.3 Record `carriedFrom` (run A's id and keys, from the stored table) on ingested entries for rules in the match table, whether the person kept or changed the carried answer, and write nothing to the store before ingest, verified by tests that ingest a pre-filled packet, ingest one with a changed answer, and check the store is untouched after a carry alone (D7)
- [x] 3.4 Warn `W_CARRY_AFTER_PROPOSE` from `packet build --carry-from` and from the ingest of carried answers when run B's changes are already drafted, naming each affected group with `ds2 propose <run-B> --only <slug> --redraft`, or stating the change is frozen when run B was handed off; rewrite no draft, verified by tests over a proposed run B (change files keep their sha256) and a handed-off run B (D11)
- [x] 3.5 Add `ds2 propose <run> --only <slug> --redraft`: delete that group's change directory and its state entry, then draft it again with journal replay; refuse without `--only` (exit 2) and for a handed-off run (`E_HANDOFF_FROZEN`), changing nothing; and make `ds2 status`'s failed-gate hint name `--only <slug> --resume`, verified by tests that a late `skip` reaches the re-drafted proposal while other changes keep their sha256 and unchanged calls replay, the two refusals, and the status hint (D13)
- [x] 3.6 Add `ds2 packet build <run> --carry-from <run-A>` (payload: carried items, agreed, conflicting, flagged, unmatched; exit 2 on refusal, 1 with warnings, 0 clean) and carried counts in the `packet status` payload, verified by CLI tests and `--help`
- [x] 3.7 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 4. The tracker

- [x] 4.1 Qualify every per-item rule id by its run as `<run-dir>:<key>` in `rules`, `dispositions`, `parityVerdicts`, `keyTiers`, `flaggedRuleIds`, and `refutedKeys`, with rollups counting qualified ids and `verified` requiring each qualified proposed id's current passing verdict, verified by a test with two sibling runs whose different RULE-001s cite one file (kept apart, the disposition on one only, the file not verified by the other run's verdict) and by the existing tracker tests updated to the qualified shape (D9)
- [x] 4.2 Read tracker.toml's optional `[[retired]]` entries (run, reason): a retired run is still discovered, shown in the runs table and `data/tracker.json` as retired with its reason, and contributes nothing to rungs, rollups, or reconciliation counts; `W_TRACKER_STALE_RETIRED` names an entry matching no discovered run, verified by tests for a retired predecessor whose verified file drops to the successor's rung, a stale entry, and an existing tracker.toml without the list (D12)
- [x] 4.3 Count carried items toward `callsNeeded` from each run's stored match table, verified by a rollup test where an unconfirmed carry counts one call needed and none decided (D8)
- [x] 4.4 Run `uv run pytest -q` (including the rebuild-differs-only-in-stamp test) and `uv run ruff check && uv run ruff format --check`; all green

## 5. End to end and docs

- [x] 5.1 Add a CLI end-to-end over two fixture runs of one estate (run A answered by packet and `packet set`, handed off with a refuted key; run B with different ids and names at overlapping citations): `packet build --carry-from`, ingest, `packet status`, and `tracker build`, asserting the pre-fills, the conflict, the refutation flag, `W_CARRY_UNMATCHED`, `carriedFrom` in the store, and the qualified tracker ids
- [x] 5.2 Document the carry in the README (when to run it, the command and options, what a carried item shows, what is not carried, re-drafting after propose with `--redraft`, retiring a superseded run) and add the carry flow as a Mermaid diagram to `docs/architecture.md`, verified by rendering the diagram without errors and by `ds2 packet build --help` matching the documented options
- [x] 5.3 Run `uv run pytest -q`, `uv run pytest -m openspec -q`, `uv run ruff check && uv run ruff format --check`, and `openspec validate add-answer-carry-over --strict`; all green

## Workflow follow-up

- Archive with `/openspec-archive-change add-answer-carry-over` once applied and verified.
