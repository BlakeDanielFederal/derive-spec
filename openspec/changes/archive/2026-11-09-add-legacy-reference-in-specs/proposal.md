# Proposal

## Why

A drafted spec names each requirement's rule key, `(RULE-016)`, but not where the
behavior lives in the legacy code. The location exists in three other places (the
design's Rule Details line, `tests/acceptance.md` once parity is prepared, and
`analysis/BUSINESS_RULES.md`), so a reader of the spec alone has to open another file
to find the code they are porting. On the third Flask RealWorld run, 57 requirements
across 8 changes carry no path and no anchor, and the anchor reaches the package only
when `parity prepare` writes the acceptance file.

Citations were kept out of requirement text on purpose: `ds2 handoff check` tells a
correction from a deviation by which file changed (spec = contract, acceptance entry =
evidence), so a citation inside requirement text would make every citation fix look
like a contract change. The fix is a labeled evidence line that sits with the
requirement but is not part of what is compared.

## What Changes

- **Drafted specs carry a legacy line per key.** ds2 writes, under each requirement's
  description and before its first scenario, one line per rule key, built from the
  rule card's citation, anchor, and other sightings:

  ```markdown
  **Legacy**: RULE-012 — `conduit/user/views.py:63-64` in `update_user`; also cited `conduit/user/views.py:57-66`
  ```

  (RULE-012 as the third Flask run cited it; a rule with no other sightings ends
  after its anchor, and a module-level rule has no `in` part.)

  ds2 writes it after the drafting call returns, from the catalog, never by the
  model: no prompt changes, no call key changes, nothing re-spent (D1, D2).
- **The line is evidence, not contract.** openspec already reads `**Label**: value`
  lines as metadata, outside the 500-character requirement text and the SHALL/MUST
  check (D3). ds2's requirement reader leaves the line out of the compared text, so
  adding, fixing, or deleting it classifies the key `untouched` (D4).
- **Dependent drafts never see the line.** The tasks prompt embeds the written spec;
  the line is removed from that copy, so the tasks call key is unchanged (D2).
- **Spec and evidence stay in step.** `ds2 handoff check` warns
  `W_SPEC_CITATION_DRIFT` when a requirement's legacy line names ranges that differ
  from its key's acceptance entry, or names a key the requirement does not carry
  (D5). A requirement with no line is not a finding, so existing targets and
  hand-written changes are unaffected.
- **A citation fix is not a stale spec.** Fixing only an acceptance entry's
  `Citation:` line keeps the key `evidence-only` but no longer warns
  `W_HANDOFF_SPEC_STALE`: requirement text holds no citation, and a legacy line left
  on the old range is reported as drift instead (D9).
- **The legacy-port schema describes the line.** The specs instruction and template
  show it, state that it mirrors the acceptance entry, and allow the legacy anchor
  there while the rest of the spec still avoids internal names (D6).
- **Existing runs get the line for free.** `ds2 propose <run> --only <slug>
  --redraft` replays every drafting call from the journal and writes the line (D7).
  Handed-off runs stay frozen; their targets are not rewritten.

Out of scope: adding the anchor to the design's Rule Details line (the spec line
carries it); rewriting specs already in a target (the Go RealWorld port keeps its specs
as they are); a new classification for citation-only edits; any change to verdict
currency (a citation fix still marks the key's recorded verdicts stale); any change to
extraction, the catalog, or parity verdicts; a new `ds2` command. Design decisions
D1–D9.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `change-drafting`: drafted specs gain a legacy line per requirement key, written by
  ds2 from the catalog, invisible to dependent drafting prompts.
- `handoff-reconciliation`: the requirement reader excludes legacy lines from the
  compared text and reads them onto the requirement; `W_SPEC_CITATION_DRIFT` reports a
  line that disagrees with its acceptance entry; an entry edit confined to its
  `Citation:` line no longer reports `W_HANDOFF_SPEC_STALE`.
- `legacy-port-schema`: the specs instruction and template define the legacy line as
  evidence that mirrors the acceptance entry.

## Impact

- Code: a small shared module for the line's grammar (write, remove, read);
  `propose/pipeline.py` (write after each specs draft, remove when embedding the spec
  as a dependency); `reconcile.py` (`read_requirements`, the drift check, `read_entries` and the
  stale-spec condition);
  `findings.py` (`W_SPEC_CITATION_DRIFT`); the legacy-port bundle (`schema.yaml` specs
  instruction, `templates/spec.md`).
- Runs: no prompt, journal, or call-key change. New runs and redrafted changes get the
  line; finished runs keep their specs until redrafted.
- Targets: untouched schema copies upgrade on the next `ds2 handoff export` (the
  existing hash record); exported specs carry the line into the target, where
  `openspec archive` keeps it in the main spec.
- Docs: README (propose output, legacy-port schema section, handoff check findings),
  `docs/architecture.md`.
