# Tasks

## 1. Bundle unknowns and path confidence

- [x] 1.1 Extend `reachable_methods` in `context.py` to compute per-method path confidence (best over all paths within `MAX_DEPTH` of the minimum edge confidence) and the sub-1.0 edges on the best path, leaving depth unchanged; verify with unit tests on the fixture index covering a certain path, an only-ambiguous 0.5 path, a shallow ambiguous route plus a longer certain route (confidence 1.0, depth unchanged) and a cycle
- [x] 1.2 Add an `unknowns` pass to `context.build` emitting `omitted_edge`, `stubbed_method` and `depth_limit` records, and bump `BUNDLE_VERSION` to 3; verify with tests for a three-candidate unwired dispatch, a wired dispatch (no unknown), budget exhaustion and a method at `MAX_DEPTH`
- [x] 1.3 Render an `## unknowns` section in `render_text` (grouped, counted, first 10 per group) and a "predates unknown tracking" notice for bundles without the key; verify with text-snapshot tests for a bundle with unknowns, one without ("none found") and a version 2 bundle
- [x] 1.4 Confirm `context expand` keeps unknowns consistent (an expanded stub leaves the unknowns list); verify with a test that expands a stubbed method and re-reads the bundle
- [x] 1.5 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 2. Statement basis

- [ ] 2.1 Compute basis (`direct`, `inferred` with reasons, `unmeasured`) in `submit.py` from cited evidence symbols and the bundle's path confidences; verify with tests for each value and for a statement citing both a 1.0 and a 0.333 method
- [ ] 2.2 Store basis on the ledger entry in `store.upsert_statement` and clear it on `revise:` before recomputing; verify with a revise test that moves from `inferred` to `direct`
- [ ] 2.3 Confirm a supplied `basis` field in a draft is rejected with `E_SCHEMA`; verify with a submit test against `draft-submission.schema.json`
- [ ] 2.4 Carry basis into the traceability sidecar (`render/traceability.build` takes the ledger entry) and into `proposal.facts`; verify with render and proposal tests that check the sidecar JSON and facts output, and that a ledger without basis yields `unmeasured`
- [ ] 2.5 Order `review_queue` by `(rank, basis_order, id)` and show basis in `review list`; verify with a test where two statements share rank and only basis differs
- [ ] 2.6 Add per-basis counts to `metrics`; verify with a metrics test on a mixed ledger
- [ ] 2.7 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 3. Absence claims

- [ ] 3.1 Add optional boolean `absence` to the statement definition in `draft-submission.schema.json`; verify with `tests/test_schemas.py` for accepted true, accepted omitted and rejected non-boolean
- [ ] 3.2 Emit `W_ABSENCE_UNPROVEN` when `absence` is true and an unknown is reachable from a cited method (at the cited method itself or at a descendant of it in the bundle's call tree); verify with tests for an unknown at a descendant, an unknown only at an ancestor or a sibling branch (no warning) and a fully shown path
- [ ] 3.3 Emit `W_ABSENCE_UNDECLARED` for "SHALL NOT" or "MUST NOT" without `absence: true`; verify with tests for flag unset, flag true, and an ordinary SHALL requirement
- [ ] 3.4 Check both warnings appear in `--dry-run --json` output, do not reject the draft, and are stored in the ledger's verifier warnings on a real submit; verify with a CLI-level test using `CliRunner`
- [ ] 3.5 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 4. Skills and documentation

- [ ] 4.1 Update `derive-spec-draft` (version 1.4) and the drafter subagents (Claude, Copilot, Codex) to read `## unknowns`, set `absence`, and restate unproven absence as a decision-phrased gap with an example; verify with the existing skill-install tests plus a check that all three tool outputs contain the new rule
- [ ] 4.2 Confirm `derive-spec init --tools claude,copilot,codex` in a scratch workspace installs the new skill and that re-init without `--force` keeps an unedited file and blocks on an edited one; verify by running it
- [ ] 4.3 Update `docs/architecture.md` (bundle v3, new finding codes, basis, phase status row) and the README findings list; verify the documented commands run as written against the fixture workspace
- [ ] 4.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`

## 5. Integration checks

- [ ] 5.1 Rebuild the fixture index and bundles, then run the full submit, review and render path end to end; verify basis appears in the sidecar and `render --gate` still passes `openspec validate --strict` (`uv run pytest -m openspec`)
- [ ] 5.2 Run the pilot entry points from `docs/architecture.md` once on a real workspace (not committed) and record bundle size change, bundle build time on the 1,647-method fan-out entry point (best-path search cost), unknown counts per entry point and the share of statements marked `inferred`; verify the 12k tokens per statement target still holds
- [ ] 5.3 Open the review queue on the pilot ledger and confirm the CASE-013 style statement (the one with no gap) is not hidden by the new ordering; verify by reading `review list` output

## Workflow follow-up

- Archive the change after the pilot numbers in 5.2 are reviewed.
- Decide from the 5.2 numbers whether to surface basis in rendered `spec.md` or `proposal.md` (design decision 8).
- Open follow-up changes for the REA-derived items deferred here: a gap registry, obligation-based hand-off closure and runtime observation.
