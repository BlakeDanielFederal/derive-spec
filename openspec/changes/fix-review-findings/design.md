# Design

## Context

The motivation is in proposal.md (Why). The specs list the corrected behaviors. This section covers
only the current state that shapes how they are fixed.

- **Call hashes:** `RunnerCall.call_hash` covers the template name, the canonical inputs, the
  sha256 of the rendered prompt, the runner, the model, and the result model's class NAME. It
  does not cover the result model's fields or the runner's argv.
  - On replay, `run_keyed` re-validates the journaled payload against the current result
    model.
  - Journaled payloads are `model_dump(mode="json")` of a validated model, so every field is
    present, defaults included.
- **Grouping and drafting repairs** are new `RunnerCall`s whose inputs carry the gate feedback.
  From the second repair on, the feedback is unchanged, so the key is the same and the bad reply
  replays.
- **Propose call inputs** include `"output": str(output_path)`, an absolute path. `state.outputDir`
  records the run's original location.
- **No run is mid-stage today:**
  - `flask-realworld` (handed off, frozen) and `flask-realworld-2` are both finished.
  - A prompt change therefore costs nothing unless a run is resumed inside the stage whose prompt
    changed.
- **Duplicates in real catalogs:** `apply_consolidation` appends to `self.folded` but never
  removes from `self.confirmed`. Every folded rule in both real catalogs is still confirmed and
  has a `RULE-NNN` id (15/15 and 20/20, checked 2026-11-08).
- **Store reads:** `load_store` (dispositions) and `load_parity` turn any `ValueError` into an
  empty store. `append_*` then rewrites the file from that empty store.
- **`--force`** unlinks only `state.json` and `journal.jsonl`. `_propose_one` sees a change
  directory whose artifacts openspec reports as done, and drafts nothing.
- **Claude CLI:**
  - `claude --help` (installed CLI) documents `--tools <list>`, `--setting-sources
    user,project,local`, `--strict-mcp-config`, and `--safe-mode`.
  - `--safe-mode` disables CLAUDE.md, hooks, MCP, skills, and plugins, and keeps auth and the
    built-in tools.
  - `--bare` skips keychain reads, which would break the subscription login that real runs depend
    on (see the `env -u ANTHROPIC_API_KEY` launch rule).
- **Drafting prompts** embed only openspec's `instruction` and `template` fields. The `context` and
  `rules` that `openspec instructions --json` also returns, taken from the run's config.yaml, are
  dropped, although the README "Configuration" section and the `DEFAULT_RULES` comment say they
  reach the model.
- **Requirement keys:** the specs prompt asks for "(RULE-NNN)" somewhere in the requirement, but
  reconcile reads keys only from the END of the name.
- **The module pattern:** `--pattern` lives only in the config for the current invocation.
  `state.json` has no field for it, so a bare `ds2 resume` re-shards the whole estate.
- **Adoption** rewrites only `.openspec.yaml`, so an adopted change keeps the `DO NOT EDIT` prepare
  banner that exported changes lose.

## Goals / Non-Goals

**Goals:**
- Every finding gets a test that fails before its fix and passes after.
- No finished stage is re-run because of this change. Every prompt changes once (D4's
  untrusted-data rewording), so a run resumed mid-stage spends that stage's calls once.
- Every new failure mode is a registered finding with the 0/1/2 exit convention.

**Non-Goals:**
- Repairing or renumbering existing catalogs (they are flagged, D2).
- Changing reconcile's per-change classification of a moved key. Only carry and the tracker
  learn that a moved key is not refuted (D24).
- New runner features beyond isolation. Making stdin the prompt channel for adapters other than
  codex stays out unless the CLI documents it.

## Decisions

### D1: Deltas only where a spec is silent or wrong
A delta spec is written only where no requirement states the correct behavior, or where a
requirement states the wrong one. Findings that break a requirement as written are code-only
fixes, and each of their tasks names the requirement it restores.
- **Rejected:** one delta per finding. It would restate requirements that are already right and
  grow the main specs with duplicates.

### D2: Remove merged rules; flag existing catalogs, never rewrite them
- **The fix:** `apply_consolidation` removes each merged rule from `confirmed` by identity as soon
  as its group is applied. The rule then never reaches the P0 panel, data objects, ids, grouping,
  or drafting.
- **Detection:** a catalog lists a folded rule as still confirmed when a confirmed rule has the
  folded entry's `name` and `source`.
  - `ds2 status` and tracker health report it as `W_CATALOG_FOLDED_CONFIRMED` (a new code), with
    the count and the confirmed ids.
  - A new helper in `models/rules.py` does the check, so both commands share one rule.
- **Rejected:** rebuilding existing catalogs. It renumbers `RULE-NNN`, which breaks dispositions
  (keyed by id), GROUPINGS.json, requirement keys, and the handoff baseline of `flask-realworld`.
- **Rejected:** deduplicating only at render time. The P0 panel and data-objects calls would still
  be spent, and `rules_result.json` would still be wrong.
- **Compatibility:** for a run resumed mid-extract after consolidation, the post-consolidation
  calls (P0 panel, data objects) get new inputs and are spent once.

### D3: Check placeholders in the template, not in the output
`render` first collects every `{{name}}` in the template text and raises if one has no value. It
then substitutes in one pass and stops scanning the output.
- **Rejected:** escaping braces in values. That changes the prompt text, and so the call key, of
  every prompt whose values hold braces.
- **Compatibility:** every prompt that rendered before renders byte-identically, so no call key
  changes.

### D4: Neutralize every marker, keep paths one-line, fence names
- `fence()` removes every `<<<MARKER` and `MARKER>>>` occurrence anywhere in the content, as the
  plugin's original does. It keeps today's whole-line strip.
- `safe_file` drops a path holding a control character, like any unsafe path. Sharding
  already notes dropped paths per shard, and ordinary paths render as before.
- Rule names and notes in the consolidate, data-objects, lens `already`, and disposition-steering
  blocks go through `one_line()` inside a fence.
- The group name and rationale enter drafting prompts one line each inside a fence. They come
  from the grouping reply. (Added during apply, 2026-11-08, by approval.)
- `untrusted.md` names every fence as data (`<<<NAME` … `NAME>>>`, any name), not only
  `UNTRUSTED`. The prompts fence mined text as RULE, CATALOG, ARCHITECTURE, DISPOSITIONS, and
  others. (Added during apply, 2026-11-08, by approval.)
- **Rejected:** fencing the extractor's file list. It adds nothing once unsafe paths are dropped.
- **Compatibility:** the `untrusted.md` rewording changes every prompt, and so every call key.
  Finished stages never re-run; a run resumed mid-stage spends that stage's calls once. The prompt
  hash pins in `tests/test_prompts.py` are re-pinned once, deliberately.

### D5: Result shapes require their top-level fields
The top-level list fields become required: `rules` on `ExtractorResult`, `verdicts` on
`RefereeBatch`, and `objects` on `DataObjectsResult`, plus each sibling result model's main
field. Unknown top-level keys stay ignored.
- **Rejected:** forbidding extra keys. Harmless additions such as `notes` would cost a repair,
  and the three observed failures (a wrapped reply, a key typo, a codex event) all lack the
  required field anyway.
- **Compatibility:** the class names, and so the keys, are unchanged. Journaled payloads hold
  every field, so they validate on replay. The `StubRunner` default reply `{}` in
  `tests/conftest.py` becomes a per-schema minimal reply.

### D6: Prefer the JSON object in the reply
`parse_reply` tries candidates in order and keeps the first that validates:
1. the whole text;
2. each fenced code block;
3. the balanced object or array at each opener, scanning every `{` and `[`, longest first.

If none validates, the first parse error is reported. JSONL is a candidate only when every
non-empty line is an object; the last object is used.
- **Rejected:** taking the last balanced object. Some replies echo the schema example after the
  answer.

### D7: Silent means the model never answered usably
- **Non-zero exits:** in `run_keyed`, an attempt with `not result.ok` counts as a reply only when
  its text validates; otherwise it is silent.
- **Timeouts:** when every attempt timed out, `RunnerUnavailable` carries
  `E_RUNNER_TIMEOUT` (a new code) naming `runner.timeout_s`, and the CLI reports that code instead
  of `E_RUNNER_UNAVAILABLE`. Nothing is journaled, so raising the timeout and resuming retries the
  call.
- **Start failures:** `Runner.run` catches `OSError` and returns a result marked `start_failed`.
  `run_keyed` raises a setup error (`E_RUNNER_FAILED` naming the OS error, exit 2) without
  journaling.
- **Codex stdin:** codex passes the prompt on stdin (`codex exec … -`) if `codex exec --help`
  documents it; otherwise its argv stays as is.
- **Rejected:** journaling a null after N timeouts. The shard would become a permanent gap that a
  resume never retries, even after the timeout is raised.
- **Compatibility:** argv is not in the key.

### D8: Claude read-only isolation in safe mode
A read-only call adds `--tools Read,Grep,Glob --safe-mode --strict-mcp-config` and keeps
`--disallowedTools` as a second guard. `ds2 doctor` reports a claude CLI whose `--help` lacks
`--tools` or `--safe-mode`. Chosen by the user on 2026-11-08.
- **What safe mode turns off:** CLAUDE.md, skills, plugins, hooks, and MCP servers. Auth, model
  selection, and the built-in tools keep working, per the CLI's documentation.
- **Your settings too:** the user's own `~/.claude` customizations no longer apply to pipeline
  calls. That is deliberate, so pipeline calls are reproducible.
- **Rejected:** `--setting-sources user`. Whether it stops project CLAUDE.md discovery is not
  documented, and it keeps user-level hooks in pipeline calls.
- **Rejected:** `--bare`. It skips keychain auth, and real runs use claude's own login.
- **Rejected:** a neutral cwd with `--add-dir`. Prompts cite repo-relative paths.
- **Compatibility:** argv is not in the key.

### D9: Repairs from the second on carry their attempt number
Grouping and gate-repair call inputs gain `"attempt": n` only when n ≥ 2, so the first draft and
first repair keep today's inputs. Their keys still change once, with every prompt (D4).
- **Rejected:** numbering every attempt. It is no better, and the inputs would differ for no
  reason.

### D10: Propose keys use the change-relative path
The drafting inputs' `output` becomes the change-relative path, so a copied or moved run replays
its drafts.
- **Rejected:** a lookup that falls back to the pre-change key. D25 and D26 change every drafting
  prompt, so a pre-change key can never match, and the fallback would be code with no effect.
  (Dropped on 2026-11-08 by the user's approval.)
- **Rejected:** rewriting the journal. It is append-only.
- **Rejected:** keeping absolute paths. A copied run would re-spend every draft.

### D11: `--force` moves the earlier run aside; stage commands refuse it
`ds2 run --force` and `ds2 extract --force` move the earlier run's generated or recorded files
into `.derive-spec/previous/<old-runId>/`, keeping relative paths (adding `-2`, `-3` when the
directory exists):
- `.derive-spec/state.json`, `journal.jsonl`, `dispositions.json`, `carry.json`, `parity.json`;
- `analysis/`;
- `PIPELINE_REPORT.md` and `DISPOSITION_PACKET.md`;
- `openspec/changes/derive-*` and `openspec/INDEX.md`.

`.derive-spec/parity/`, which holds the filled adapters, and `openspec/config.yaml` stay where
they are. So do the operator's own inputs under `analysis/`, namely `topology.json` (read when
sharding) and `depends.json` (authored edges); everything else in `analysis/` moves. That
exception was found during apply. The payload gains `movedAside`.

`ds2 group|propose --force` exit 2 with `E_CONFIG` naming `ds2 run <src> --force` and `propose
--only <slug> --redraft`. The handed-off check runs first, so `E_HANDOFF_FROZEN` still wins.
- **Rejected:** deleting the outputs. It loses recorded human answers.
- **Rejected:** refusing while outputs exist. `--force` would become useless.
- **Rejected:** stage-scoped resets. A stage reset would have to drop that stage's journal lines,
  but the journal is append-only.

### D12: Resume settings
- **Runner switch:** in `_prepare`, when the runner is asked for and differs from the recorded one
  and no model is asked for, `cfg.runner.model` becomes `None` (the runner's default) and the model
  change is warned too.
- **Target inputs:** a `--target-stack` or `--target-architecture` asked for by flag or by config
  (`model_fields_set`) that differs from `state.target` replaces it, with `W_CONFIG_CHANGED`.
- **Dead code:** the dead `configSha256 … pass` branch is removed.
- **Rejected:** refusing target changes on an existing run. Choosing the target after extraction
  is the normal flow.

### D13: Typed comparison for responses only (confirmed 2026-11-08)
The harness compares the normalized responses through a type-preserving encoding (canonical JSON,
where `true`, `1`, and `1.0` differ), and `first_difference` reports type differences. State
keeps today's equality, because read-state adapters return driver types (an SQLite `1` against a
Postgres `true`). That normalization belongs to the adapter.
- **Rejected:** strict typing for state too. Every cross-database boolean would fail.
- **Compatibility:** a new harness digest is appended to `SHIPPED_DIGESTS`, and untouched harness
  sets upgrade by the existing rule.

### D14: Redirects become the response
The `http` client's opener uses a redirect handler that returns the 3xx answer. `Client.call`
returns `Response(status, {"location": <Location>})` for it, ignoring the redirect body, so
adapters keep unpacking `(status, body)`. This ships in the same new digest as D13.
- **Rejected:** adding a third field to `Response`. It breaks adapters that unpack two values.

### D15: Stores never overwrite what they cannot read
- `load_store` and `load_parity` return empty only for a missing file, and raise a typed
  unreadable-store error otherwise.
- Appenders refuse with `E_CONFIG` and exit 2.
- `propose`, `packet status`, and `parity status` report `E_CONFIG`.
- The tracker reports the run's store as unreadable through its structured skipped flag (D17) and
  joins nothing from it.
- **Rejected:** backing up and starting fresh. The answers would vanish from every reader without
  a finding.

### D16: Packet text cannot forge markers
- Every single-line packet field goes through `_safe`: the rule's name, category, priority, and
  source, the labels, the group's name, slug, and capability, and the carried lines.
- In notes regions, `-->` is neutralized in recorded and carried notes.
- Ingest:
  - normalizes CRLF and CR first;
  - counts begin and end markers per id independently;
  - scans boxes outside the notes span;
  - checks the vocabulary per item kind;
  - records nothing for an item that has any finding.
- A packet with its header and no readable items is `E_PACKET_TAMPERED`.
- Answered clean rules leave the bulk list.
- `packet status` adds the reconciled keys to its known keys for a handed-off run.
- **Rejected:** verifying each ingested id against a build manifest in the header. Once the build
  cannot emit a forged marker, neutralizing is enough, and the header stays human-readable.

### D17: Watch signals, torn reads, and failed stages
- **Stall crossing:** the watch signature adds `floor(age / stall)` per unfinished run, so
  crossing the stall threshold triggers a rebuild.
- **Carry store:** `carry.json` joins `SIGNAL_FILES`.
- **Torn reads:** a read failure is torn only while the failing file's `(mtime, size)` changed
  since the previous pass, for at most 3 passes. After that it is reported as skipped and the
  views rebuild. The torn state is a structured flag on the skipped finding; nothing matches on
  message text.
- **Failed stages:** a failed stage is terminal. It is excluded from the stall lint, and
  `--until-done` counts the run as finished.
- **Journal decoding:** journal reads decode per line with replacement, in `_newest_call` and
  `Journal.__init__`.

### D18: A placeholder seed for target port changes
`parity prepare <target>` writes `-- ds2: no data objects recorded for <change-id>; add seed rows
by hand` into `parity/seed.sql` when the file is absent.
- **Rejected:** a harness that treats a missing seed as empty. The spec keeps an unreadable seed a
  setup error, so a mistyped path stays loud.

### D19: Dependencies are named, not numbered
- The dependency graph is built over every proposed change, so an edge to a gate-failed change
  survives. INDEX.md still lists only gate-passed changes.
- The confirm-deps section names each dependency with `gate-passed` or `pending`, points at
  `openspec/INDEX.md`, and drops `INDEX position N`.
- `depends.json` must be a dict of str to list of str. Anything else is `E_CONFIG`, raised before
  INDEX or any acceptance file is written, just as for `E_PLAN_CYCLE`.
- **Rejected:** keeping frozen changes' numbers stable across regenerations. That needs a persisted
  numbering, and the spec says numbers come from the sort.
- **Compatibility:**
  - Scenario hashes cover only the entries, not confirm-deps, so recorded verdicts stay current.
  - Acceptance files that were already handed off keep their old text.

### D20: Complete the grouping fallback
After the model attempts, the fallback runs in this order:
1. drop unknown ids;
2. dedupe ids, keeping the first occurrence;
3. keep the first bootstrap group, clear the flag on the others, and move it first;
4. suffix duplicate slugs with `-2`, `-3`;
5. merge undersized capability groups into the next capability group, else the previous one,
   never into the bootstrap group;
6. put missing ids into `misc-<category>`.

The partition check exempts the bootstrap group from the two-rule minimum. If the check still
fails, the stage reports `E_GROUP_PARTITION` and is recorded as failed, and `propose` refuses.
- **Compatibility:** finished runs' GROUPINGS.json is never regrouped.

### D21: Drafting fixes
- **`--only`:** results merge through `_record_change`; the stage status changes only when every
  group has a recorded change; an unknown slug is refused before any write.
- **The gate:** it also requires every artifact in `osc.status` to be done and non-blank. Budget
  and draft notes are kept apart and re-appended after each validate, and are emitted as findings.
- **The config:** `write_config` merges `{**existing, "schema", "context", "rules"}`.
- **Steering:** the steering block is computed once per artifact and passed to the draft and to
  every repair.
- **A redraft reopens the stage:** found during apply. `--only <slug> --redraft` deletes the
  change and its record, so an outage partway through left a done stage missing a change. The
  redraft now marks the propose stage not done until the change is recorded again.
- **Repairs show the failures:** found during apply. The four drafting templates had no
  `{{feedback}}` placeholder, so a gate repair never showed the model which issues failed; they
  were only part of the call key. The templates gain `{{feedback}}`, rendered as a header
  ("your previous draft failed the gate; fix every issue listed") followed by the issues one line
  each inside a fence, because issues can quote model or mined text, such as requirement names.
- **Skipped groups:** a group whose rules are all skipped gets no change and is listed under the
  payload's `outOfScope`.
- **Partial catalogs:** `propose` and `packet ingest` call `partial_finding` first.
- **Compatibility:** D25 and D26 already change every drafting prompt, so the steering block adds no
  extra re-spend.

### D22: Handoff config edits must parse
Every edit path is followed by a parse check: the `_set_block` edits for `schema` and `context`,
and the `operations` re-dump fallback. The edited text must `safe_load` to the intended merge;
otherwise nothing is written and `W_HANDOFF_KEPT` names the keys.
- **Rejected:** re-dumping the whole file as block YAML. It discards the user's formatting and
  comments.

### D23: Absent harness files follow the run's set
Handoff passes `absent_from=run_files` only when the run's set is not entirely shipped texts.
Otherwise the absent files are the current templates for the target's interface.
`install_harness` writes through the atomic writer.

### D24: Moved keys and deleted exports
- **Deleted exports:** `reconcile` adds a removed port change for each exported or adopted change
  in the record that is found in neither `changes/` nor the archive. Its keys are `refuted` unless
  another port change carries them.
- **Moved keys:** carry's `_judged_sources` and the tracker share one rule: a derived key present
  in any port change of the target is not refuted, and a derived key found outside its origin
  change is moved, not added by hand.

### D25: Drafting prompts embed the workspace's context and rules
`artifact_call` renders two trusted blocks before the template: a "Project context" block holding
the instructions payload's `context`, and an "Artifact rules" block holding its `rules` for the
artifact being drafted. The repair prompt carries the same blocks. These are config text the
operator controls, not mined text, so they are not fenced. The `DEFAULT_RULES` comment and the
README "Configuration" section are corrected to describe this.
- **Rejected:** reading `cfg.openspec.context` directly. The workspace `config.yaml`, which the
  operator may edit and which openspec reports back, stays the single source.

### D26: Keys at the end of requirement names, checked at the gate
- The specs prompt and the `DEFAULT_RULES` specs entry require `### Requirement: <name> (RULE-NNN)`,
  or `(RULE-017, RULE-039)` when one requirement covers several rules.
- The gate adds a key check alongside capability coverage. It reads the requirement names with
  `reconcile.read_requirements` and `requirement_keys`, so drafting and reconciliation share one
  parser.
- The check fails when a name carries no trailing key, or a key that is not one of the group's
  rules. The issue is routed to a specs repair.
- **Rejected:** a prompt-only fix. A draft that misses it would surface only after handoff, as
  `E_HANDOFF_KEY`.

### D27: The module pattern is recorded
`RunStateDoc` gains `modulePattern: str | None = None`, an additive field. It is set at run start
from the effective config. On an existing run, the asked-for rule of D12 applies: a `--pattern`
flag, or `extract.module_pattern` set in the config file, wins with `W_CONFIG_CHANGED`; otherwise
the recorded pattern is used. A state written before this change reads as `None`, which means the
whole estate, as before. The README "Resume is exact" paragraph and the CLAUDE.md note are updated.

### D28: Adoption re-stamps the acceptance banner
When an adopted change's `tests/acceptance.md` begins with the prepare banner, handoff replaces
exactly those banner lines with the banner `export_change` writes, through the same function. The
record's hashes are taken after the re-stamp. No other line is written.
- **Not migrated:** changes adopted before this change are not re-adopted, since adoption happens
  once. The Go port's nine changes keep their prepare banner, which reconcile ignores, because a
  banner is not an entry.
- **Rejected:** re-stamping on every export. It would break "Exported changes are write-once" for
  changes the operator owns.

### D29: Fingerprints stay comparable across the sort
The sorted walk changes the `manifestSha` of any tree whose filesystem lists sibling directories
out of name order. The local ncr-dev run is one: `9a128f…` was recorded, and the sorted walk gives
`c69d34…`. The Flask runs very likely change too.
- **Record both:** `snapshot_source` hashes one walk two ways. `manifestSha` is the sorted walk
  (canonical). `SourceSnapshot.legacyManifestSha`, an additive field, is the filesystem's listing
  order, exactly what runs before this change recorded. It is kept only when it differs.
- **Match either:** two snapshots are the same source when either recorded value of one equals
  either recorded value of the other (`SourceSnapshot.same_source`). The carry guard
  (`E_CARRY_SOURCE_CHANGED`) and extract's `W_SOURCE_CHANGED` check both use it, so a pre-change
  run still carries into, and resumes over, the unchanged tree.
- **Compatibility:** a copy of a tree that lists its directories differently still fails to match
  a pre-change run, as it did before. Only runs recorded after the change match across copies.
- **Rejected:** re-recording old runs' snapshots. The run state of a handed-off run is frozen, and
  the carry guard reads run A as it was recorded.

## Risks / Trade-offs

- [Safe mode might disable something a pipeline call needs] → the CLI documents auth, model
  selection, and the built-in tools as unaffected, and the pre-approved smoke test (task 12.1)
  proves it on a real call. If it fails, the apply stops and reports instead of switching flags.
- [Every drafting prompt changes (D25, D26)] → finished stages never re-run. Only a redraft or a
  resumed propose over an older run spends its drafting calls again, once per change.
- [The key check can cost specs repairs] → the prompt now asks for exactly the shape the check
  reads, and the check's issue text names the fix.
- [Moving outputs aside grows the run directory on every `--force`] → it is a deliberate restart.
  The moved path is printed so it can be deleted by hand.
- [Required result fields cost a repair when a model omits an empty list] → the prompts already
  show every field. A repair is cheaper than silently losing a shard.
- [Typed response comparison may turn existing `same` verdicts into `failed` on re-run] → that is
  the intended correction. It reaches only workspaces whose harness upgrades, and edited sets keep
  their harness with `W_PARITY_HARNESS_KEPT`.
- [The large change surface] → tasks are grouped per area, each group ends in a green gate, and
  each finding gets its own red test first.

## Migration Plan

- **No data migration:** state and stores gain no required fields. Payloads gain `movedAside` and
  `outOfScope`, both additive.
- **Existing runs:** after the fix, `ds2 status` on each real run reports
  `W_CATALOG_FOLDED_CONFIRMED`. That is the visible signal for the duplicates. Re-deriving is the
  remedy, into a new output dir or with `--force` (which now moves the old run aside).
- **Adopted changes:** already-adopted changes keep their banner (D28).
- **Rollback:** revert the commits. Runs written by the fixed version stay readable by the old
  one, since the moved-aside directory is ignored and the codes are additive.
