# Tasks

## 1. Output-directory configuration

- [x] 1.1 Add `output_dir` to `ProjectConfig` in `config.py` with an `output(ws_root)` anchor method and a module-level `resolve_output(ws_root, explicit)` (flag > yaml > workspace root), verified by new `tests/test_output_directory.py` cases covering each precedence level and `~`/absolute/relative anchoring
- [x] 1.2 Add `--output-dir` to `configure` (stores as given, creates a missing-but-creatable directory, exit 2 when uncreatable, preserves other keys) and add `output_dir`/`output` to its text and `--json` output, verified by tests for set/preserve/error and by `uv run derive-spec configure --output-dir docs --json` in a scratch workspace
- [x] 1.3 Verify unset-key parity: a workspace with no `output_dir` resolves `output` to the workspace root, with a regression test asserting the resolved path equals `ws.root`

## 2. Render, gate and report relocation

- [x] 2.1 Thread the resolved output root into `render_change`/`render_baseline` (replacing the `ws.root` openspec base when set) and add a `--output-dir` flag to `render`, verified by tests rendering a bundled fixture into a temp `output_dir` and asserting `<out>/openspec/changes/derive-<module>-<fp>/` paths in the `written` output (also `--json`)
- [x] 2.2 Point `render --gate`'s `openspec validate` cwd at the resolved output root, keeping name-based validation and the zero-items failure, verified by unit tests on the gate call arguments plus one `-m openspec` test gating a render into a bare synthetic repo (no pre-existing `openspec/` beyond the render) — this is the D4 fallback checkpoint
- [x] 2.3 Root `render/reports.py` outputs (gaps, unassigned, proposals) under `<output_dir>/reports/` when set, keeping `<ws>/reports/` when unset; the handoff report turned out to be stdout-only JSON with no file to relocate, verified by tests for both states
- [x] 2.4 Confirm the deliverables/state cut: ledger, bundles, index, assignments, log, traceability sidecars and proposal stores provably stay under `.derive-spec/` (and `traceability/`) after a render run with `output_dir` set, verified by a test listing written paths
- [x] 2.5 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 3. Setup skill

- [x] 3.1 Write `integrations/assets/skills/derive-spec-setup/SKILL.md`: doctor → init → configure (single-repo defaults: `source_root` unset, `output_dir: docs`) → `graph`, abort-on-failure per stage, never hand-writing config or state, verified by the skill's steps executing verbatim in a scratch legacy fixture repo
- [x] 3.2 Encode the archmap rule in the skill (import only when a target/`--modulith` exists, otherwise record the step as skipped) and the never-clobber rule (defaults fill only absent yaml keys), verified by walking both the no-Modulith fixture flow and a preconfigured split-fixture flow
- [x] 3.3 Register the skill in `installer.SKILLS` and verify via installer tests that all three tools (claude/copilot/codex) install it from the one asset, and that re-init reports `kept` on unchanged files
- [x] 3.4 Add the setup stage to README's runbook (stage 0: prerequisites and first-run, naming the workspace-state vs deliverables split) since the CLI changed, verified by following the written steps against the scratch repo
- [x] 3.5 Update `.claude-plugin/marketplace.json` if it enumerates skills (new skill added) and verify `derive-spec init --tools claude --force` in a scratch workspace succeeds (operations guidance)
- [x] 3.6 Run `uv run pytest -q` and `uv run ruff check && uv run ruff format --check`; all green

## 4. Integration and documentation

- [x] 4.1 Update `docs/architecture.md`: add `output_dir` to the configuration description and the next-work list (changes 2 extraction tracker and 3 disposition packets as follow-ups), keeping any Mermaid strict-clean
- [x] 4.2 Update the project `CLAUDE.md` layout section (new config key, new skill) and verify the after-commit documentation rules are reflected
- [x] 4.3 Run `openspec validate add-project-setup-and-output-dir --strict` and confirm it passes
- [x] 4.4 Run the full integration suites that apply (`uv run pytest -m openspec`) and the default `uv run pytest -q`; all green
