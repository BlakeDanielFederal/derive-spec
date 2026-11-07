# Tasks

## 1. The harness template

- [x] 1.1 Register `W_PARITY_HARNESS_KEPT` in the findings registry, verified by the registry test that every emitted code is registered
- [x] 1.2 Write the new harness template in its `http` and `state` variants, and the six adapter stubs (`act`, `align`, `read_db`, `checks`, `deliberate`, `normalize`). Per scenario the loop seeds both systems, acts on legacy then modernized with the side passed explicitly, reads both states, normalizes, and evaluates in D2's order. Verified by executing the generated harness with fake adapters, one test per path: `same`; `meets` through a check; `expected_diff` through a deliberate check; `failed` naming the first difference (state before responses); a check failing matching outcomes; and an unchecked response difference failing. Plus `state` ignoring responses, with the removed requirement's message-text scenario still `same` (D1–D4)
- [x] 1.3 Verify isolation and call order: `align` runs for both sides before every scenario, a scenario that diverges one side does not leak into the next, and `perform` is called for `legacy` then `modernized` with the same scenario (D3)
- [x] 1.4 Implement normalization: timestamp keys (case-insensitive) become `<ts>`, bcrypt keeps its cost, JWT-shaped strings become `<jwt>`, and `VOLATILE_KEYS` values become `<volatile>`, applied to responses and state. Verified by unit tests over the generated harness: different salts at equal cost match, a cost change differs, nested bodies and row values are normalized, and checks receive raw values (D5)
- [x] 1.5 Implement the HTTP client and the exit contract. The client has `call` returning `(status, parsed body)`, `last_headers`, and a per-side cookie jar cleared per scenario. The exits are 0, 1, and 2, with stdout empty on 2, and `--scenario` and `--run-id` work. Verified against a local standard-library HTTP server in a thread (no network): JSON and raw bodies, headers, cookies isolated per side and per scenario, an unreachable URL, missing URL variables, an action returning nothing under `http`, an unfilled stub, and unreadable scenario or seed files (D4, D6)
- [x] 1.6 Add `SHIPPED_DIGESTS`: the three historical harness digests (2b73a71, 2fd48c3, 516e81b, with their commits noted), the historical adapter stubs, and the current templates. The historical digests are taken from git (`git show <commit>:src/derive_spec_v2/parity/templates.py`); the 2b73a71 digest was measured on 2026-11-07 to equal both the Flask run's and the Go target's harness. Verified by a test that recomputes every current template's digest and asserts it is registered (D8)
- [x] 1.7 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 2. Prepare: the declaration, the config, and the upgrade

- [x] 2.1 Add `--interface http|state` to `ds2 parity prepare`, for a run and a target. The recorded interface is read back; with no declaration it is `state` and no key is written; a contradicting flag is `E_CONFIG`, exit 2, with every file keeping its sha256. Over a target, the config is written only with `--interface`, and only the interface keys; a target that declares none uses its run's interface. Verified by CLI tests for declaring, persisting, the default, and the conflict, a target's config keeping its sha256 without the flag, a target following its run's declaration, plus `--help` (D7)
- [x] 2.2 Write the parity config keys as text: append the block when absent, or insert only the missing keys into a block-style `parity` mapping; the result must parse to the expected merge, else re-dump as a fallback. Verified by tests: a commented config keeps its comments and gains `interface: http`; an existing block lacking keys gains them, as the existing "gains only the missing parity keys" scenario says; and a flow-style block falls back and still parses (D9)
- [x] 2.3 Apply the upgrade rule in run mode and target mode. When every present file in the set has a shipped digest, the harness and present stubs are replaced and listed as written. Otherwise all are kept, and `W_PARITY_HARNESS_KEPT` names each edited file unless the harness is already the current template for the workspace's interface. Absent adapters are written either way. Verified by tests: an earlier ds2's untouched set upgraded; the real-world shape (the 2b73a71 harness with filled `act.py`, `align.py` and `read_db.py`) kept with the warning naming all three; the current HTTP harness with every adapter filled kept with no warning and exit 0; an edited harness alone kept; an extra helper file in `adapters/` ignored; and target-mode prepare leaving the run's files at their sha256 (D8)
- [x] 2.4 Make `ds2 parity prepare` exit 1 on warnings with no error, verified by tests for a kept harness set and for an authored edge naming an unknown slug (D10)
- [x] 2.5 Update the existing harness tests (`test_parity.run_harness`, `test_reconcile`'s correction test, and `test_the_generated_harness_output_records_as_is`) to fill the new adapter seams instead of patching harness globals. The generated output must still record with no finding, carrying `change` and `scenarioHash`
- [x] 2.6 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 3. Handoff

- [x] 3.1 Make `handoff export` apply the same upgrade rule to the target's harness set: replace it while it is unedited and shipped; replace it with the templates for the target's interface (its own declaration, else the run's); otherwise keep it, with `W_PARITY_HARNESS_KEPT` in its findings (exit unchanged) unless the harness is already that template; write absent files from the run. Verified by updating `test_the_harness_is_exported_write_once` (filled adapters under an older harness survive, with the warning), a test where filled adapters under the current harness survive with no warning, and a test where an unedited target set follows a run re-prepared with `--interface http`, with the record's `files` carrying the new hashes
- [x] 3.2 Run `uv run pytest -q`, `uv run pytest -m openspec -q`, and `uv run ruff check && uv run ruff format --check`; all green

## 4. Real data

- [x] 4.1 Run the Migration Plan's live check in scratch copies of the Flask run and `go-realworld` for `derive-authentication-access-control`: prepare (kept, with the warning), move the adapters aside and prepare again (upgraded), fill the adapters from `acts.py`, start the rig, run the harness, and record into the run copy. Report verdict by verdict against the 8 recorded ones. Expected: 5 `same`, 2 `expected_diff`, and RULE-028 `failed` naming its first response difference; every other mismatch is investigated and reported. Confirm the real trees' sha256 are unchanged, and commit nothing in the Go repo
- [x] 4.2 If the live check exposes a defect in the generated harness (as opposed to the hand-filled adapters), fix it with a regression test, and re-run 4.1 for that key

## 5. Docs and gates

- [x] 5.1 Document parity in the README: `--interface http`, the two URL variables, the adapter seams and their signatures, the verdict rule (a difference needs a reason), re-seeding per scenario, normalization and `VOLATILE_KEYS`, the harness flags and exit codes, and the upgrade rule with `W_PARITY_HARNESS_KEPT`. Verified by `ds2 parity prepare --help` matching the documented options
- [x] 5.2 Add the harness loop as a Mermaid diagram to `docs/architecture.md` and update the parity section, verified by rendering the diagram without errors
- [x] 5.3 Run `uv run pytest -q`, `uv run pytest -m openspec -q`, `uv run ruff check && uv run ruff format --check`, and `openspec validate add-http-response-parity --strict`; all green

## Workflow follow-up

- Archive with `/openspec-archive-change add-http-response-parity` once applied and verified, then run `openspec validate --specs --strict`, since the merged requirement texts must stay under 500 characters.
