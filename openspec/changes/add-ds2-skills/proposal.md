# Proposal

## Why

ds2 is fully `--json`, its exit codes mean one thing each, and `ds2 status` prints the
next runnable command. What is missing is the layer above the CLI: nothing tells an
agent which command fits the moment, how to read a finding, or when a person has to
decide. openspec solves the same gap with a set of `SKILL.md` workflows over its CLI —
`openspec-propose`, `openspec-apply-change`, `openspec-archive-change` — installed into
`.claude/skills/` by `openspec init`, and that is how every change in this repo has
been made.

The gap has grown since this change was first proposed (2026-11-09): drafted acts and
the legacy check, the decision-site inventory, the database reset, `**Legacy**:` lines,
and a config key for every option all landed, and each adds a step an operator has to
know to take. The steps that need a person most — is extraction complete, does a rule
hold on the running legacy app, is a flagged rule right — are also the ones that are
cheapest to answer BEFORE the proposals are drafted, because the answers steer the
draft. Today nothing puts them in that order.

## What Changes

- **Eleven skills that follow the pipeline, shipped as package data** under
  `src/derive_spec_v2/skills/<name>/SKILL.md` (D1, D10). Eight form one chain from an
  empty workspace to proposals handed off into the target repo, each ending by naming
  the next (D11):
  `ds2-setup` → `ds2-extract` → `ds2-sites` → `ds2-legacy-check` → `ds2-review` →
  `ds2-draft` → `ds2-prepare` → `ds2-handoff`. Three are companions: `ds2-adapters`
  (fills the harness adapter files, called from the legacy check and prepare),
  `ds2-status` (where a run is and which skill comes next) and `ds2-tracker` (the
  estate view and watching long runs). There is no front-door skill.
- **Review comes before drafting** (D10). `ds2-extract` runs `extract` then `group` and
  stops; sites triage, the legacy check and the packet answers follow; only then does
  `ds2-draft` run `propose`, so `skip`, `change` and `not-sure` answers shape the first
  draft instead of costing a redraft. `ds2-draft` also redrafts a group whose answers
  changed after drafting (D15), replacing the separate `ds2-redraft` of the first draft
  of this proposal.
- **`ds2-setup`** checks the environment with `ds2 doctor --json`, writes a
  `derive-spec.yaml` holding only the keys the operator chose (never a copy of the
  example, whose every key would count as asked for), and reports a refused config
  (`E_CONFIG`, including a derive-spec v1 file) by its key (D14).
- **`ds2-sites`** builds the decision-site inventory and walks the open sites file by
  file, recording "not a rule" answers with `ds2 sites set` and listing the rest as
  coverage gaps (D16).
- **`ds2-legacy-check`** drafts acts (`ds2 acts draft`, paid), runs the generated
  harness against the running legacy app itself — after a confirmation that names the
  legacy database the run truncates — records the evidence with `ds2 acts record`, and
  sorts every contradiction: a mistaken act is fixed through `ds2-adapters` and re-run, a
  rule legacy does not follow becomes a `not-sure` answer carrying what legacy did, and a
  legacy bug the port should fix becomes a `change` answer (D12). Database URLs come only
  from the environment; no skill reads, prints or writes them.
- **`ds2-adapters`** may edit the operator-owned files under
  `.derive-spec/parity/adapters/` — the one exception to "the CLI writes", besides
  `derive-spec.yaml` (D13).
- **`ds2 skills install [--into <dir>] [--json]`** writes `<dir>/.claude/skills/ds2-*/
  SKILL.md` (default: `skills.into`, else the current directory) and records each file's
  sha256 in `<dir>/.derive-spec/skills.json`; a later install replaces a copy whose bytes
  match the record, writes new skills, and keeps an edited copy with `W_SKILLS_KEPT`.
  **`ds2 skills list [--into <dir>] [--json]`** shows the shipped set and each one's
  state (`absent` / `installed` / `edited` / `outdated`) (D2, D3).
- **`ds2 packet items <run> [--group <slug>] [--carry-from <run>] [--json]`**: the
  packet's items as data — key, group, name, Given/When/Then, the labels that flagged
  it, the current disposition, carried answers with their agreement, and the rule's
  current legacy evidence — so the review skill can serve each item as a popup and
  record answers with `packet set`. It writes nothing; `packet build` and `packet
  ingest` are unchanged (D4).
- **Configuration**: the new options follow the cli-configuration rules —
  `packet items` reads `packet.group`, `packet.carry_from` and `output_dir`; a new
  `skills.into` key (a path, relative to the config file) serves `--into`; `--config`
  and `--json/--no-json` on every new command. Run state is unchanged
  (`Config.recorded()` leaves the new section out).
- **Design principles every skill follows**: skills orchestrate, the CLI writes; exit
  codes drive branches (0 continue, 1 show the findings and ask, 2 stop with the setup
  error); an explicit confirmation before anything that spends tokens (`extract`,
  `group`, `propose`, `--redraft`, `acts draft`, `resume`) naming runner, model and a
  comparable run's cost for that stage, and before anything that cannot be undone
  (`--force`, `handoff export`, a harness run) (D7).
- **A skills lint test**: frontmatter, each skill's allowed tools exactly as the
  shipped table gives them, only commands, flags and finding codes ds2 defines, a
  confirmation word beside `--force`, `handoff export` and the harness, no file edit
  outside the two exceptions, and an unbroken chain of hand-offs from `ds2-setup` to
  `ds2-handoff` (D8).
- README section "Claude Code skills"; docs.

Out of scope: the target-side skills that drive implementing each handed-off change
(`ds2-port-next`, `ds2-parity-run`, `ds2-port-check`, the target side of the adapters)
and their install through `handoff export` — in the target, openspec's own apply skill
and the legacy-port schema's per-key instructions carry the work; a front-door skill; a
Claude Code plugin/marketplace listing; any change to what the pipeline writes, journals
or costs; a new way to add a rule extraction missed (an open site stays a reported gap).
Design decisions D1–D17.

## Capabilities

### New Capabilities
- `operator-skills`: the shipped skill chain and its companions, their install/list
  commands with the keep-when-edited rule, the pause points and write rules every skill
  follows, and the lint every skill passes.

### Modified Capabilities
- `disposition-packets`: a read-only `packet items` command exposing the packet's
  items, with their legacy evidence, as JSON; and a rule whose current legacy evidence
  contradicts it needs a call, with its own label (settled at verify, D17).

## Impact

- New `src/derive_spec_v2/skills/` (eleven `SKILL.md` + `__init__.py` with the chain
  order, the allowed-tools table, `bundle()`, `install()`, `inventory()`), `cli.py` (a
  `skills` typer group; `packet items`; `CONFIG_KEYS` entries), `config.py` (a `skills`
  section with `into`, in `PATH_KEYS`, left out of `recorded()`), `packet/__init__.py`
  (`packet_items()` sharing `build_packet`'s selection and `labels_for`),
  `findings.py` (`W_SKILLS_KEPT`), `derive-spec.yaml.example`, README,
  `docs/architecture.md`, `tests/test_skills.py`.
- No prompt, journal, or call-key change: zero effect on runs, replays or cost.
- The skills call the CLI as `ds2` or `uv run ds2`; `ds2-legacy-check` also runs the
  run's own `.derive-spec/parity/harness.py`. The Go target and the real runs are
  untouched.
