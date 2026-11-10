# Proposal

## Why

ds2 executes one edge of the triangle rule ↔ legacy ↔ port: the parity harness compares legacy with the port and never looks at the rule's THEN. A wrongly extracted rule whose port copies legacy is recorded `same`, and nothing shows whether an act reached the code its rule cites. On the Flask → Go rig RULE-028 was recorded `meets` while the port answered "Missing Authorization Header" and legacy answered "Error loading the user not-a-number": the act never reached the rule on the port.

The other half is rules that were never extracted. Each Flask run cites 32–44% of the 823 legacy code lines, and comparing runs by citation overlap estimates 68–91 rules against 52–71 found per run. Nothing lists what the uncited code decides.

Every execution-based check needs the same input, the act, and today it is hand-written code. In that rig's `parity/acts.py`, 70 of 73 acts are straight-line HTTP calls (median 9 lines, 588 lines in all). That is data the model can draft from the rule card and its cited lines. Legacy is always runnable, so a drafted act can be run against legacy alone, before a port exists.

## What Changes

- **Acts are drafted as data.** A new optional command, `ds2 acts draft <run>`, asks the runner for one act per confirmed rule: ordered HTTP steps, captures, the responses the rule is about, expectations that restate the rule's THEN as checks, and one mutation of the cited lines. Replies are schema-validated and journaled, and the orchestrator writes `analysis/acts.json` (D1, D2, D3, D4).
- **Drafted values are checked before they are stored.** Paths must be relative, a mutation must sit on a cited line and match its text, sizes are capped. A rule the model cannot express as steps is recorded as needing a hand-written act (D5, D9).
- **The harness runs drafted acts.** `parity prepare` copies each change's acts to `parity/acts.json`; the harness interprets them on both systems for today's parity verdict. A key named in the act adapter's `OVERRIDES` still runs by hand (D6, D7).
- **A legacy-only pass.** `harness.py <dir> --legacy-only` runs each act on legacy alone and evaluates the act's expectations: `holds`, `contradicts`, or `unchecked`. `ds2 acts draft` writes a run-level set, `analysis/legacy-check/`, so this runs before propose (D8).
- **Two guards on every act, drafted or hand-written.** `--coverage` asks a new trace adapter which legacy lines ran during the act; an act that executes none of its rule's cited lines is `missed`. `--mutants` applies the rule's mutation to a legacy copy, runs the act again, and restores the file; an outcome that does not move is `survived` (D9, D10).
- **Evidence is recorded, not executed, by ds2.** `ds2 acts record --stdin <run|target>` validates and appends to `.derive-spec/evidence.json`; `ds2 acts status` reports per rule and warns `W_LEGACY_CONTRADICTS`, `W_ACT_UNREACHED`, `W_ACT_SURVIVED`, `W_EVIDENCE_STALE`. `parity status` shows the same counts per change. Guards warn; they do not change `closed` (D11, D12, D13).
- **Input cases.** An act declares parameters and up to six drafted cases at the boundaries of the rule's conditions and for the card's edge cases, each with its own expectations. Every case runs in every mode: a verdict, a legacy check, coverage and a mutant all cover the cases (D16).
- **A decision-site inventory.** `ds2 sites build <run>` lists, with zero runner calls, every branch, raise, route and project-declared write in the mined files. Each site is `cited` by a confirmed rule, marked `not-a-rule` with `ds2 sites set`, or `open`; `ds2 sites status` warns `W_SITES_OPEN` (D17, D18, D19).
- **Tracker and report.** PIPELINE_REPORT.md and `ds2 status` show acts, evidence and site totals. The tracker's feature table gains Witnessed and Sites columns, and feature pages list flagged rules and open sites (D20, D21).
- **The port loop checks legacy first.** The legacy-port apply instruction and the handoff guidance tell the implementing agent to run the legacy-only check before implementing a key and what to do per result: on `contradicts`, stop and correct the acceptance entry and the requirement (or record `not-sure`); on `broken` or `missed`, fix the act first. `ds2 parity status` does not offer a change as `next` while legacy contradicts one of its rules, and lists it as held (D22, D23).
- **Handoff.** Acts travel with an exported change and are editable in the target; `parity prepare <target>` writes a port change's missing `parity/acts.json` from the run's store (D14).

No existing behavior changes for a run without an acts store: prepare, the harness verdict rule, record, status, and every journal key stay as they are (D15).

### Out of scope

- Randomly generated inputs (property-based testing). Cases are drafted and fixed.
- Feeding open sites back into extraction (a targeted re-mine of uncited code).
- Detecting database writes without a project pattern; ds2 ships no framework knowledge.
- Drafted acts for the `state` interface. They stay hand-written.
- A paid judge comparing observed legacy output with a rule's THEN. No observed runtime value enters a prompt in this change.
- Holding a change open on a guard warning: `closed` is unchanged. Only `next` reacts, and only to `contradicts` (D23).
- A new tracker rung. Evidence and sites are columns beside the ladder (D21).
- Verdict currency by act: a parity verdict is not made stale by an edited act.
- ds2 starting, stopping, instrumenting, or patching legacy. The project's runtime does that through the harness and its adapters.

## Capabilities

### New Capabilities
- `drafted-acts`: the act as data — the drafting command and call, the act's shape, the mechanical checks on drafted values, the store, and hand-written fallbacks.
- `legacy-evidence`: evidence about a rule gathered by running its act on legacy alone — the expectation check, the coverage guard, the mutation guard, the evidence store, its currency rule, and `ds2 acts record|status`.

- `decision-site-inventory`: the deterministic list of decision sites in mined legacy code, its join to citations, the "not a rule" dispositions, and `ds2 sites build|set|status`.

### Modified Capabilities
- `parity-harness`: prepare writes each change's acts; the harness interprets drafted acts and gains the legacy-only modes and two adapters; an acts store implies the `http` interface; `parity status` reports guard counts.
- `run-report`: the report and the status payload show acts, evidence and decision-site totals.
- `extraction-tracker`: Witnessed and Sites columns, flagged rules and open sites on feature pages, new watch signals.
- `tracker-inventory`: evidence and site joins per item.
- `legacy-port-schema`: the apply instruction runs the legacy-only check before implementing a key and names the reaction to each result.
- `implementation-order`: the first implementable change must have no rule that legacy currently contradicts.
- `target-handoff`: an exported change carries its acts, which are the operator's to edit in the target; the apply guidance gains an entry about drafted acts.

## Impact

- New: `src/derive_spec_v2/acts/` (drafting pipeline, checks, store), `models/acts.py`, `models/evidence.py`, `prompts/draft_acts.md`, a `ds2 acts` command group, config key `acts.batch_size`, `state.acts` counts.
- New: `src/derive_spec_v2/sites/` (finders, join, dispositions), `models/sites.py`, a `ds2 sites` command group, config key `sites.patterns`.
- Changed: `report.py`, `tracker/__init__.py`, `tracker/views.py`, `tracker/watch.py`, `docs/tracker-live.html` (two columns; Playwright-checked).
- Changed: `parity/templates.py` (harness interpreter and modes, `act.py` text, new `trace.py` and `mutate.py` stubs, new `SHIPPED_DIGESTS` entries), `parity/__init__.py` (prepare, prepare over a target, interface resolution, status), `findings.py`, `cli.py`, `tests/test_prompts.py` (one new pin; existing pins unchanged).
- Cost: one new call template. At the default batch of six rules, the Flask runs' 52–71 rules take 9–12 calls. The command is never part of `ds2 run`.
- Existing runs and rigs: a harness set with edited files is kept whole as today (`W_PARITY_HARNESS_KEPT`), so the Flask run and the Go rig keep working unchanged and gain nothing until their set is moved aside.
- Docs: README (acts, evidence, the new environment variable `DS2_PARITY_LEGACY_SRC`), `docs/architecture.md`.
