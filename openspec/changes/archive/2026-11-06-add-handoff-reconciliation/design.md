# Design

## Context

`add-target-repo-handoff` leaves a run frozen and linked to a target: `handoff.json` lists the
exported changes with a sha256 per file, the target's `.derive-spec/run.json` points back,
and every exported change runs under `legacy-port`, whose convention is that an acceptance
entry (`## <KEY> — <name>` with Given/When/Then/Edge cases/Citation) records what legacy
does and a requirement named `… (<KEY>)` records what the new system shall do. The operator
works alone on one machine and fixes derived changes in place before applying them.

Parity today is closed over the run: `gate_passed_changes()` reads the run state,
`_scenarios_payload()` rebuilds each change's scenarios from the catalog on every call (the
`scenarios.json` on disk is never read), and the store keys verdicts by (change, rule id)
with no record of what the scenario said. The tracker joins run directories only. Two facts
checked while designing: a derived spec scenario is the runner's paraphrase of its rule card
(for example "THEN its favorites count is 3" against `favoritesCount = len(favoriters.all())`),
so spec and evidence never compare equal; and `openspec show <id> --type change --json`
answers "not found" for an archived change, under both its dated and undated id.

## Goals / Non-Goals

**Goals:**
- Every edit an operator makes in the target is classified deterministically, from the files alone
- Parity checks the evidence as it stands in the target, and a verdict never vouches for evidence it did not see
- Coverage asserted by a person or an agent is never shown as machine-verified
- Zero runner calls; the run's catalog stays untouched

**Non-Goals:**
- Paid re-verification of edited entries
- Seeds for added behavior
- Legacy-source drift detection
- Writing back into the run's catalog or rendered rules

## Decisions

**D1 — The baseline is the frozen run copy, read the same way on both sides.** The check
compares each target change with the run's copy of the same change, using one reader for
requirement blocks (`### Requirement:` through its scenarios) and acceptance entries, with
whitespace runs collapsed. Alternatives: (a) compare with the catalog. Rejected — spec
text is a paraphrase of the rule card, so every key would look edited. (b) Read specs with
`openspec show --json`. Rejected — it cannot read archived changes (verified), and diffing
two outputs of one reader cancels that reader's quirks, which two different readers would not.

**D2 — Intent comes from which file changed.** Requirement and entry both changed:
correction. Requirement only: deviation (needs a `change` disposition). Entry only: the
evidence was fixed but the spec was not (`W_HANDOFF_SPEC_STALE`). Both removed: refuted.
Requirement removed, entry kept: omitted (needs a `skip` disposition). Alternatives:
(a) compare spec meaning with evidence meaning. Rejected — not deterministic, and it would
need runner calls. (b) Ask the operator to declare intent per edit. Rejected — the file they
edited already says it, and a correction must touch the entry anyway.

**D3 — Keys live in names and headings; hand keys are change-scoped.** A requirement's keys
are the comma-separated keys of the parenthesized suffix of its name; an entry's key is the
`<KEY>` of its heading. Keys pair many-to-one: ds2's own drafts give one requirement two keys
(`(RULE-017, RULE-039)`) and spread one key over two requirements (checked on the Flask
RealWorld run: 69 requirements, 4 with two keys, keys repeated across requirements), so only
a second entry for a key is an error, never a second requirement.
Hand-added keys are `<change-id>/h<N>`, allocated by the author with no coordination.
Alternatives: (a) a run-wide counter (`RULE-H001`). Rejected — it needs a ds2 call at
authoring time and buys nothing for one operator. (b) Key by requirement text. Rejected — a
correction changes the text, which is exactly when the key must stay stable.

**D4 — For a handed-off run, the target's acceptance entries are the parity source.** The
parity set is the reconciled keys of the target's port changes; scenarios come from their
acceptance entries. `ds2 parity prepare <target>` regenerates each active port change's
`parity/scenarios.json` from them, so the harness input format only gains a per-scenario
`hash` (D5), which harness copies written earlier ignore. In a target,
acceptance files can therefore no longer be swapped for framework tests (modified
`package-tests`). Alternatives: (a) keep the catalog as the source. Rejected — corrections
would never reach parity. (b) Have the harness read acceptance markdown directly. Rejected —
the harness is a write-once file the operator may have edited, and changing its input would
break filled-in copies.

**D5 — Verdicts carry the hash of the scenario they witnessed; a mismatch is stale.**
`parity prepare` (run and target mode, one normalization over Given, When, Then, edge cases,
citation) stamps each scenario in `parity/scenarios.json` with its sha256 as `hash`; the
generated harness copies it onto each verdict as `scenarioHash`, beside `change`; `parity
record` stores that echoed hash — or, for a verdict without one (a harness copy written
before this change), the hash of the key's current scenario — and warns `W_PARITY_STALE` at
once when an echoed hash is not the current one; `parity status` treats a mismatch as no
current verdict (`W_PARITY_STALE`). Alternatives: (a) invalidate every verdict of a change on
any edit to it. Rejected — fixing one entry's typo would re-open every rule of the change.
(b) Hash only at record time. Rejected — an entry edited between the harness run and
`parity record` would be stamped with evidence the harness never ran, the exact case the
goal rules out.

**D6 — Trust tiers from a zero-call citation check.** Untouched derived entries keep
`verified` (two readers and a referee already judged them). Corrected, evidence-only, and
added entries are checked mechanically — a relative path inside the legacy source root (taken
from the run state), an existing file, `start ≤ end ≤` its line count — and become `resolved`
or `asserted` (`W_CITATION_UNRESOLVED`). Alternative: treat operator edits as verified.
Rejected — an agent asked to fix a spec writes citations too, and an invented range looks
the same as a real one until it is checked.

**D7 — Discovery is by schema, across active and archived changes.** The check walks
`openspec/changes/` and `openspec/changes/archive/`, keeps changes whose `.openspec.yaml`
names `legacy-port`, maps `<date>-<id>` archive names back to ids, and treats non-exported
port changes as hand-written (every key `added`). Alternative: check exported changes only.
Rejected — a hand-written port change opted into the schema to get parity, and would get
none.

**D8 — The check is read-only.** `ds2 handoff check` writes nothing anywhere; only
`parity prepare <target>` writes, and only `parity/scenarios.json`. The check's warnings
never block anything: `parity record` still refuses an unbacked `expected_diff` with
`E_PARITY_UNBACKED`, which remains the enforcement point.

**D9 — A one-shot disposition command.** `ds2 packet set <run|target> <key> <value> --note`
appends one entry to the run's store with provenance `set`, validated as ingest validates,
accepting hand keys from the reconciled set. Alternatives: (a) a packet round-trip
(build, answer, ingest) for one rule. Rejected — too heavy for a deviation found mid-read.
(b) Disposition markers inside the target's design.md. Rejected — a second disposition path,
in a file agents edit freely.

**D10 — The tracker reads the reconciliation, and it measures extraction.** For a handed-off
run, the ladder's `proposed` and `verified` join over the reconciled keys (refuted keys drop
their files back, added keys join through resolved citations, stale verdicts do not count),
items carry tiers, and each handed-off run's row counts every classification plus changes
archived in the target. Since every in-place fix is a judgement on the extraction,
corrected, refuted, and added counts per run are its precision and recall signal. `tracker
watch` adds the handoff record and the target's port change files to its signals.
Alternative: a separate metrics command. Rejected — the tracker is already the rollup, and
the counts belong beside coverage.

**D11 — Removing only the evidence is an error, not an intent.** A requirement whose key has
no entry is `E_HANDOFF_KEY`: a behavior the new system promises with nothing recording what
legacy does. Alternative: treat it as a refutation of the evidence. Rejected — there is no
sound parity scenario left, and silently dropping the key from parity would hide that.

**D12 — `handoff` becomes a command group.** `ds2 handoff export <run> --into <target>` is
today's command, renamed with its options unchanged; `ds2 handoff check <run|target>` is new;
the bare `ds2 handoff <run> --into <target>` is a usage error. Alternatives: (a) a top-level
`ds2 reconcile`. Rejected — it splits the verbs of one link across unrelated names. (b) A group
whose callback still accepts the old form. Rejected — a positional before the subcommand is
ambiguous (a run directory named `check`) and group options parse before subcommands, so the
old form would work only sometimes. The rename breaks the old invocation; accepted for one
operator, with the README and docs updated in this change.

**D13 — Handoff adopts derived changes it finds already in the target.** A gate-passed change
present in the target (active or archived) but absent from the record is adopted: its
`.openspec.yaml` schema line becomes `legacy-port`, and the record lists it as adopted with
the hashes of its files as found; nothing else in it is written, so its acceptance banner
stays as found. Reconciliation then treats it like an export, with the run copy as baseline.
Alternatives: (a) keep it untouched, as `add-target-repo-handoff` did. Rejected — a port
started by hand before handoff existed (the Go RealWorld port: nine changes, eight archived)
would be linked with an empty parity set, so `parity record` would refuse its verdicts.
(b) Re-export over it. Rejected — it overwrites the operator's work. (c) A separate
`handoff adopt` verb. Rejected — export already sees which changes are present and
unrecorded, and a second verb is a step that is easy to skip.

## Compatibility

- `ds2 handoff <run> --into <target>` becomes `ds2 handoff export <run> --into <target>`
  (D12): not additive, and the only break in this change.
- A gate-passed change already in the target but not in the record is now adopted (its
  `.openspec.yaml` re-pinned) where `add-target-repo-handoff` left it untouched; it affects
  only targets holding derived changes copied in by hand. `HandoffExport` gains an optional
  `adopted` flag: older records load.
- `parity/scenarios.json` gains a per-scenario `hash` and the harness template echoes it as
  `scenarioHash`: additive. Harness copies written earlier are write-once and keep their
  text; their verdicts are stamped with the current scenario's hash at record time.
- Otherwise additive. Runs without a handoff record behave exactly as before: parity rebuilds from the
  catalog, status and record are unchanged, the tracker joins as today.
- `ParityVerdict.scenarioHash` is optional; existing stores load. A verdict without a hash
  counts as current only when its key is `untouched` or the run was never handed off.
- `parity prepare <run>` is unchanged (and still skips exported changes, per
  `add-target-repo-handoff`); `parity prepare <target>` is new.
- No change to the catalog, groupings, journal, or any propose output.

## Risks / Trade-offs

- [Operators edit both files for what was really a deviation (or the reverse)] → the
  classification reports what was edited; it cannot know intent beyond that. The schema text
  states the convention, and the deviation/omission warnings point at the disposition step.
- [The requirement-block reader drifts from openspec's own parser] → it is only used to
  compare like with like; the strict validate gate (from the handoff change) still uses
  openspec's parser for correctness.
- [Large targets make watch polling heavier] → signals use modification time and size of
  port change files only; target-only changes are not polled.
- [A requirement shared by two keys: correcting one key edits the other's requirement too, so
  the other reads as a `deviation`] → the warning names that key; the operator splits the
  requirement (one key each) or records the disposition. Classification stays mechanical.
- [A deleted acceptance file makes every requirement an `E_HANDOFF_KEY`] → intended: the
  evidence is the parity source, and its loss must be loud.

## Migration Plan

None. Apply after `add-target-repo-handoff`. Rollback removes the check, the prepare target
mode, `packet set`, and the tracker joins; recorded hashes stay in the store as ignored
fields.

## Open Questions

- Whether a paid `ds2 handoff referee <key>` should later promote a `resolved` entry to
  `verified` by reusing the referee prompt. Decided 2026-11-06: deferred until after this
  change; the tier field already has room for it.
