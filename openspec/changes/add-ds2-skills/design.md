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
  `needs_call`, `prefill` and `_carried_lines` compute everything an item shows. The
  packet refuses an ungrouped run, so `group` must run before any review.
- `ds2 status --json` carries `costByTemplate` (calls, repairs, replays, cost and the
  `phase` per template); `next` is the runnable next command, always with `--resume`.
- Since 2026-11-09 (the first draft of this change): `ds2 acts draft|record|status`
  and the harness modes `--legacy-only`, `--coverage`, `--mutants`, run from the run
  directory as `python .derive-spec/parity/harness.py analysis/legacy-check …` and
  piped into `ds2 acts record --stdin`; `ds2 sites build|set|status`; a generated
  `align.py` that truncates the declared legacy database, its URL only from
  `DS2_PARITY_LEGACY_DB`; `**Legacy**:` lines in drafted specs and
  `W_SPEC_CITATION_DRIFT` in `handoff check`; a `derive-spec.yaml` key for every option
  (unknown keys refused, a written key counts as asked for, every new option needs a
  key or a recorded command-line-only reason, which a test enforces). `acts draft` and
  `sites build` need only a finished catalog, not groups.
- Every stage command is `--json`; exit 0/1/2 are fixed meanings.

## Goals / Non-Goals

**Goals:**
- An operator (or their agent) moves from an empty workspace to proposals handed off
  into the target by asking in plain words, one stage skill at a time, with the CLI
  doing every write but two named exceptions.
- Every answer a person gives lands before the proposals are drafted.
- Each skill is a thin, testable workflow: lintable against the real CLI surface.

**Non-Goals:**
- Target-side skills and their export into a port repo (follow-up).
- A plugin/marketplace listing; a front-door skill.
- Any change to what runs write, journal, or cost.

## Decisions

**D1 — Skills are package data; `ds2 skills install` is the installer.** Files live at
`src/derive_spec_v2/skills/<name>/SKILL.md`; `skills.bundle()` mirrors `schema_bundle()`.
The package is already whole-package in `pyproject.toml`, so no build change. Rejected: a
plugin repo (second release train for eleven files); committing `.claude/skills/ds2-*`
here only (reaches no other workspace).

**D2 — Install record at `<dir>/.derive-spec/skills.json`.** `{written: {rel: sha256},
at, version}`. Rule per file: no file → write; bytes == recorded → replace when the
shipped text differs (`written`) else `unchanged`; bytes ≠ recorded (or no record and
bytes ≠ shipped) → keep, `W_SKILLS_KEPT`, exit 1. Writes go through
`textio.write_bytes_atomic`. `--into` falls back to the `skills.into` key (a path,
relative to the config file like every path key), then to cwd, because the operator's
Claude Code session runs where `derived-specs/` lives, not inside a run. Rejected:
recording in the run's `state.json` (skills belong to a workspace, which holds many
runs); making `--into` command-line only (`handoff.into` set the precedent for a target
directory key).

**D3 — `ds2 skills list` states.** `absent`, `installed` (== shipped), `outdated`
(== record, ≠ shipped), `edited` (≠ record). A workspace with no record compares against
the shipped text only (`installed`/`edited`). Writes nothing.

**D4 — `ds2 packet items` is the review skill's data source.** Reuses `build_packet`'s
selection (`needs_call`, group scoping, `plan` from `--carry-from`) and `labels_for`;
emits per item `key, group, name, given, when, then, labels, disposition, carried,
evidence` (plus category, priority, confidence, source and `needsCall`; `disposition` is
`{disposition, note}` or null, `carried` is `{from, fromRunId, agree, disposition,
sources[]}` or null) and `clean` per group; refusals identical to `packet build`. `evidence` is the
rule's current legacy evidence by kind (`legacy`: holds | contradicts | unchecked |
broken, `coverage`, `mutation`, with the reasons and any stale kinds) or null — read only when the run has an acts or evidence
store (`acts.evidence.has_stores`), so a run without one is never reconciled. With
`--carry-from` it writes `carry.json` exactly as `packet build` does (the plan is the
product; the packet file is not). Options read `packet.group` / `packet.carry_from`,
the run directory `output_dir`. Rejected: having the skill parse
`DISPOSITION_PACKET.md` (marker grammar is tamper-evident by design, not an API); a
`--items` flag on `packet build` (build's contract is "write the packet"; items is
read-only); leaving evidence out (the reviewer would answer a rule legacy already
contradicted without seeing it).

**D5 — Frontmatter, triggers and one allowed-tools table.** `name: ds2-<verb>`,
`description` with 3–5 user phrases ("set up derive-spec for this repo", "answer the
packet", "hand off to the target"), `license: Apache-2.0`, `compatibility: Requires the
ds2 CLI (uv run ds2) and, for draft/prepare/handoff, openspec 1.15.0+`. `allowed-tools`
is the base `Bash(ds2:*), Bash(uv run ds2:*), Read` plus, from one table in
`skills/__init__.py`:

| skill | extra tools |
|---|---|
| `ds2-setup` | `Edit(**/derive-spec.yaml)` |
| `ds2-sites` | `Edit(**/derive-spec.yaml)` (only `sites.patterns`) |
| `ds2-legacy-check` | `Bash(python .derive-spec/parity/harness.py:*)`, `Bash(python3 .derive-spec/parity/harness.py:*)` |
| `ds2-adapters` | `Edit(**/.derive-spec/parity/adapters/**)` |

Claude Code checks the Write tool against `Edit(path)` rules; a `Write(path)` rule never
matches, so one `Edit` rule covers creating and changing a file (found while applying,
from the Claude Code permissions documentation).

Rejected: `Bash(*)` or `Bash(python:*)` (a skill that can run anything cannot be
trusted to "orchestrate, not write"); one tool set for all skills (would hand every
skill the harness and the adapter files).

**D6 — Skill shape.** Each skill: *When to use* → *Rules* (how to call ds2, what it may
write) → *Preconditions* (what `ds2 status
--json` must say) → *Steps* (numbered, each a CLI call with the fields to read) →
*Interpreting findings* (a table of codes → what to say / do) → *Pause points* →
*Hand-off* (which skill comes next, and when a stage is skipped). Prose mirrors
openspec's: imperative, no runtime context copied in.

**D7 — Pause points are part of the contract, not style.** Before a paid call
(`extract`, `group`, `propose`, `--redraft`, `acts draft`, `resume`): state runner,
model and — when a sibling run's `ds2 status --json` carries `costByTemplate` — the sum
of `costUsd` over the templates of this stage's phases; wait for yes. Before something
that cannot be undone: `--force` (names what moves to `.derive-spec/previous/`),
`handoff export` (target dir and tools), a harness run (D12). `ds2-prepare`: when no
interface is declared and the run has no acts store, a popup chooses `state` vs `http`;
a contradicting flag is explained, never issued. The lint (D8) enforces the `--force`,
`handoff export` and harness cases textually.

**D8 — The skills lint.** `tests/test_skills.py`: parse frontmatter; `name ==` dir;
description ≥ 3 quoted phrases; allowed tools equal to the D5 table; collect every
`` `ds2 …` `` span and check each token against the help tree (typer introspection, not
subprocess); every `E_*`/`W_*` code a skill names is in `findings.CODES`; every
paragraph containing `--force`, `handoff export` or `harness.py` holds one of `confirm`,
`ask`, `popup`; no skill names an edit outside the D13 exceptions; following each chain
skill's *Hand-off* from `ds2-setup` visits the eight chain skills in order and ends at
`ds2-handoff`. Rejected: a runtime harness that executes skills (they are prose for an
agent; the CLI they call is already tested).

**D9 — Review flow.** `packet items` (offering `--carry-from <sibling>` when a sibling
run of the same legacy holds answers) → group items by group slug → popups of ≤4,
each showing the rule, the labels, carried answers and its legacy evidence → for
`change`/`skip`/`not-sure` ask the note (one question per item needing one) → `packet
set` per answer (`--note` quoted) → `packet status --json` read back. Items the legacy
check already answered show that answer and are asked only to confirm. Clean rules are
listed, not asked (keep-by-default is the pipeline's rule); the markdown packet is
offered only on request.

**D10 — The chain puts every answer before drafting.** Order: `ds2-setup` →
`ds2-extract` (`extract`, then `group --resume`; both under one confirmation, since the
packet needs groups and grouping drafts nothing) → `ds2-sites` → `ds2-legacy-check`
(skipped when the legacy app cannot run) → `ds2-review` → `ds2-draft` (`propose
--resume`) → `ds2-prepare` → `ds2-handoff`. Before `propose`, `ds2-draft` reports open
sites, current contradictions without an answer, and unanswered packet items, and asks
whether to draft anyway. Rejected: `ds2 run` as the derive step (it drafts before any
answer exists, so every answer would cost a redraft per affected group). A run made by
`ds2 run` still works: `ds2-status` places it after drafting and `ds2-draft` redrafts.

**D11 — Stage skills only; each names the next.** No front-door skill: each chain skill's
*Hand-off* names the next one (and the one after it when a stage is skipped), and
`ds2-status` maps a run's state to the skill that continues it (extract not done →
`ds2-extract`; no sites inventory → `ds2-sites`; no acts store and the operator has not
declined the check → `ds2-legacy-check`; open packet items → `ds2-review`; propose not
done or an answer newer than its change → `ds2-draft`; not prepared → `ds2-prepare`; not
handed off → `ds2-handoff`). Rejected: a `ds2-pipeline` front door (the user chose stage
skills; a second router would duplicate `ds2-status`).

**D12 — The legacy check runs the harness itself.** Steps: declare the legacy database
when undeclared (`ds2 acts draft <run> --legacy-database <name>`, so the reset adapter is
generated) → `acts draft` (paid, D7) → act findings (`W_ACT_HAND` → `ds2-adapters`
writes the override; `W_ACT_REJECTED`, `W_ACT_MISSING`, `W_RESET_*` explained) → a
confirmation naming the declared legacy database the reset truncates (read from the
run's `openspec/config.yaml`), the number of acts, and that `--mutants` edits the copy
under `DS2_PARITY_LEGACY_SRC` → from the run directory, `python
.derive-spec/parity/harness.py analysis/legacy-check --legacy-only | ds2 acts record
--stdin .` → `ds2 acts status <run> --json` → per contradiction a popup: the act is
wrong (fix through `ds2-adapters`, run again), the rule is wrong (`packet set … not-sure
--note "<what legacy did>"`: an open question in the draft), or legacy has a bug the
port fixes (`packet set … change --note …`); `broken` is always the act's fault. Then
`--coverage` / `--mutants` are offered, each a separate confirmed run (`W_ACT_UNREACHED`,
`W_ACT_SURVIVED`). URLs come only from the environment Claude Code was started in
(`DS2_PARITY_LEGACY_URL`, `DS2_PARITY_LEGACY_DB`, `DS2_PARITY_LEGACY_SRC`); a harness exit
2 naming one is relayed with where to set it; no skill reads, prints or writes the
database URL. Rejected: handing the operator the command to run (the user's choice:
the skill runs it after the confirmation); a new `ds2 acts check` wrapper command (adds
CLI surface for what one pipe already does).

**D13 — Two write exceptions.** "The CLI writes" holds except for (a) `ds2-adapters`
editing `.derive-spec/parity/adapters/*.py` — operator-owned by design, never clobbered by
ds2 — but never a file `.derive-spec/parity/generated.json` lists, and never a
credential (adapters read URLs from the environment); (b) `ds2-setup` and `ds2-sites`
writing `derive-spec.yaml` — the operator's input, not a run output — only after
showing the text and a yes. Each write is shown as a diff first. Rejected: no
exception (the legacy check cannot run a hand act or coverage without adapter code, and
a config would have to be typed by hand).

**D14 — Setup writes only the chosen keys.** `ds2-setup` asks for source, output
directory, runner and model, target stack and architecture, and budgets by popup,
writes a `derive-spec.yaml` holding only the answered keys plus a header comment
pointing at `derive-spec.yaml.example`, then runs `ds2 doctor --json`: `E_CONFIG` names
the key (a v1 file names `source_root`), `W_RUNNER_ISOLATION` and a missing or old
openspec are explained. An existing file is read, never replaced; additions are edits.
Rejected: copying the example (every key would count as asked for and replace a run's
recorded runner and target on resume).

**D15 — One skill drafts and redrafts.** `ds2-draft` runs `propose --resume` for a run
not yet drafted, `propose --only <slug> --resume` for a gate-failed change, and `propose
--only <slug> --redraft` for a group whose answers changed after its change was drafted
(`W_CARRY_AFTER_PROPOSE`, or an answer newer than the change); `E_HANDOFF_FROZEN`
explains that a handed-off run is fixed in the target instead. Rejected: a separate
`ds2-redraft` (two skills owning `propose` would split one decision).

**D16 — Sites triage is per file.** `ds2 sites build` (zero calls) → `ds2 sites status
<run> --json --all` → open sites grouped by file, one popup per file of ≤4 sites (a
plumbing file is one answer: `ds2 sites set <run> <file> not-a-rule --note …`; a range is
`<file>:<a>-<b>`); a site the operator calls a missed rule stays open and is listed at
the hand-off as a coverage gap. `W_SITES_UNINVENTORIED` offers `sites.patterns` entries
(shown, written on a yes, then `sites build` again). Rejected: asking site by site (run
4 had 28 open sites, about 13 in four plumbing files).

**D17 — Settled at verify (2026-11-15).** An independent review found two defects and
eleven gaps; the user settled the two open calls in a popup:
- *A contradicted rule needs a call.* A current legacy `contradicts` joins the one
  needs-a-call predicate with the label "legacy contradicts this rule: <reason>", so
  `packet build`, `packet items`, `packet status`, `W_PACKET_OPEN` and the tracker's
  calls column all show it, even on a rule nothing else flagged (before, `packet items`
  left it in `clean` and the pre-draft check could never count it). The evidence is read
  only behind `has_stores`; an unreadable store refuses every packet command
  (`E_CONFIG`, exit 2), while `propose` and the tracker, which only warn or count, leave
  those rules out. Rejected: only `packet items` listing it (the markdown packet and the
  counts would disagree with the skills); the skills joining `acts status` themselves.
- *A configured `packet.group` narrows every packet read.* Skills check the payload's
  `scope` and say so when it is not `all groups`; `ds2-setup` never writes
  `packet.group` or `packet.carry_from`. Rejected: an `--all-groups` flag.
- *Fixed as found:* outages before drafting continue the stage that stopped
  (`ds2 extract … --resume`, `ds2 group … --resume`, `ds2 propose … --resume`) — never
  `ds2 resume`, which runs every remaining stage, propose included; `ds2 status --json`
  gains `runner` and `model`, which every paid confirmation names; `ds2-prepare` tells
  an acts store by the `acts` block of `ds2 status` (`ds2 acts status` lists every rule
  even without one); "prepared" is each gate-passed change's `tests/acceptance.md` and
  `parity/scenarios.json` (`ds2 parity status` cannot tell); `ds2-status`'s table is
  read top-down, first match wins, drafted and handed-off runs first; `ds2-handoff`
  describes `kept` (change ids) and `keptFiles` (target files) correctly and names the
  implementer, not itself, as who corrects the target; `ds2-setup` treats `E_CONFIG` as
  its job (a v1 file is recognised from it) and warns before writing a runner, model or
  target into a workspace with runs; codes registered but never emitted are no longer
  explained. `skills install` refuses a directory that does not exist, reports a file it
  cannot write and an unreadable `skills.json` as `E_CONFIG` (exit 2) instead of a
  traceback or eleven false "edited" warnings, and records what it did write even when
  another file fails. The lint now reads fenced blocks and every `ds2` in a span, knows
  more edit verbs, lets a "never" excuse only the verb it precedes, checks a
  confirmation per list item and table row ("asked for" no longer counts), checks codes
  in the frontmatter and that some command emits them, refuses printing or reading a
  database-URL variable, and requires each hand-off to name exactly its next skill.
- *Known, not fixed:* a skill dropped by a newer package leaves its file and is no
  longer reported; `packet items` refuses a handed-off run whose target moved, as
  `packet status` already did.

## Risks / Trade-offs

- **Prose drifts from the CLI.** Mitigation: the lint fails on any command, flag or
  finding code ds2 lacks; a renamed flag breaks the suite before it ships.
- **A skill run by a different agent.** `allowed-tools` is Claude Code's; another agent
  may ignore it. Mitigation: the write rules are also stated in each skill.
- **The harness truncates a real database.** Mitigation: the reset adapter refuses a
  database other than the declared one; the skill names that database in its
  confirmation; `--mutants` works only on the copy under `DS2_PARITY_LEGACY_SRC` and
  restores it with a sha256 check.
- **Harness permission patterns depend on the working directory, and last one turn.**
  The pre-approved pattern matches the command as the skill writes it, run from the run
  directory (a `cd` into a folder inside the workspace does not prompt, and each part of
  the pipe is checked on its own: `ds2 acts record` is covered by `Bash(ds2:*)`). A
  skill's `allowed-tools` applies only during the turn that invoked it and clears at the
  operator's next typed message, so a harness run in a later turn asks again — a second
  gate rather than a failure (popup answers stay within the turn). Checked against the
  Claude Code skills and permissions documentation while applying; live pre-approval
  could not be observed from the applying session, which ran in auto mode.
- **Popup fatigue on a large estate.** 40 flagged rules is 10 popups. Mitigation:
  `--group` scoping is the first step the review offers; carried agreements are
  pre-answered as `keep`-by-agreement only when the user says so (never silently).
- **Install into the wrong directory.** Default cwd could be a run dir. Mitigation: the
  installer warns (`W_SKILLS_RUN_DIR`, exit 1) when `<dir>/.derive-spec/state.json` exists ("this is a run; skills
  belong in the workspace above") and still obeys an explicit `--into`.

## Settled with the user

2026-11-15, before the revision: the chain ends at handoff; every answer comes before
drafting (D10); stage skills only, no front door (D11); the legacy-check skill runs the
harness itself after a confirmation naming the database (D12).

2026-11-15, after the revision, each as drafted:
- A contradicted rule that is wrong is recorded `not-sure` with what legacy did as the
  note (D12), not `change` or `skip`.
- A site called a missed rule stays open as a reported gap; no sliced re-run is offered
  (D16).
- `--coverage` and `--mutants` are offered after `--legacy-only`, each a separate
  confirmed run (D12).
- The harness command is pre-approved in `ds2-legacy-check`'s allowed tools; the
  skill's confirmation is the one gate (D5).
- `ds2-draft` reports what is still unanswered and asks; it neither refuses nor drafts
  silently (D10).
- Drafting and redrafting stay one skill (D15).
- `packet items` carries each rule's legacy evidence (D4).
- `ds2-setup` writes `derive-spec.yaml` itself after showing it (D13, D14).
- `--into` gets a `skills.into` key rather than a command-line-only reason (D2).

2026-11-15, at verify (D17): a current legacy `contradicts` makes a rule need a call
everywhere the predicate is used; skills check a narrowed `scope` and say so.

## Compatibility

Additive: new commands, a new config section (`skills.into`, left out of
`Config.recorded()`, so `state.configSha256` is unchanged), a new finding code, and new
package data. Nothing a run writes, journals or replays changes. A `derive-spec.yaml`
written before this change stays valid.
