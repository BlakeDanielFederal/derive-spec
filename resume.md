# derive-spec — resume (2026-10-14, Phase 4 mid-flight)

Start: read `CLAUDE.md`, `docs/architecture.md`, the approved plan `~/.claude/plans/woolly-wondering-nova.md`
(Revision 2 governs: ncr-dev full stack → tsca-api Modulith, host agent drafts, CLI verifies).

## Committed
- `0832be7` Phase 0 bootstrap (CLI, schemas, doctor).
- `e9604a6` Phase 1: unified Index, Joern Java/JS normalizers, stdlib extractors (spring_xml, thymeleaf,
  plsql, kettle, jasper, properties), verifier, statement store. Fixture = `tests/fixtures/shop-legacy`
  (Spring 4.1.6 miniature of ncr-dev, compiles offline).
- `2b592bb` Phase 2: render (change/baseline), traceability, reports, `openspec validate --strict` gate,
  headless `claude -p` drafting experiment (passes; apostrophe literal fix).
- `df8cd59` Phase 3: `graph` command, `joern/runner.py`, `joern/classpath.py` (ncr-dev: 5.2% unresolved),
  `index/link.py` (XML DI pruning, renders_view, posts_to/ajax_calls, secures, invokes_procedure,
  reads_property, runs_step; idempotent). ncr-dev run: 59,974 symbols, 834 entry points, ~2 min.
- Suites: default `-q`; `-m openspec`, `-m joern`, `-m joern_real`, `-m agent` all green.

## Uncommitted Phase 4 (broken, incomplete)
- `src/derive_spec/config.py` — new, done: `derive-spec.yaml` (source_root/target_root/budgets),
  `TECHNICAL_SUBPACKAGES`.
- `src/derive_spec/archmap.py` — `import_modulith(target_root, technical)` appended but has a bug: the
  `base = max(set(str(p)...))` picks a wrong dir. **Fix: `base_dir = Path(os.path.commonpath([str(p)
  for p in app_modules]))` and module name = last path part.** Test with
  `import_modulith(Path('tests/fixtures/shop-modulith'), …)`.

## Phase 4 remaining
1. `assign set/list` CLI + `.derive-spec/assignment.json` (manual MVP).
2. `context.py`: bundle per entry point — call tree over linked edges, per-method source (full or
   control lines ±2) within char budget, coverage set, `existing_statements` digest, bundle_id hash,
   saved to `bundles/`; `context expand` appends to coverage with budget.
3. `submit --stdin`: draft-submission schema (statements minus id/module/feature_package + `draft_key`,
   `bundle_id`); CLI fills placement from evidence[0]'s assigned class; append-only ids; checks
   E_BUNDLE_STALE, E_OUT_OF_CONTEXT (coverage set), W_EVIDENCE_OVERLAP, E_RETRY_EXHAUSTED (ledger.attempts).
   NOTE: draft_key/bundle_id cannot ride inside the user's SpecStatements schema (additionalProperties
   false) — keep them in the submission wrapper.
4. `refresh`: relocate unchanged evidence ranges by anchors within the method span, else mark stale.
5. Tests on fixture index; `uv run pytest -q && uv run ruff check`; commit Phase 4; update CLAUDE.md +
   docs/architecture.md status tables.

## Watch-outs
- Joern frontends are run directly (never `joern-parse`); frontends under `~/bin/joern/joern-cli/frontends/`.
- `export_all.sc`: `--param flows=false` fast pass; `--param methodsFile=<path>` pass 2.
- Fixture exports regenerate with `scripts/regen_fixture_index.sh`.
- `claude -p` and `codex exec`/`copilot -p` (smoke) — codex/copilot not installed; skip.
