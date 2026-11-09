# Proposal

## Why

ds2 is fully `--json`, its exit codes mean one thing each, and `ds2 status` prints the
next runnable command. What is missing is the layer above the CLI: nothing tells an
agent which command fits the moment, how to read a finding, or when a person has to
decide. openspec solves the same gap with a set of `SKILL.md` workflows over its CLI —
`openspec-propose`, `openspec-apply-change`, `openspec-archive-change` — installed into
`.claude/skills/` by `openspec init`, and that is how every change in this repo has
been made.

The place it shows most is the disposition packet. Today it is a markdown round trip:
`packet build`, edit checkboxes in an editor, `packet ingest --stdin`. The questions it
asks (is this a legacy bug? does a Medium-confidence rule hold?) are exactly the kind
this project has been answering through popups for three changes running.

## What Changes

- **Eight run-side skills shipped as package data** under
  `src/derive_spec_v2/skills/<name>/SKILL.md`: `ds2-preflight`, `ds2-derive`,
  `ds2-status`, `ds2-review`, `ds2-redraft`, `ds2-prepare`, `ds2-handoff`,
  `ds2-tracker`. Each is a workflow over `--json` CLI calls with trigger phrases in its
  description and `allowed-tools: Bash(ds2:*), Bash(uv run ds2:*), Read`.
- **`ds2 skills install [--into <dir>] [--json]`** writes `<dir>/.claude/skills/ds2-*/
  SKILL.md` (default: the current directory) and records each file's sha256 in
  `<dir>/.derive-spec/skills.json`; a later install replaces a copy whose bytes match the
  record, writes new skills, and keeps an edited copy with `W_SKILLS_KEPT`. **`ds2 skills
  list [--json]`** shows the shipped set and, under a directory, each one's state
  (`absent` / `installed` / `edited` / `outdated`).
- **`ds2 packet items <run> [--group <slug>] [--carry-from <run>] [--json]`**: the
  packet's items as data — key, group, name, Given/When/Then, the labels that flagged
  it, the current disposition, and carried answers with their agreement — so the review
  skill can serve each item as a popup and record answers with `packet set`. It writes
  nothing; `packet build` and `packet ingest` are unchanged.
- **Design principles every skill follows**: skills orchestrate, the CLI writes (no
  skill hand-edits a run output, acceptance file or ledger cell); exit codes drive
  branches (0 continue, 1 show the findings and ask, 2 stop with the setup error);
  `ds2 status`'s `next` is the fallback; an explicit confirmation before anything that
  spends tokens (`run`, `extract`, `group`, `propose`, `--redraft`) or cannot be undone
  (`--force`, `handoff export`), naming runner, model and the last comparable run's cost
  from `costByTemplate`; no skill issues `--force` without a confirmation.
- **A skills lint test**: every shipped skill has frontmatter whose `name` matches its
  directory, a description with trigger phrases, the allowed tools above; names only
  commands and flags the `ds2` help tree defines; and never mentions `--force` or
  `handoff export` without a confirmation word in the same paragraph.
- README section "Claude Code skills"; docs.

Out of scope: the target-side skills (`ds2-port-next`, `ds2-parity-run`,
`ds2-port-check`, `ds2-port-adapters`) and their install through `handoff export` — a
follow-up change; a Claude Code plugin/marketplace listing; any change to what the
pipeline writes. Design decisions D1–D9.

## Capabilities

### New Capabilities
- `operator-skills`: the shipped skill set, its install/list commands with the keep-
  when-edited rule, the `packet items` data surface, and the lint every skill passes.

### Modified Capabilities
- `disposition-packets`: a read-only `packet items` command exposing the packet's
  items as JSON.

## Impact

- New `src/derive_spec_v2/skills/` (eight `SKILL.md` + `__init__.py` with `bundle()`,
  `install()`, `inventory()`), `cli.py` (a `skills` typer group; `packet items`),
  `packet/__init__.py` (`packet_items()` sharing `build_packet`'s selection and
  `labels_for`), `findings.py` (`W_SKILLS_KEPT`), `pyproject.toml` (package data is
  already whole-package), README, `docs/architecture.md`, `tests/test_skills.py`.
- No prompt, journal, or call-key change: zero effect on runs, replays or cost.
- The skills call the CLI as `ds2` or `uv run ds2`; nothing else is required in a
  workspace. The Go target and the real runs are untouched.
