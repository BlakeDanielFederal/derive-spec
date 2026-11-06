# Tasks

## 1. Readers, keys, and findings

- [ ] 1.1 Register `E_HANDOFF_KEY`, `W_HANDOFF_DEVIATION_UNBACKED`, `W_HANDOFF_SPEC_STALE`, `W_CITATION_UNRESOLVED`, and `W_PARITY_STALE` in the findings registry, verified by the registry test that every emitted code is registered
- [ ] 1.2 Implement one reader for requirement blocks (`### Requirement:` through its scenarios) and one for acceptance entries (`## <KEY> — <name>` with Given/When/Then/Edge cases/Citation), both collapsing whitespace runs, verified by unit tests over a prepare-generated `tests/acceptance.md` and a ds2-drafted spec, including a re-wrapped paragraph that reads identically (D1)
- [ ] 1.3 Pair requirements with entries by key (name suffix `(KEY)`, heading `<KEY>`), reporting `E_HANDOFF_KEY` for a missing key, a duplicate, a hand key not prefixed by its own change id, and a requirement without an entry, verified by one test per case (D3, D11)
- [ ] 1.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 2. Discovery, classification, citations, and the check

- [ ] 2.1 Discover port changes in the target (active and `archive/<date>-<id>`, `.openspec.yaml` naming `legacy-port`; exported via `handoff.json`, others hand-written) and resolve run and target from either end (`E_CONFIG` for no handoff record or a dangling pointer), verified by tests over a fixture target with an active, an archived, a hand-written, and a `spec-driven` change (D7)
- [ ] 2.2 Classify each key against the frozen run copy — `untouched`, `correction`, `deviation`, `evidence-only` (`W_HANDOFF_SPEC_STALE`), `refuted`, `omitted`, `added` — with `W_HANDOFF_DEVIATION_UNBACKED` for a deviation without a latest `change` disposition or an omission without a latest `skip`, verified by one fixture edit per class, with and without the backing disposition (D2)
- [ ] 2.3 Check citations of `correction`, `evidence-only`, and `added` entries with zero runner calls (relative path inside the run state's legacy source root, existing file, `start ≤ end ≤` line count), assigning `verified` / `resolved` / `asserted` and reporting `W_CITATION_UNRESOLVED`, verified by tests including a range past end of file and a `../` escape (D6)
- [ ] 2.4 Add `ds2 handoff check <run|target> [--change <id>] [--json]` printing per change id, location, origin, per-key classification and tier, counts, and findings; writing nothing; exiting 0/1/2, verified by CLI tests including a fresh handoff that is clean with every tree's sha256 unchanged (D8)
- [ ] 2.5 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 3. Parity over the target

- [ ] 3.1 For a run with a handoff record, build the parity set from the target's reconciled keys (refuted and `skip`-backed omitted keys removed, added keys and hand-written changes included) with scenarios read from target acceptance entries, used by both `parity record` and `parity status`, verified by tests that a refuted key is `E_PARITY_UNKNOWN`, an added key records, and a hand-written change reports its missing keys (D4)
- [ ] 3.2 Add the optional `scenarioHash` to recorded verdicts (sha256 of the normalized Given/When/Then/edge cases/citation), verified by a store round-trip test that also loads a store written before the field existed (D5)
- [ ] 3.3 Report a hash mismatch as no current verdict with `W_PARITY_STALE` (exit 1), counting a hashless verdict as current only for an `untouched` key or a never-handed-off run, verified by tests for a re-fixed passed rule and an untouched rule with an old verdict (D5)
- [ ] 3.4 Add the target mode of `ds2 parity prepare`: rewrite only `parity/scenarios.json` of each active port change from its acceptance entries, with `generatedFrom: tests/acceptance.md` and per-scenario hashes, leaving acceptance, seed, specs, and archived changes byte-identical, verified by a test after a correction (D4, D8)
- [ ] 3.5 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 4. One-shot dispositions

- [ ] 4.1 Add `ds2 packet set <run|target> <key> <keep|change|skip|not-sure> [--note <text>]`, validated as ingest validates (`E_PACKET_UNKNOWN` outside the catalog and reconciled keys, `E_PACKET_VOCAB`, `E_PACKET_NOTE_REQUIRED`) and appending one entry with the note verbatim and provenance `set`, verified by CLI tests for a derived key, a hand key, and a bare skip; and by a check run before and after that clears `W_HANDOFF_DEVIATION_UNBACKED` (D9)
- [ ] 4.2 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 5. Tracker

- [ ] 5.1 Count only current verdicts toward `verified`; for handed-off runs, join `proposed` and `verified` over the reconciled keys (refuted keys drop their files back to `mined`, added keys cover files through resolved citations) and record each item's key tiers, verified by rollup tests for a stale verdict, a refuted sole rule, and an added key covering an uncovered file (D10)
- [ ] 5.2 Add per-run reconciliation counts (all seven classes) and the number of port changes archived in the target to STATUS.md and `data/tracker.json`, verified by view tests and the rebuild-differs-only-in-stamp test (D10)
- [ ] 5.3 Add the handoff record and the linked target's port change files (modification time and size) to `tracker watch`'s signals, verified by a watch test whose sleep seam deletes a requirement and its entry in the target and asserts a `+1 refuted` delta line (D10)
- [ ] 5.4 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 6. End-to-end

- [ ] 6.1 Add an `openspec`-marked end-to-end: stub-run `tests/fixtures/tiny-cobol`, prepare, hand off into a temporary target, then correct one rule (both files), deviate one (spec only), refute one (both removed), add `<change-id>/h1`, archive one exported change with `openspec archive <id> --yes`, and assert the check's classifications and findings, `ds2 packet set` clearing the deviation warning, `ds2 parity prepare <target>` regenerating scenarios, a pre-edit verdict reported `W_PARITY_STALE`, and the tracker's reconciliation counts
- [ ] 6.2 Run `uv run pytest -q`, `uv run pytest -m openspec -q`, `uv run ruff check && uv run ruff format --check`, and `openspec validate add-handoff-reconciliation --strict`; all green

## 7. Docs

- [ ] 7.1 Add the reconciliation flow (baseline vs target, the classification grid, tiers, stale verdicts) as a Mermaid diagram to `docs/architecture.md` and document `ds2 handoff check`, `ds2 parity prepare <target>`, and `ds2 packet set` in the README, verified by rendering the diagram without errors and by each command's `--help` matching the documented options
- [ ] 7.2 Run `openspec validate add-handoff-reconciliation --strict`; green
