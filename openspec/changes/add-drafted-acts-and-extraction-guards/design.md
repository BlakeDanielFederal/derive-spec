# Design

## Context

See proposal.md — Why. What shapes the approach:

- The harness (`parity/templates.py`) is generated, stdlib-only, and run by the project. Per scenario it seeds both systems, calls `perform(client, side, scenario)` from `adapters/act.py`, reads both states, and compares legacy with the port. `evaluate()` never reads the scenario's `expected`.
- Parity, packet and tracker spend zero runner calls. Runner calls go only through `run_keyed()`: schema-validated, journaled, keyed by template + inputs + prompt + runner + model + schema.
- Runners never write files. Mined text re-entering prompts is fenced.
- A scenario carries `hash` (Given/When/Then/edge cases/citation). A verdict counts only for the hash it witnessed.
- The harness set is upgraded while every file is one ds2 shipped (`SHIPPED_DIGESTS`), and kept whole once any file is edited.
- A handed-off run is frozen: its change directories are never rewritten, and its parity set comes from the target's acceptance entries.
- User premise: legacy is always runnable.

Measured on the Go rig: 73 acts, 70 straight-line, all HTTP, built from seven helpers (register, login, token-of, create article, …). Three acts need something HTTP cannot do (a forged token, a direct insert).

## Goals / Non-Goals

**Goals:**
- One act per rule, as data, usable unchanged for parity, the legacy-only check, coverage and mutation.
- Every model-drafted value is checked mechanically before the harness can act on it.
- ds2 still never runs, instruments or edits legacy.
- A run without an acts store behaves exactly as today.

**Non-Goals:**
- Proving a guard result is right. Guards flag acts for a person to look at.
- Coverage of rules that were never extracted (see proposal — Out of scope).
- Any change to existing prompts, call keys, or the verdict rule.

## Decisions

### D1 — Drafting is its own command, not a stage

`ds2 acts draft <run>` runs any time after extract is done. It goes through `_prepare` like a stage command (recorded runner and model, journal, budgets, invocation record), and records `state.acts` counts. It is not in the `Stage` enum and `ds2 run` / `resume` do not call it.

Rejected: a fourth stage inside `ds2 run` — every run would pay for acts whether or not anyone runs legacy, and stage order, resume hints and the tracker ladder would all move. Rejected: drafting inside `parity prepare` — prepare is zero-call and runs after propose; the legacy-only check is most useful before propose.

### D2 — One call per batch, a new template

Rules are batched in catalog order, `acts.batch_size` per call (default 6, the referee's batch). The prompt (`draft_acts.md`, embedding `untrusted.md`) carries each card with its cited lines inside the RULE fence, as the referee prompt does, and the call is read-only in the legacy root so the model can read routes and serializers. Inputs: the rule refs and the interface. The schema is `{acts: [{ruleRef, steps, expect, mutation, noMutationReason, hand}]}`.

Rejected: one call per rule — 52–71 calls where 9–12 do, and each would re-read the same route table. Rejected: asking the extractor for the act with the card — it moves every extract call key and makes every run pay.

### D3 — The act is HTTP steps with captures

```json
{"key": "RULE-018",
 "steps": [
  {"id": "owner", "method": "POST", "path": "/api/users",
   "json": {"user": {"username": "r018", "email": "r018@parity.local", "password": "Parity-Passw0rd!"}},
   "capture": {"token": "body.user.token"}},
  {"id": "by_email", "method": "POST", "path": "/api/users",
   "json": {"user": {"username": "r018b", "email": "r018@parity.local", "password": "x"}},
   "compare": true}],
 "expect": [{"at": "by_email.status", "op": "equals", "value": 422}],
 "mutation": {"file": "conduit/user/views.py", "line": 42, "before": "is not None", "after": "is None"}}
```

A location is `<step>.status`, `<step>.body.<dotted path with [n]>`, `<step>.headers.<name>`, or `state.<path>`. `{{name}}` in a path, a header value, or any string inside a JSON body is replaced by the captured value. The same steps run on both systems; an act that must differ by system is a hand act. Acts are `http` only: under `state` an act has no response to compare and no uniform way to be expressed.

Rejected: the model writes `act.py` code — runners never write files, and executing model-written code on the operator's machine is a different trust level from interpreting a fixed step vocabulary. Rejected: HAR or OpenAPI examples — neither has captures, and both carry far more than seven helpers' worth of surface.

### D4 — The THEN becomes checks, drafted with the act

The model restates the rule's THEN as up to eight expectations over the act's own outcome, with five operators. The harness evaluates them under `--legacy-only`; nothing is judged by a model.

Rejected: a paid judge call comparing observed output with the THEN — it puts runtime values (possibly personal data) into prompts, costs per run of the harness, and is not reproducible. Rejected: human review of observed outcomes only — it does not scale past a few rules and leaves no recorded result.

The expectations come from the same reading as the rule, so a `holds` is weak evidence; a `contradicts` is strong, because it is legacy disagreeing with the card. That asymmetry is why the result is named after the failure.

### D5 — Mechanical checks run after the schema, per act

The schema decides shape (and gets repairs). After a valid reply, ds2 checks each act on its own: paths relative, no scheme/host/control character/backslash, stored size ≤ 16 KB; and each mutation: file inside the legacy root, line inside the citation or an also-cited range, `before` exactly once on that line, `after` different. A failing act is dropped (`W_ACT_REJECTED`); a failing mutation is dropped and the act kept (`W_ACT_MUTANT_DROPPED`). The harness repeats the path check, because a target's copy is hand-editable.

Rejected: making these schema errors — one bad path would send the whole batch to repair and, exhausted, lose six acts.

### D6 — Prepare copies acts per change; the harness reads `<dir>/parity/acts.json`

`analysis/acts.json` is the run's store. `parity prepare` writes each change's subset beside `scenarios.json`. The harness reads the file when present.

Rejected: putting steps into `scenarios.json` — the scenario shape is shared with `prepare <target>`, which regenerates it from acceptance entries and would drop them. Rejected: the harness reading the run-level store — a target has no `analysis/`.

### D7 — `OVERRIDES` names the keys the hand adapter keeps

A drafted act with steps runs unless `adapters/act.py` lists the key in `OVERRIDES`. An entry with no steps (`hand`) or no entry falls to `perform` as today. The shipped `act.py` text documents `OVERRIDES` and gets a new digest.

Rejected: drafted acts always win — the operator could not fix a wrong act in a run, where `analysis/acts.json` is regenerated. Rejected: `perform` returning a sentinel to defer — every existing adapter would be called first and most raise for an unknown key.

### D8 — Legacy-only is a harness mode over any directory shaped like a change

`--legacy-only` skips the modernized side and prints `{"evidence": [...]}`. `ds2 acts draft` writes `analysis/legacy-check/parity/{scenarios.json, acts.json, seed.sql}` — every confirmed rule, same scenario hashes as the change files will have — and installs the `http` harness set, so the check runs before propose and its evidence stays current after it.

Rejected: a second generated script — two files to keep in the upgrade rule and two copies of the client, seeding and normalization. Rejected: waiting for change directories — the point is to catch a wrong rule before specs are drafted from it.

### D9 — One model-drafted mutation per rule, applied by the harness in a legacy copy

The mutation is an exact text replacement on one cited line (D3), verified by D5. Under `--mutants` the harness runs the act, patches `$DS2_PARITY_LEGACY_SRC/<file>`, calls `mutate.reload("legacy")`, probes, seeds, runs the act again, restores the bytes in a `finally`, verifies the sha256, and reloads. Differing normalized outcomes → `killed`.

Rejected: a deterministic operator table (`==`↔`!=`, `and`↔`or`, …) — ds2 is language-agnostic, a cited range often holds several conditions, and each mutant costs a legacy reload. Rejected: ds2 applying the patch — ds2 never edits legacy. Rejected: an existing mutation tool — each is one language and drives its own test runner.

The operator points `DS2_PARITY_LEGACY_SRC` at a copy. The harness cannot prove it is a copy; it guarantees restore-and-verify and stops at exit 2 if that fails.

### D10 — Coverage comes from a trace adapter; ds2 decides `reached`

`adapters/trace.py` has `start(side, scenario)` and `stop(side, scenario) -> {file: [lines]}` with paths relative to the legacy root. The harness keeps only files the scenario cites and emits them. `ds2 acts record` resolves the citation with the one citation rule and stores `reached` (≥ 1 executed line in the range) or `missed`, with `hit` and `lines`.

Rejected: the harness parsing citations — a second copy of the citation grammar in generated code. Rejected: requiring one coverage file format — the runtime may be Python, Java or COBOL. Rejected: a percentage threshold — cited ranges include comments and blank lines ds2 cannot tell from code; "none executed" is the unambiguous failure (RULE-028's shape).

### D11 — Evidence has its own store

`<run>/.derive-spec/evidence.json`, modeled on `parity.json`: append-only under a file lock, newest per (key, kind) wins, an unreadable file raises `UnreadableStoreError(store="evidence")`. Keys are rule keys, not (change, rule): evidence is about the rule and legacy, and exists before any change does.

Rejected: new verdict words in `parity.json` — a verdict is about a change's port; `closed`, the tracker's `verified` rung and `expected_diff` backing all read that vocabulary.

### D12 — Currency is scenario hash plus act hash, both echoed by the harness

The harness computes `actHash` = sha256 of the act entry as canonical JSON (sorted keys, compact separators, UTF-8), `""` for a hand act, and echoes the scenario's `hash`. ds2 computes the same over the current entry (the target's for a handed-off run, D14). One shared test pins both implementations to the same digest.

Rejected: stamping a hash at prepare — an act edited in a target would keep its old stamp and its stale evidence would count.

### D13 — Guards warn; they do not gate

`W_LEGACY_CONTRADICTS`, `W_ACT_BROKEN`, `W_ACT_UNREACHED`, `W_ACT_SURVIVED`, `W_EVIDENCE_STALE`, `W_EVIDENCE_MISSING` appear in `acts status`; the first five also in `parity status`. `closed` is unchanged.

Rejected (for now): `closed` requiring clean guards — a surviving mutant may be equivalent, a trace adapter may be coarse, and existing rigs have no evidence at all; gating would reopen every closed change. See Open Questions.

### D14 — Acts travel with the change; the target's copy is the operator's

`export_change` already copies the tree whole, so `parity/acts.json` is exported and hashed with no code change beyond tests. `prepare <target>` writes the file only when absent. For a handed-off run, "current act" means the target's entry.

`APPLY_GUIDANCE` gains one appended entry about drafted acts and `OVERRIDES`; the entry telling implementers to fill `act.py` for every key stays (exact-string dedupe, existing targets). The legacy-port schema text is not changed in this change.

Rejected: re-exporting acts on every handoff — exported changes are write-once, and the target is where a wrong act gets fixed.

### D15 — Compatibility

Additive:
- New files: `analysis/acts.json`, `analysis/legacy-check/`, `parity/acts.json`, `.derive-spec/evidence.json`. None is read unless present.
- New state field `acts`, new config block `acts`, new findings codes, new `ds2 acts` group.
- New adapters `trace.py`, `mutate.py`; absent files are written into any set.
- `parity status` gains `evidence` only when a store exists.

Changes for existing workspaces:
- Harness and `act.py` templates change, so an untouched set is replaced on the next prepare (new `SHIPPED_DIGESTS` entries; none removed). An edited set is kept whole with `W_PARITY_HARNESS_KEPT`, as today — it cannot run drafted acts or the evidence modes until moved aside.
- With an acts store and no declared interface, prepare now chooses `http` (it chose `state`). A declared interface is never overridden.

Unchanged: every existing prompt and call key (one new pin in `tests/test_prompts.py`), `parity.json`, the verdict rule, scenario hashes, handoff records.

Nothing migrates. Rollback is deleting the new files.

## Risks / Trade-offs

- [A drafted act looks right and does not exercise its rule] → that is what coverage and mutation are for; both apply to hand acts too.
- [Expectations and rule share one misreading, so `holds` proves little] → documented in D4; `contradicts` is the signal, and mutation checks the act independently of the expectations.
- [Equivalent or badly chosen mutants raise false `survived`] → warning only (D13); `invalid` is separate; one mutant per rule keeps reloads bounded.
- [The harness edits a source file] → only under an explicit flag and variable, one line, restore in `finally`, sha256 verified, exit 2 on failure.
- [A planted instruction in legacy source steers an act] → the step vocabulary has no code, no absolute URL, no file access; D5 checks at draft time and the harness again at run time.
- [Evidence reasons quote legacy data] → cut to 200 characters, stored only in the run directory (never pushed), never rendered into a prompt.
- [Legacy reloads are slow] → mutation is its own flag; `--scenario KEY` already narrows a run.
- [Shared state between scenarios distorts a mutation baseline] → the harness re-seeds before each act run, as it does today.
- [Acts for rules later dispositioned `skip`] → drafted anyway; legacy behavior exists whatever the port decides.

## Migration Plan

1. Ship; existing runs see no difference until `ds2 acts draft` is run.
2. For a run: `ds2 acts draft <run>` → fill `align.py` (and `trace.py`, `mutate.py` for the guards) → `harness.py analysis/legacy-check --legacy-only [--coverage] [--mutants] | ds2 acts record --stdin <run>` → `ds2 acts status <run>`.
3. Rigs with an edited harness set keep working as they are; adopting drafted acts means moving the set aside and preparing again.

## Open Questions

- Should a later change let `closed` require no `missed` and no `survived` for a change's keys, once real rigs have evidence?
- What does one drafting call cost on the Flask runs? Unknown until a live run; the batch size is configurable.
