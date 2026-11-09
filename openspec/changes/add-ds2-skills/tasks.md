# Tasks

## 1. The packet items surface (D4)

- [ ] 1.1 Add `packet.packet_items(output_dir, group_slug=None, plan=None) -> (items, clean, findings)` sharing `build_packet`'s selection, `labels_for`, the latest disposition, and carried matches with agreement; verify a unit test over a stub run compares item keys and labels with the packet's `ds2:item:` ids and flag lines, and that no run file changes.
- [ ] 1.2 Add `ds2 packet items <run> [--group] [--carry-from] [--json]` to the CLI with `packet build`'s refusals (`E_EXTRACT_PARTIAL`, `E_CONFIG`) and the same `carry.json` write under `--carry-from`; verify CLI tests for the payload shape, the two refusals, and the carry case (`agree: true` on a matched rule, carry.json byte-equal to `packet build --carry-from`'s).
- [ ] 1.3 Green gate: `uv run pytest -q tests/test_packet*.py tests/test_carry*.py && uv run ruff check`.

## 2. Skills module and CLI (D1, D2, D3)

- [ ] 2.1 Add `src/derive_spec_v2/skills/__init__.py` with `SKILL_NAMES`, `bundle() -> dict[str, bytes]` over the package data, `install(into) -> InstallOutcome(written, kept, unchanged, findings)` applying the record rule (D2) via `write_bytes_atomic`, and `inventory(into) -> dict[name, state]` (D3); verify unit tests for fresh install, upgrade of an untouched copy, edited copy kept with `W_SKILLS_KEPT`, a new skill added, and each list state.
- [ ] 2.2 Register `W_SKILLS_KEPT` in `findings.py`; verify the registry test.
- [ ] 2.3 Add the `ds2 skills install|list` typer group (`--into`, `--json`; install exits 1 when anything is kept, list writes nothing; a warning when `--into` is a run directory per the design risk); verify CLI tests for both commands' payloads and exit codes.
- [ ] 2.4 Green gate: `uv run pytest -q tests/test_skills.py tests/test_cli.py && uv run ruff check`.

## 3. The eight skills (D5, D6, D7, D9)

- [ ] 3.1 Write `ds2-preflight/SKILL.md`: doctor --json, config discovery, runner/model choice, openspec floor, the `ANTHROPIC_API_KEY` note, expected cost from a sibling run's `costByTemplate`; verify it passes the lint (task 4.1) once the lint exists.
- [ ] 3.2 Write `ds2-derive/SKILL.md`: run vs resume from `ds2 status --json`, the paid-step confirmation naming runner/model/cost, `--force` only after a popup, findings table (`E_RUNNER_UNAVAILABLE|TIMEOUT|FAILED` → resume, `W_SOURCE_CHANGED`, `E_EXTRACT_PARTIAL`, `W_CATALOG_FOLDED_CONFIRMED`), the `tracker watch --until-done` companion; verify lint.
- [ ] 3.3 Write `ds2-status/SKILL.md`: `status --json` and `report` read back per stage, findings grouped by code with plain-language meaning, `next` as the suggestion; verify lint.
- [ ] 3.4 Write `ds2-review/SKILL.md` per D9: `packet items`, popups of ≤4 with card/labels/carried, notes on change/skip, `packet set` per answer, `packet status` read-back, hand-off to `ds2-redraft`; the markdown packet only on request; verify lint and the CLI-writes check (no `DISPOSITION_PACKET.md` or `dispositions.json` edit named).
- [ ] 3.5 Write `ds2-redraft/SKILL.md`: groups from `W_CARRY_AFTER_PROPOSE` or chosen, `propose --only <slug> --redraft` after a paid-step confirmation, `E_HANDOFF_FROZEN` explained; verify lint.
- [ ] 3.6 Write `ds2-prepare/SKILL.md`: `parity prepare [--interface]` with the state/http choice by popup when undeclared, a contradicting flag never issued, the adapter seams and `INDEX.md` explained, `W_PARITY_HARNESS_KEPT` meaning; verify lint.
- [ ] 3.7 Write `ds2-handoff/SKILL.md`: preconditions (parity prepared, gate-passed changes), confirm target dir and `--tools`, `handoff export --into`, then `handoff check` with kept/adopted/unexported and the classification table explained, `E_HANDOFF_FROZEN`/`E_OPENSPEC_VERSION`; verify lint.
- [ ] 3.8 Write `ds2-tracker/SKILL.md`: init/build/health/watch, reading `STATUS.md` back, `W_TRACKER_RUN_STALLED` and `W_TRACKER_STALE_RETIRED`; verify lint.
- [ ] 3.9 Green gate: `uv run pytest -q tests/test_skills.py`.

## 4. The skills lint (D8)

- [ ] 4.1 Add `tests/test_skills.py::test_every_skill_passes_the_lint`: frontmatter parse, `name == dir`, ≥3 quoted trigger phrases, exact allowed tools, every `` `ds2 …` `` span's tokens found in the typer help tree (introspected, not spawned), and `--force`/`handoff export` paragraphs containing a confirmation word; verify it fails on a deliberately broken fixture skill and passes on the shipped eight.
- [ ] 4.2 Add the CLI-writes check: no skill names an edit to a run output, `tests/acceptance.md`, `tests/test-plan.md`, `DISPOSITION_PACKET.md`, `dispositions.json` or `.derive-spec/`; verify on the shipped eight.
- [ ] 4.3 Green gate: `uv run pytest -q tests/test_skills.py && uv run ruff check && uv run ruff format --check`.

## 5. Docs and integration

- [ ] 5.1 README: a "Claude Code skills" section (install, the eight skills in pipeline order, the review popups, the keep-when-edited rule) and the `packet items` row in the packet section; verify the commands shown run as written in a scratch workspace.
- [ ] 5.2 `docs/architecture.md`: a skills layer over the CLI in the pipeline diagram; project CLAUDE.md module notes; verify the Mermaid renders.
- [ ] 5.3 Install the skills into this repo's own `.claude/skills/` with `ds2 skills install` and dogfood `ds2-status` over a stub run; verify the eight directories exist and `.gitignore` already covers `.claude/`.
- [ ] 5.4 Full green gate: `uv run pytest -q && uv run pytest -m openspec -q && uv run ruff check && uv run ruff format --check`.
