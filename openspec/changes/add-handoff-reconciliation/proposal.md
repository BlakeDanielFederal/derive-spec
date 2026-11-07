# Proposal

## Why

After `add-target-repo-handoff`, the target copy of each derived change is the working copy,
and the operator fixes derived changes in place before applying them. But ds2's parity
machinery still rebuilds every scenario from the run's catalog and never reads the target:
a corrected rule is checked against the old reading, a refuted rule still demands a verdict,
a missed rule added by hand cannot be recorded at all (`E_PARITY_UNKNOWN`), and an edit that
corrects a misread rule looks exactly like one that deliberately changes behavior. Verdicts
do not remember which scenario they witnessed, so re-fixing a rule after it passed leaves an
old `same` vouching for new evidence. Archived changes leave `openspec show` entirely. And
the tracker cannot tell coverage a second reader verified from coverage an agent asserted,
nor say how often the extraction was wrong.

## What Changes

- **`ds2 handoff check <run|target>`** (new capability `handoff-reconciliation`): finds every
  `legacy-port` change in the target, active or archived; compares each exported change with
  its frozen run copy, reading both the same way; pairs requirements with acceptance entries
  by their evidence keys (a requirement may carry several, and a key may span requirements); and classifies every key from which file changed — untouched,
  correction (both), deviation (spec only), evidence fixed but spec stale (acceptance only),
  refuted (both removed), omitted (requirement removed, evidence kept), or added (a
  `<change-id>/h<N>` key, or any key of a hand-written port change). Deviations and omissions
  without their disposition, stale specs, key errors, and citations that do not resolve inside
  the legacy source root are findings. It writes nothing and makes no runner call. (D1, D2,
  D3, D6, D7, D8, D11)
- **`ds2 handoff` becomes a group** (modified `target-handoff`): `ds2 handoff export <run>
  --into <target>` is today's command, renamed with its options unchanged, beside the new
  `ds2 handoff check`; the bare `ds2 handoff <run> --into <target>` becomes a usage error.
  (D12) Export also **adopts** gate-passed changes it finds already in the target but not in
  its record — a port copied in by hand — re-pinning their `.openspec.yaml` to `legacy-port`
  and recording them, so reconciliation covers them too. (D13)
- **Parity follows the target** (modified `parity-harness`): for a handed-off run, `parity
  record` and `parity status` use the reconciled keys of the target's port changes, with
  scenarios read from their acceptance entries; `parity prepare` stamps every scenario with
  its hash and the generated harness echoes it, so each verdict records the hash of the
  scenario it witnessed, and a verdict whose scenario has since changed is stale
  (`W_PARITY_STALE`);
  `ds2 parity prepare <target>` regenerates only each active port change's
  `parity/scenarios.json` from its acceptance file. (D4, D5)
- **One-shot dispositions** (modified `disposition-packets`): `ds2 packet set <run|target>
  <key> <disposition> --note <text>` records one disposition — the path a deviation found
  mid-read needs — with the same validation as ingest. (D9)
- **The tracker reads the reconciliation** (modified `extraction-tracker`): for a handed-off
  run, `proposed` and `verified` join over the reconciled keys (refuted keys drop out, added
  keys join through their citations, stale verdicts do not count); items carry their keys'
  trust tiers; STATUS.md and `data/tracker.json` gain per-run reconciliation counts and
  changes archived in the target; `tracker watch` also polls the handoff record and the
  linked target's port changes. (D10)
- **Acceptance files are kept in targets** (modified `package-tests`): in a handed-off target,
  a port change's `tests/acceptance.md` is its parity evidence and is not replaceable by
  framework tests. (D4)
- New findings: `E_HANDOFF_KEY`, `W_HANDOFF_DEVIATION_UNBACKED`, `W_HANDOFF_SPEC_STALE`,
  `W_CITATION_UNRESOLVED`, `W_PARITY_STALE`.

**Out of scope:**
- A paid re-referee that promotes an operator-edited entry back to `verified` (deferred; see
  design Open Questions).
- Seeds for added keys and hand-written port changes: `parity/seed.sql` is unchanged by
  reconciliation; hand-written changes author their own.
- Writing anything back into the run's catalog or rendered rules; the catalog stays the
  record of what extraction produced.
- Detecting drift in the legacy source after handoff.
- Stores, multiple targets, multiple machines.
- `ds2 run --handoff <target>` (decided 2026-11-06: handoff stays a separate, deliberate step,
  since it freezes the run).
- Wiring the generated harness's `act`/`snapshot`/`reduce_state` to `adapters/*.py`: the
  harness still has to be edited to run, as before this change.

## Capabilities

### New Capabilities

- `handoff-reconciliation`: finding port changes in a linked target, comparing them with the
  run's frozen copies, pairing requirements with evidence by key, classifying every key's
  edits, checking citations without runner calls, and the `ds2 handoff check` payload.

### Modified Capabilities

- `parity-harness`: a handed-off run's parity set is its reconciled keys; scenario files and
  harness output carry scenario hashes, verdicts keep the hash they witnessed and go stale
  when it changes; prepare over a target regenerates scenario files from acceptance entries.
- `target-handoff`: the export command moves under the `ds2 handoff` group as `export`;
  derived changes already in the target are adopted; the refusal of a second, unlinked
  target is stated.
- `disposition-packets`: a one-shot `packet set` records a single disposition, including for
  hand-added keys.
- `extraction-tracker`: `verified` counts only current verdicts; handed-off runs climb on
  reconciled keys with trust tiers; the views carry reconciliation counts; watch polls the
  linked target.
- `package-tests`: acceptance files in a handed-off target are kept as parity evidence.

## Impact

- Depends on `add-target-repo-handoff` (the handoff record, the pointer, the `legacy-port`
  schema's key and evidence conventions); apply it first.
- CLI: `ds2 handoff` turns into a group (`export`, `check`); the README, docs, and handoff
  tests move to `ds2 handoff export`.
- New reconciliation module (readers for requirement blocks and acceptance entries, key
  pairing, classification, citation check); the `handoff check` command; parity run loading
  gains the reconciled key set and scenario hashes; prepare gains a target mode; a packet
  `set` command; tracker joins, views, and watch signals; five new findings codes.
- `ParityVerdict` gains an optional scenario hash: additive, older stores still load.
- Tests: stub suites per piece in the default run; an `openspec`-marked end-to-end that hands
  off tiny-cobol, edits the target (one correction, one deviation, one refutation, one added
  key), archives one change with the real `openspec archive`, and asserts the check, parity,
  packet, and tracker results.
- No new dependency; no runner call anywhere in this change.
