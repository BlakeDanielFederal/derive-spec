# Design

## Context

- openspec's skills are one `SKILL.md` each (frontmatter: `name`, `description` with
  trigger phrases, `allowed-tools: Bash(openspec:*)`), installed by `openspec init
  --tools claude` into `.claude/skills/`, refreshed by `openspec update`. This repo's
  own workflow runs on them; the Go target already holds a copy from `handoff export`.
- ds2 package data precedent: `handoff/schemas/legacy-port/` read through
  `importlib.resources.files(...)` (`schema_bundle()`), installed by `install_schema`
  with a hash record so untouched copies upgrade and edited ones are kept
  (`W_HANDOFF_KEPT`); the harness set follows the same rule with `SHIPPED_DIGESTS`.
- `packet build --json` returns only the packet path and counts; the items exist only
  inside `DISPOSITION_PACKET.md` under the `ds2:item:` marker grammar. `labels_for`,
  `needs_call`, `prefill` and `_carried_lines` compute everything an item shows.
- `ds2 status --json` carries `costByTemplate` since change 12; `next` is the runnable
  next command.
- Every stage command is `--json`; exit 0/1/2 are fixed meanings.

## Goals / Non-Goals

**Goals:**
- An operator (or their agent) moves from an empty workspace to a handed-off run by
  asking in plain words, with the CLI doing every write.
- Each skill is a thin, testable workflow: lintable against the real CLI surface.
- The packet becomes a conversation, not a file edit.

**Non-Goals:**
- Target-side skills and their export into a port repo (follow-up).
- A plugin/marketplace listing.
- Any change to what runs write, journal, or cost.

## Decisions

**D1 — Skills are package data; `ds2 skills install` is the installer.** Files live at
`src/derive_spec_v2/skills/<name>/SKILL.md`; `skills.bundle()` mirrors `schema_bundle()`.
The package is already whole-package in `pyproject.toml`, so no build change. Rejected: a
plugin repo (second release train for eight files); committing `.claude/skills/ds2-*` here
only (reaches no other workspace).

**D2 — Install record at `<dir>/.derive-spec/skills.json`.** `{written: {rel: sha256},
at, version}`. Rule per file: no file → write; bytes == recorded → replace when the
shipped text differs (`written`) else `unchanged`; bytes ≠ recorded (or no record and
bytes ≠ shipped) → keep, `W_SKILLS_KEPT`, exit 1. Writes go through
`textio.write_bytes_atomic`. `--into` defaults to cwd because the operator's Claude Code
session runs where `derived-specs/` lives, not inside a run. Rejected: recording in the
run's `state.json` (skills belong to a workspace, which holds many runs).

**D3 — `ds2 skills list` states.** `absent`, `installed` (== shipped), `outdated`
(== record, ≠ shipped), `edited` (≠ record). A workspace with no record compares against
the shipped text only (`installed`/`edited`). Writes nothing.

**D4 — `ds2 packet items` is the review skill's data source.** Reuses `build_packet`'s
selection (`needs_call`, group scoping, `plan` from `--carry-from`) and `labels_for`;
emits per item `key, group, name, given, when, then, labels, disposition, carried[]`
and `clean` per group; refusals identical to `packet build`. With `--carry-from` it
writes `carry.json` exactly as `packet build` does (the plan is the product; the packet
file is not). Rejected: having the skill parse `DISPOSITION_PACKET.md` (marker grammar
is tamper-evident by design, not an API) or a `--items` flag on `packet build` (build's
contract is "write the packet"; items is read-only).

**D5 — Frontmatter and triggers.** `name: ds2-<verb>`, `description` with 3–5 user
phrases ("derive specs from this repo", "answer the packet", "hand off to the target"),
`allowed-tools: Bash(ds2:*), Bash(uv run ds2:*), Read`, `license: Apache-2.0`,
`compatibility: Requires the ds2 CLI (uv run ds2) and, for propose/handoff, openspec
1.15.0+`. Rejected: `Bash(*)` (a skill that can run anything cannot be trusted to
"orchestrate, not write").

**D6 — Skill shape.** Each skill: *When to use* → *Preconditions* (what `ds2 status
--json` must say) → *Steps* (numbered, each a CLI call with the fields to read) →
*Interpreting findings* (a table of codes → what to say / do) → *Pause points* →
*Hand-off* (which skill comes next). Prose mirrors openspec's: imperative, no runtime
context copied in.

**D7 — Pause points are part of the contract, not style.** `derive`/`redraft`: state
runner, model, and the sibling run's total from `costByTemplate` (sum of `costUsd`) when
one exists; wait for yes. `derive`: `--force` only after a popup that names what moves to
`.derive-spec/previous/`. `handoff`: confirm target dir and tools before `export`.
`prepare`: when no interface is declared, a popup chooses `state` vs `http`; a
contradicting flag is explained, never issued. The lint (D8) enforces the `--force` and
`handoff export` cases textually.

**D8 — The skills lint.** `tests/test_skills.py`: parse frontmatter; `name ==` dir;
description ≥ 3 quoted phrases; allowed tools exact; collect every `` `ds2 …` `` span
and check each token against the help tree (`typer` app introspection, not subprocess);
for every paragraph containing `--force` or `handoff export`, require one of `confirm`,
`ask`, `popup`. Rejected: a runtime harness that executes skills (they are prose for
an agent; the CLI they call is already tested).

**D9 — Review flow.** `packet items` → group items by group slug → popups of ≤4 →
for `change`/`skip` ask the note (one question per item needing one) → `packet set` per
answer (`--note` quoted) → `packet status --json` read back → point at `ds2-redraft` when
propose is already done (`W_CARRY_AFTER_PROPOSE` or `state.propose.status == done`).
Clean rules are listed, not asked (keep-by-default is the pipeline's rule); the
markdown packet is offered only on request.

## Risks / Trade-offs

- **Prose drifts from the CLI.** Mitigation: the lint fails on any command or flag the
  help tree lacks; a renamed flag breaks the suite before it ships.
- **A skill run by a different agent.** `allowed-tools` is Claude Code's; another agent
  may ignore it. Mitigation: the "CLI writes" rule is also stated in each skill.
- **Popup fatigue on a large estate.** 40 flagged rules is 10 popups. Mitigation:
  `--group` scoping is the first step the skill offers; carried agreements are
  pre-answered as `keep`-by-agreement only when the user says so (never silently).
- **Install into the wrong directory.** Default cwd could be a run dir. Mitigation: the
  installer warns when `<dir>/.derive-spec/state.json` exists ("this is a run; skills
  belong in the workspace above") and still obeys an explicit `--into`.
