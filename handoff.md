# Handoff: OpenSpec setup and the statement-basis change

Branch: `openspec-setup` (pushed to `blakedanielfederal/derive-spec`), PR #1.

## Status (implementation session)

All 24 tasks are done. Task groups 1–4 and 5.1 were implemented in the cloud session. 5.2 and 5.3 ran on
the local pilot workspace on 2026-10-22; the aggregate numbers are in `docs/architecture.md` (Pilot 2,
"Pilot measurement") and on PR #1. That run also fixed depth-limit unknowns that named callees the bundle
already shows. The pilot's two recommendations (omitted edges per call site in the text view; only `inferred`
moves up in the review queue) were applied afterwards. Merged in PR #1 and archived 2026-10-22; the main specs are in `openspec/specs/`.
5.1 note: Joern is not installed in the cloud container, so only the Python merge and link step of
`scripts/regen_fixture_index.sh` was re-run (the resulting index was identical to the checked-in one).

## Start here

1. Check out `openspec-setup`. The OpenSpec skills and `/opsx:*` commands are tracked on this branch, so they load at session start.
2. Install the CLI if missing: `npm install -g @fission-ai/openspec` (1.14.3 was used).
3. Read `openspec/changes/archive/2026-10-22-add-statement-basis-and-bundle-unknowns/design.md`, then `tasks.md` (archived; the specs are now in `openspec/specs/`).
4. Run `openspec validate --specs --strict` (passes as of the archive commit).
5. Start implementing with `/opsx:apply`. Work task group 1 first. Each group lands its own tests, so run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check` at the end of each group (these are in the tasks).

## What is on the branch

| Commit | Content |
|---|---|
| `4d54d78` | `openspec/config.yaml`: project context, artifact rules, apply/archive guidance |
| `a25a657` | OpenSpec skills and `opsx` commands tracked; `.gitignore` narrowed so other `.claude/` files and derive-spec's own installed skills stay ignored |
| `7ba4b3a` | The change `add-statement-basis-and-bundle-unknowns` (proposal, three specs, design, tasks) |

## Why this change exists

Compared the REA repo (`morluto/rea`, a TypeScript reverse-engineering MCP) against derive-spec. REA's own skill says to skip it when full source is available, so the transfer is mostly design discipline plus runtime observation, not code. The first idea, chosen for this change: separate observed from inferred, and treat missing coverage as unknown, never absence.

The concrete defect that motivated it: `context.py` `_callee_ids` keeps only call edges with confidence of at least 0.5. Ambiguous dispatch gives each of n candidates confidence 1/n, so a call with three or more unwired candidates disappears from the bundle with no trace. Depth cutoffs (`MAX_DEPTH` 6) and budget stubs are also silent. Drafters therefore write requirements that look complete, which is worst for "SHALL NOT" claims.

## The change in brief

Three new capabilities, all in one change:
- `bundle-unknowns`: bundle v3 gets an `unknowns` list (`omitted_edge`, `stubbed_method`, `depth_limit`), a per-method path confidence and `inferred_via` edges, a text-view `## unknowns` section, and "not measured" handling for v2 bundles.
- `statement-basis`: submit computes `direct`, `inferred` or `unmeasured` for each accepted statement, stored on the ledger entry (not in the SpecStatements document, whose schema is immutable). It flows to the traceability sidecar, `review list`, `proposal facts` and `metrics`.
- `absence-claims`: optional draft field `absence`; warnings `W_ABSENCE_UNPROVEN` and `W_ABSENCE_UNDECLARED`; skill guidance to restate unproven absence as a gap.

## Decisions already made (do not reopen without cause)

- Wired dispatch is certain: a call edge Spring wiring selected (0.95, `WIRED_CONFIDENCE` in `index/link.py`) counts as 1.0 for path confidence and basis, and its demoted 0.05 candidates are not unknowns. Unknowns list omitted edges only at call sites where no candidate was kept.
- Absence reach: unknowns at the cited method or any descendant in the bundle call tree. Ancestors are excluded.
- Absence findings are warnings only, returned in `--dry-run --json` too. `submit` has no `--strict` flag (only `verify` does), and no new flags are added.
- Wording check matches only "SHALL NOT" and "MUST NOT".
- Path confidence is the best path: the maximum over all paths within `MAX_DEPTH` of the minimum edge confidence on the path. Depth stays the shallowest depth. This needs a bottleneck-path search; task 5.2 times it on the 1,647-method fan-out entry point, with the shallowest-path rule as the fallback.
- Basis is not rendered into `spec.md` (design decision 8). Revisit after the pilot run.
- `refresh` does not recompute basis; `E_BUNDLE_STALE` already guards index changes.
- Text view lists the first 10 items per unknown group, omitted edges one line per call site (first 5 candidate names); counts are always complete. Changed after the pilot, where one 16-way dispatch filled the cap.
- Review queue tiebreak: `inferred` first within a rank; `unmeasured` and `direct` stay in id order (changed after the pilot, so re-drafted statements do not sink).
- One change, not three.
- Deferred: reporting call sites with no internal callee as an unknown kind, and a `proposal check` warning for inferred-heavy themes.

## Unverified assumptions to check early

- The draft schema's statement definition may not reject unknown keys. Spec scenario "Drafter supplies a basis" expects `E_SCHEMA`; task 2.3 will find out. I only inspected the evidence definition.
- Task 1.4 assumes `context expand` removes a stub from the unknowns. That code path was not read.
- The pilot figures (3,875 unresolved call sites, 5.2%; 1,647-method fan-out; 12k tokens per statement target) come from `docs/architecture.md`. Nothing has been run on a real workspace.
- `traceability.build` and `proposal.facts` currently take only the statements document, so the ledger entry has to be plumbed in (design decision 4).

## Remaining REA-derived ideas (not yet proposed)

In suggested order, after this change:
1. Gap registry: stable IDs from question, domain and scope; revisions; `depends-on` and `contradicts` links; resolution needs qualifying evidence. It would dedupe gaps across entry points and replace the `prior_gaps` workaround. It also addresses pilot finding #6 (shared behavior re-specified per entry point).
2. Obligation-based hand-off closure: each scenario becomes an obligation that closes only when a tagged tsca-api test passes. Replaces agent-judged `satisfied` labels.
3. Runtime observation as an evidence kind: use REA's browser scenario capture and HAR `api-surface` view against a running legacy test environment. Compare entry points hit versus indexed, and diff old versus new behavior after porting. Needs a running legacy app with test data.
4. Cheaper wins: `init --dry-run --json` with backups, a `doctor` check for stale installed skills, a `metadata.version` on skills, splitting skills into `references/`, a token-measurement harness in the style of REA's `experiments/analysis-efficiency` (bytes saved did not mean tokens saved there), and possibly an MCP surface later.
5. Not worth taking: REA's binary providers, process-supervision lifecycle code and the large domain layer. REA is MIT-licensed; its README names `morluto/rea` as the official source, so check provenance before copying code.

## Housekeeping notes

- `openspec/specs/` is empty and untracked (git does not track empty directories). It will populate on archive.
- `CLAUDE.md`, `.serena/` and `/.mcp.json` remain gitignored.
- OpenSpec collects anonymous usage stats; opt out with `OPENSPEC_TELEMETRY=0`.
- The `plugin:engineering:*` MCP servers failed to connect in the previous session (proxy 403). This did not affect the work.
- Pilot reports and legacy source must never be committed to this repo (see `openspec/config.yaml`).
