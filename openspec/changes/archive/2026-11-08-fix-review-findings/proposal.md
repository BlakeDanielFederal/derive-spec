# Proposal

## Why

A full code review of `src/derive_spec_v2` on 2026-11-08 (five reviewer passes, one per slice)
found about 68 distinct bugs. Most were confirmed by running a script against the stub runner or
a temp workspace. The worst is in extraction, and both real Flask runs have it. Consolidation
records each merged duplicate as folded but never removes it from the confirmed list. In
`flask-realworld`, 15 of the 64 confirmed rules are duplicates; in `flask-realworld-2`, 20 of the
71. Each duplicate got its own `RULE-NNN` card and P0-panel calls, and was grouped and proposed
again. Other findings let mined text escape its fence or forge packet answers, crash a run so that
every resume crashes too, or silently drop drafted changes. They should be fixed together, before
the next real run.

## What Changes

**Runner calls** (new `runner-calls`):
- A reply missing its top-level fields is a schema error that gets a repair. Today any JSON object
  validates as an empty result. (D5)
- When prose surrounds a JSON object, the object is extracted. (D6)
- A non-zero exit counts as a reply only when its text validates. A call that times out on every
  attempt halts with a finding naming `runner.timeout_s`. A runner that cannot start is a setup
  error. (D7)
- The claude runner reads only and runs in safe mode. It ignores the legacy repo's own
  CLAUDE.md, hooks, and MCP servers, and the user's own customizations too. (D8)
- Every journaled reply can be written to the journal.
- Each repair attempt is a new call. (D9)
- A copied or moved run replays its propose calls. (D10)

**Prompts** (new `prompt-rendering`):
- A substituted value containing `{{` no longer crashes rendering. (D3)
- A fence strips every opening and closing marker from its content, anywhere in the text. (D4)
- Mined file paths and rule names enter prompts on one line and inside a fence, as do the group
  name and rationale in drafting prompts. (D4)
- The untrusted-data instruction every prompt carries names every fence as data, not only
  `UNTRUSTED` blocks. (D4)

**Extraction** (new `rule-extraction`; restores `extraction-checkpoints`):
- Merged duplicates leave the confirmed list. (D2)
- A citation may name a path with spaces or parentheses.
- The source fingerprint no longer depends on directory-listing order, and the run-start
  fingerprint is kept.
- Call and cost totals include replayed calls.

**Grouping** (new `rule-grouping`): the mechanical fallback always ends in a valid partition, or
reports `E_GROUP_PARTITION`, which is registered but never emitted today. (D20)

**Drafting** (new `change-drafting`):
- `propose --only <slug>` updates only that group and refuses an unknown slug. Today it drops every
  other change from state.json.
- The gate passes only when every artifact exists, and budget and drafting notes become findings.
- Drafting keeps the `parity:` block in the workspace config.
- Gate repairs keep disposition steering.
- A group whose rules are all skipped is recorded out of scope, not drafted. (D21)
- Drafting prompts carry the workspace config's `context` and per-artifact `rules`. Until now
  only openspec's instruction and template reached the model, though the README said otherwise.
  (D25)
- Every requirement name ends with its rule keys, and the gate checks it, so drafts are ready for
  reconciliation before handoff. (D26)

**Run lifecycle and report** (new `run-lifecycle`, `run-report`):
- On resume, switching `-r` without `-m` drops the old runner's model. A `--target-stack` or
  `--target-architecture` given on resume is applied, with `W_CONFIG_CHANGED`. (D12)
- The `next:` hints from `ds2 status` are commands that run.
- A run records its `--pattern` slice, and `ds2 resume` keeps it. (D27)
- **BREAKING:** `ds2 run --force` moves the old run's outputs aside into
  `.derive-spec/previous/<old-runId>/` instead of reusing them silently. `ds2 group|propose --force`
  is refused. (D11)
- A mistyped runner, a malformed config, and every other setup error exit 2 with JSON under
  `--json`, and write no run state.
- A re-rendered report no longer claims the run was clean, shows P0-only coverage gaps, and names
  the target architecture.
- New: `ds2 status` and `tracker health` warn `W_CATALOG_FOLDED_CONFIRMED` for existing catalogs
  that kept merged duplicates. (D2)

**Packets, carry, and the tracker** (modified `disposition-packets`, `answer-carry-over`,
`extraction-checkpoints`, `extraction-tracker`):
- Recorded text can no longer forge packet markers. Today a mined `suspectedDefect` can record
  `skip` for another rule. (D16)
- An unreadable disposition or parity store is never overwritten. (D15)
- A packet saved with CRLF line endings ingests normally.
- Bulk lists hold only unanswered rules.
- `packet status` treats reconciled hand keys as known.
- A rule moved between port changes is not carried as refuted. (D24)
- `propose` and `packet ingest` refuse a partial catalog.
- Watch:
  - rebuilds when a run crosses the stall threshold or its `carry.json` changes;
  - is no longer frozen by a file that stays unreadable;
  - treats a failed stage as terminal. (D17)
- Feature pages get unique slugs, and pages for removed features are pruned.

**Parity and handoff** (modified `parity-harness`, `implementation-order`, `target-handoff`,
`handoff-reconciliation`):
- Under `http`, response comparison keeps JSON types (`true` ≠ `1`). (D13)
- Redirects are compared, not followed. (D14)
- `parity prepare <target>` writes a placeholder seed for a port change that has none. Today the
  harness exits 2 for every hand-written change. (D18)
- `parity status` over a handed-off run reports key errors instead of a clean change.
- A gate-failed bootstrap keeps its dependency edge.
- A malformed `analysis/depends.json` is `E_CONFIG`, and nothing is written.
- Acceptance files name their dependencies, not an INDEX position that goes stale. (D19)
- Handoff installs the current templates for the target's interface even on the first export.
  (D23)
- Handoff never writes a target config that does not parse. (D22)
- Adopting a change replaces its prepare banner with the handoff banner. (D28)
- A deleted exported change counts as refuted. (D24)
- Smaller fixes restore existing requirements as written (D1); they are listed in tasks.md with
  the requirement each one restores. They include:
  - a null `parity.interface`;
  - harness exit codes on bad URLs;
  - atomic harness writes;
  - packet marker and vocabulary checks;
  - torn journal reads in the tracker;
  - fenced code blocks in the reconcile readers;
  - undecodable target files;
  - type errors in `tracker.toml`;
  - `ParityInterface` built from `INTERFACES`;
  - the README Provenance section naming the legacy-port fork.

**Out of scope:**
- **Rewriting existing runs:** `flask-realworld`, `flask-realworld-2`, and the adopted Go port keep
  their duplicate rules. They are flagged, not renumbered, because renumbering would break their
  dispositions, groupings, proposals, and handoff baseline. (D2)
- **Re-deriving the Flask estate** to get a duplicate-free catalog. It costs real tokens and runs
  only on a separate request.
- **Already-adopted changes keep their prepare banner.** Adoption happens once, so the Go port's
  nine adopted changes are not re-stamped. (D28)
- **Handoff's exact-string guidance dedupe stays:** near-duplicate entries still get appended.
  Every other gap CLAUDE.md lists as known is fixed here: the config `context`/`rules` (D25), the
  `--pattern` slice (D27), keys at the end of names (D26), the README provenance, adopted banners
  (D28), and rule names in packet headings (D16).

## Capabilities

### New Capabilities
- `runner-calls`: one headless runner call: reply extraction and validation, outage vs. model
  failure, adapter isolation, journal writes, repair attempts, and replay across moved runs.
- `prompt-rendering`: template substitution and fencing of untrusted text in every prompt.
- `rule-extraction`: the extract stage's catalog: consolidation, citations, the source fingerprint,
  and run totals.
- `rule-grouping`: the bootstrap-first partition and its fallback.
- `change-drafting`: the propose stage: `--only`, the gate, the workspace config, the context and
  rules that reach prompts, requirement-name keys, repairs, and skipped groups.
- `run-lifecycle`: `ds2 run|extract|group|propose|resume|status`: resume rules including the
  recorded module pattern, `--force`, setup errors, next-step hints, and the duplicate-rule flag.
- `run-report`: PIPELINE_REPORT.md contents when rendered at the end of a run and when re-rendered.

### Modified Capabilities
- `disposition-packets`:
  - marker-safe packet text;
  - store durability;
  - CRLF ingest;
  - bulk lists;
  - stale-key rule for handed-off runs.
- `answer-carry-over`: a moved key is not a refutation.
- `extraction-checkpoints`: `propose` and `packet ingest` join the partial-catalog refusal.
- `extraction-tracker`:
  - watch signals and the stall rebuild;
  - permanently unreadable files;
  - failed stages;
  - feature-page slugs;
  - the duplicate-rule health warning.
- `handoff-reconciliation`: a deleted export's keys are refuted.
- `implementation-order`:
  - gate-failed slugs are known and keep their edges;
  - a malformed `depends.json` is refused;
  - acceptance names dependencies, not positions.
- `parity-harness`:
  - typed response comparison;
  - unfollowed redirects;
  - placeholder seeds over a target;
  - store durability;
  - key errors in handed-off status.
- `target-handoff`:
  - first-export harness templates;
  - config edits must parse;
  - adoption re-stamps the acceptance banner.

## Impact

- **Code:**
  - `runner/` (`__init__.py`, `base.py`, `parse.py`, `claude.py`, `codex.py`);
  - `prompts/__init__.py`, `textio.py`;
  - `models/rules.py`, `models/disposition.py`, `models/parity.py`;
  - `extract/` (`catalog.py`, `pipeline.py`, `shards.py`, `render.py`);
  - `group/__init__.py`;
  - `propose/` (`pipeline.py`, `openspec_cli.py`, `mapping.py`) and `prompts/artifact_*.md`;
  - `models/state.py` (an additive `modulePattern`);
  - `cli.py`, `config.py`, `report.py`, `state.py`;
  - `packet/` (`__init__.py`, `carry.py`);
  - `tracker/` (`__init__.py`, `views.py`, `watch.py`);
  - `reconcile.py`;
  - `parity/` (`__init__.py`, `templates.py`; new harness digests appended to `SHIPPED_DIGESTS`);
  - `handoff/__init__.py`;
  - `findings.py` (new codes `W_CATALOG_FOLDED_CONFIRMED` and `E_RUNNER_TIMEOUT`).
- **Journals:**
  - Every prompt changes once, because the untrusted-data instruction they all embed is reworded
    (D4), and drafting prompts change again (D25, D26). Finished stages never re-run. A run
    started before this change and resumed mid-stage spends that stage's calls once. No run is
    mid-stage today.
  - Journaled payloads hold every field, so D5's required fields replay cleanly.
- **Compatibility:**
  - `--force` now preserves the old outputs under `.derive-spec/previous/` (D11).
  - Generated harnesses get new template digests, and untouched harness sets upgrade by the
    existing rule (D13, D14).
- **Tests:**
  - every finding gets a red-then-green test in the default suite;
  - one opt-in `pytest -m agent` smoke run covers the claude isolation flags (D8). It costs real
    tokens and was approved on 2026-11-08 to run during apply.
