# derive-spec v2

A fully autonomous pipeline that turns a legacy repository into OpenSpec
proposal packages, runnable through **any** AI coding CLI (Claude Code, GitHub
Copilot CLI, Codex CLI, Gemini CLI, or any custom command).

It ports the extraction methodology sharded per-module business-rule
mining with per-rule citation referees and a two-judge P0 panel — into a
standalone orchestrator where the AI CLI is a pluggable headless "runner".

```
legacy repo ──▶ extract ──▶ BUSINESS_RULES.md + DATA_OBJECTS.md   (RULE-NNN cards)
                   │            sharded Method-A mining · citation referees ·
                   │            P0 two-judge panel · consolidation
                   ▼
                group ──▶ GROUPINGS.json   (setup/scaffolding set FIRST, then capabilities)
                   ▼
                propose ─▶ openspec/changes/derive-<slug>/{proposal.md, design.md,
                              tasks.md, specs/<capability>/spec.md}
                   │         every change gated by `openspec validate --strict`
                   ▼
                PIPELINE_REPORT.md          (counts, coverage gaps, open items, resume commands)

after the run (deterministic, zero runner calls):
  parity prepare ─▶ acceptance evidence, parity scenarios + harness, openspec/INDEX.md
  handoff export ─▶ a configured openspec workspace in the modern repo
  handoff check  ─▶ what the operator changed there, classified against the run
```

The pipeline is deterministic code; every agentic step is one schema-validated,
journaled call to the configured runner. **Runners never write files** — the
orchestrator is the sole filesystem writer, and the legacy repo is read-only.

## Install

```bash
uv sync                       # python 3.12+; installs the ds2 CLI
uv run ds2 doctor             # check python, the openspec CLI, runner CLIs
npm install -g @fission-ai/openspec   # if doctor reports it missing
```

Propose is tested against openspec 1.14.0 and 1.15.0; `ds2 handoff export` needs
1.15.0 or newer. Doctor prints the installed version but does not check it: an
older openspec passes doctor, and handoff refuses it with `E_OPENSPEC_VERSION`.

## Quick start

```bash
# the whole pipeline, autonomous:
uv run ds2 run /path/to/legacy-repo --runner claude

# make the setup/scaffolding package concrete:
uv run ds2 run /path/to/legacy-repo --runner claude \
    --target-stack "Java 21, Spring Boot 3" \
    --target-architecture docs/target-architecture.md

# any runner works the same way:
uv run ds2 run /path/to/legacy-repo --runner copilot
uv run ds2 run /path/to/legacy-repo --runner codex
uv run ds2 run /path/to/legacy-repo --runner gemini
DS2_RUNNER_CMD='my-agent --stdin' uv run ds2 run /path/to/legacy-repo --runner custom

# one slice of a large estate (glob over shard names and file paths):
uv run ds2 run /path/to/legacy-repo --pattern 'billing/*'
```

An existing output directory is never silently overwritten: `--resume` continues
a stopped run (or use `ds2 resume <output>`), and `ds2 run|extract --force` starts it
over. Force moves everything the earlier run generated or recorded into
`.derive-spec/previous/<old-runId>/` (`-2`, `-3` when taken), keeping relative paths:
its state, call journal, dispositions, carry table, parity verdicts, everything under
`analysis/` except your own inputs `analysis/topology.json` and `analysis/depends.json`
(they stay, so the new run shards and orders the same way), `PIPELINE_REPORT.md`, `DISPOSITION_PACKET.md`,
`openspec/INDEX.md`, and `openspec/changes/derive-*`. The filled parity adapters
(`.derive-spec/parity/`) and `openspec/config.yaml` stay. The payload's `movedAside`
names the directory; nothing is deleted, and every call of the new run is paid again.
`ds2 group|propose --force` are refused with `E_CONFIG` (one stage cannot be reset in
an append-only journal), and any `--force` is refused once the run has been handed off
(`E_HANDOFF_FROZEN`). To re-draft one change, use `propose --only <slug> --redraft`
(see [Steering a run](#steering-a-run-with-dispositions-optional)).

Output lands in `./derived-specs/<source-name>/` (override with `--output`):

```
derived-specs/<system>/
├── analysis/
│   ├── BUSINESS_RULES.md        # RULE-NNN cards, referee-checked, P0 panels applied
│   ├── DATA_OBJECTS.md         # the estate's records/DTOs with field tables
│   ├── rules_result.json       # the catalog — checkpointed mid-run (partial + progress), final at the end
│   ├── extract-rules.modules.json  # the shard list (module mode; small estates run in lens mode without one)
│   ├── GROUPINGS.json          # bootstrap group first, then capability groups
│   ├── depends.json            # optional, hand-authored implementation-order edges
│   └── trace/                  # RULE-NNN → requirement → citation sidecars
├── openspec/
│   ├── config.yaml             # derivation context + per-artifact rules
│   ├── INDEX.md                # numbered implementation order (parity prepare)
│   └── changes/derive-<slug>/  # one proposal package per group, gate-passed;
│                               #   parity prepare adds tests/acceptance.md, tests/test-plan.md + parity/
├── .derive-spec/
│   ├── state.json, journal.jsonl     # stage state + call journal (resume)
│   ├── dispositions.json, parity.json  # recorded answers and verdicts (append-only)
│   ├── carry.json                    # answers matched from a prior run (packet build --carry-from)
│   ├── parity/                       # the harness + adapter seams (upgraded while untouched)
│   ├── previous/<runId>/             # earlier runs `--force` moved aside, paths kept
│   └── handoff.json                  # what was handed off; its presence freezes the run
├── DISPOSITION_PACKET.md       # when you build one
└── PIPELINE_REPORT.md          # the human record of the run
```

Each drafted requirement shows where its behavior lives in the legacy code, one line
per key between its description and its first scenario:

```markdown
**Legacy**: RULE-012 — `conduit/user/views.py:63-64` in `update_user`; also cited `conduit/user/views.py:57-66`
```

ds2 writes the line from the rule card after the specs draft returns, and leaves it
out of the copy of the spec the tasks prompt embeds, so no prompt or call key changes.
openspec reads a `**Label**:` line as metadata, so it is not part of the requirement's
text (or its 500-character limit). A rule with no other sightings ends after its anchor;
one with no recorded anchor has no `in` part.

The **first change** is the setup/scaffolding package: the rules that define the
foundation (core records, create/persist lifecycle, initialization, identity).
With a target stack/architecture its tasks are concrete scaffold steps; without,
it stays target-agnostic and records the stack choice as an open question.

## Commands

```
ds2 run <source>        the full pipeline (extract → group → propose → report)
ds2 extract <source>    Stage A alone
ds2 group <output>      Stage B alone
ds2 propose <output>    Stage C alone (--only <slug> for one group; add --redraft to draft it again)
ds2 status <output>     stage statuses, change gates, next command (runnable as printed)
ds2 resume <output>     continue a stopped run (stage states + call journal replay)
ds2 report <output>     re-render PIPELINE_REPORT.md (every invocation's findings, the call total)
ds2 doctor              environment checks (python, openspec, runner CLIs)
ds2 version             print the version

ds2 tracker init|build|health|watch      estate coverage across runs (see below)
ds2 packet build|items|ingest|status|set optional product steering: keep/change/skip per rule
ds2 sites build|set|status <output>      decision sites in the mined code: cited, not-a-rule, open
ds2 sites parsers [list|install] <output> the grammars a run's languages use; install the missing ones
ds2 acts draft <output>                  optional: the runner drafts each rule's act as data (and the reset's tables)
ds2 acts record|status <run|target>      evidence from running acts on legacy alone
ds2 parity prepare|record|status         acceptance evidence, recorded verdicts, the INDEX
ds2 handoff export <run> --into <target> deliver a finished run into the target repo
ds2 handoff check <run|target>           classify every edit in the target against the run
ds2 skills install|list [--agent <a>]    the operator skills (Claude Code, Copilot CLI) that walk the pipeline
```

Every command except `version` takes `--json` (`--no-json` turns off a config's
`output.json`) and `--config`, and every run directory argument falls back to the
config's `output_dir` (see Configuration). Exit codes: `0` clean · `1` findings or failed
gates (partial results still produced) · `2` setup error (bad source, no shards, missing
CLI, an unknown runner, a missing or malformed config file or a key it does not define,
a run that already exists without `--resume`, `--force` on a stage command, a run
directory neither the command line nor the config gives). A setup error writes no run state,
and under `--json` it is a JSON payload on stdout whose `findings` name it (`E_CONFIG`,
`E_SOURCE_MISSING`, …). `ds2 status` warns `W_CATALOG_FOLDED_CONFIRMED` (still exit 0,
nothing written) when a catalog extracted before merged duplicates were removed lists a
rule as both folded and confirmed; re-derive for a clean catalog.

## Operator skills (Claude Code, GitHub Copilot CLI)

ds2 ships eleven operator skills — `SKILL.md` workflows over this CLI, the way
`openspec init` installs openspec's — that walk an operator from an empty workspace to
proposals handed off into the target, asking wherever a person decides. One text serves
both agents; each agent gets its own copy, in the folder it reads:

```bash
uv run ds2 skills install                 # GitHub Copilot CLI: .github/skills/ds2-*/SKILL.md (the default)
uv run ds2 skills install --agent claude  # Claude Code: .claude/skills/ds2-*/SKILL.md
uv run ds2 skills install --agent both    # both copies
uv run ds2 skills list                    # each copy and its state: installed, outdated, edited, absent, not-targeted
```

**Choosing the agent.** `--agent`, else `skills.agent` in `derive-spec.yaml` (`claude`,
`copilot` or `both`), else the agents whose copies the workspace already holds (an
existing Claude Code workspace keeps getting Claude copies, with `W_SKILLS_AGENT_UNSET`
saying to set the key), else `copilot`. **A Claude Code user in a new workspace passes
`--agent claude` (or sets `skills.agent: claude`)**: Claude Code never reads
`.github/skills/`. Once installed, `ds2-setup` asks which agent runs the skills and
writes the key. Copilot CLI loads `.github/skills/` before `.claude/skills/` ("first
found wins"), so a workspace may hold both copies and each agent reads its own.

**Pre-approved tools per agent.** The two copies differ only in their `allowed-tools`
line, each in its agent's grammar:

| Claude Code | GitHub Copilot CLI | Skills |
|---|---|---|
| `Bash(ds2:*)`, `Bash(uv run ds2:*)`, `Read` | `shell(ds2:*)`, `shell(uv run ds2:*)`, `read` | all eleven |
| `Edit(**/derive-spec.yaml)` | `write(derive-spec.yaml)` | `ds2-setup`, `ds2-sites` |
| `Bash(python[3] .derive-spec/parity/harness.py:*)` | `shell(python[3] .derive-spec/parity/harness.py:*)` | `ds2-legacy-check` |
| `Edit(**/.derive-spec/parity/adapters/**)` | `write(.derive-spec/parity/adapters/*)` | `ds2-adapters` |

Anything not listed is asked for by the agent as usual. Questions are asked with the
agent's own question tool (Claude Code's question popup, Copilot CLI's `ask_user`), at
most four at a time.

**Changing agents.** Install writes only the targeted agent's folder. Copies for an
agent no longer chosen are left in place, never deleted, and no longer upgraded:
`ds2 skills list` shows them as `not-targeted` and install warns
`W_SKILLS_NOT_TARGETED` once. Remove the folder yourself if you no longer want it.

Eight skills form one chain; each ends by naming the next, and `ds2-status` names the
one that continues any run. Every question comes before the proposals are drafted, so
the answers shape the first draft instead of costing a redraft:

| Skill | Runs | Asks the operator |
|---|---|---|
| `ds2-setup` | `ds2 doctor`; writes `derive-spec.yaml` | source, runs directory, runner and model, target stack, the skills' agent — only the keys answered are written |
| `ds2-extract` | `ds2 extract`, then `ds2 group` (paid) | a yes, after the runner, model and a comparable run's cost; `--force` only after asking |
| `ds2-sites` | `ds2 sites build/status/set` (free) | per file: not a rule (with a note), or a missed rule, reported as a gap |
| `ds2-legacy-check` | `ds2 acts draft` (paid), the harness against running legacy, `ds2 acts record` | a yes naming the database the reset truncates; per contradiction: the act is wrong, the rule is wrong (`not-sure`), or legacy has a bug (`change`); coverage and mutants on offer |
| `ds2-review` | `ds2 packet items`, `ds2 packet set` (free) | keep / change / skip / not-sure per flagged rule, up to four at a time, each shown with its legacy evidence |
| `ds2-draft` | `ds2 propose` (paid); repairs a failed gate; redrafts a group whose answers changed | what is still unanswered, then a yes after the cost |
| `ds2-prepare` | `ds2 parity prepare`, `ds2 parity status` (free) | `state` or `http`, when nothing declares an interface |
| `ds2-handoff` | `ds2 handoff export`, `ds2 handoff check` | the target directory and tools, in a question that says the run is frozen afterwards |

The companions: `ds2-adapters` fills the harness's adapter files with the operator (an
act override, a reset, coverage tracing, the mutant reload), `ds2-status` says where a
run stands, and `ds2-tracker` covers the estate view and watching a long run.

Skills orchestrate; the CLI writes. Each skill may run only `ds2`, `uv run ds2` and
Read, plus one table of extras: `ds2-setup` and `ds2-sites` may edit `derive-spec.yaml`
(after showing the change), `ds2-legacy-check` may run the run's
`.derive-spec/parity/harness.py`, and `ds2-adapters` may edit the operator-owned files
under `.derive-spec/parity/adapters/` — never one `generated.json` lists. No skill reads,
prints or writes a database URL; those come from `DS2_PARITY_LEGACY_DB` /
`DS2_PARITY_MODERN_DB` in the shell that started the agent. The legacy check pipes the
harness into `ds2`, so put `ds2` on PATH (`uv tool install <this checkout>`).

`ds2 skills install` keeps a record of what it wrote (`<dir>/.derive-spec/skills.json`,
both agents' copies in one record): a later install replaces a copy that is still as ds2 wrote it, adds skills a newer ds2
ships, and keeps a copy you edited (`W_SKILLS_KEPT`, exit 1). Installing into a run
directory warns (`W_SKILLS_RUN_DIR`): skills belong in the workspace that holds the runs.
A test lints every shipped skill against the real CLI — commands, flags and finding
codes must exist, `--force`, `handoff export` and the harness need a confirmation
beside them, the text names no single agent (no "popup"), and the chain must be unbroken.

## Autonomy & failure behavior

There are no human gates. Failures degrade, never abort:

- a runner reply that fails schema validation gets up to 2 repair attempts,
  then the unit is recorded (failed module / unverified rule) and the run
  continues; every repair's schema errors are journaled on the result record
  (`repairs`), and PIPELINE_REPORT.md / `ds2 status` show, per call template,
  the calls, replays, repaired calls, cost and the most frequent error. Two
  extractor slips never cost a repair: a `source` holding several citations is
  split into `source` + `alsoCited`, and a below-High card with no `smeQuestion`
  gets one synthesized from the rule and its citation;
- budgets (`max_calls`, `max_cost_usd`, shard cap) stop work early and record
  the remainder as coverage gaps in the report;
- SME judgment is never fabricated: below-High-confidence rules surface as
  **Open Questions** in each change's design.md and in PIPELINE_REPORT.md;
- instruction-shaped content found in the source is reported (never followed)
  and listed in the report;
- an openspec gate failure gets up to 3 feedback repairs, then the change is
  recorded gate-failed;
- a runner that cannot reach its model (rate limit, outage, missing credits,
  timeouts — every attempt silent) or cannot start is **not** a failed unit:
  nothing is journaled for the call, the run stops with `E_RUNNER_UNAVAILABLE`,
  `E_RUNNER_TIMEOUT` or `E_RUNNER_FAILED` (exit 2, state saved) and
  `ds2 resume <output>` re-runs exactly that call once the runner is healthy
  (see [Runners](#runners)).

Resume is exact: every runner call is journaled by a deterministic hash, so
`ds2 resume` replays completed calls without re-spending them. A run records the
settings its calls depend on — the runner and model (both in the hash), the target
stack and architecture, and the `--pattern` slice — and a resume keeps each one unless
it is asked for: a flag, or a value the config file itself sets. An asked-for value
that differs replaces the recorded one with `W_CONFIG_CHANGED`, and calls made under it
are paid again. Switching `-r` without `-m` drops the recorded model (it named the old
runner's model), so the new runner uses its own default, and both changes are warned.
A target stack or architecture given on resume applies to the changes not drafted yet;
drafted changes keep their drafts. A run recorded before the pattern was recorded
resumes over the whole estate, as before. The `next` command `ds2 status` prints
always carries `--resume`, so it runs as printed. PIPELINE_REPORT.md lists the findings
every stage invocation recorded in `state.json` and the run's runner-call total,
whether written at the end of a run or re-rendered by `ds2 report` or a resume; it
calls the run clean only when no invocation recorded a finding. A gate-failed change
is reported as `E_GATE_FAILED`.

## Tracking coverage across runs (the tracker)

The run report answers "what did this run produce"; the tracker answers "what
of the whole legacy estate is mined, confirmed, and spec'd" — across runs, with
zero runner calls (fully deterministic):

```bash
uv run ds2 tracker init /path/to/legacy-repo   # seeds derived-specs/tracker/tracker.toml
uv run ds2 tracker build                       # STATUS.md, features/<feature>.md, data/tracker.json
uv run ds2 tracker health                      # staleness lint (exits 1 on any warning)
uv run ds2 tracker watch --until-done          # live: rebuild on change while runs are in flight
```

The home (default `derived-specs/tracker/`) discovers runs as sibling
directories — a new slice needs no registration. Every source file the sharder
would mine gets a ladder rung: `discovered → mined → sighted → confirmed →
grouped → proposed → verified` (`sighted`: a candidate rule awaiting its
referee cites it; `verified`: every confirming rule in a gate-passed change has
a current `same`/`meets`/`expected_diff` parity verdict — one that witnessed the
scenario as it stands; a `failed` verdict never advances a file and is listed on
the feature page). A handed-off run climbs on its target's reconciled keys
instead (see [Reconciling the target](#reconciling-the-target-with-its-run)). Items name rules by run
(`run-a:RULE-001`), so sibling runs of one estate never merge their ids. `tracker.toml` is the only
hand-edited file: feature slices (selection globs), exclusions with reasons,
per-feature sign-offs, and retired runs — a `[[retired]]` entry (`run`, `reason`)
takes a run off the ladder, for example one a re-derivation replaced; it stays
listed as retired, and `W_TRACKER_STALE_RETIRED` flags an entry naming no run.
All other files are generated with do-not-edit banners.

**Evidence and sites beside the ladder.** STATUS.md's feature table carries two more
columns after Parity. **Witnessed** is the feature's rules whose current legacy
evidence `holds` over its rules with an act; **Sites** is its open decision sites over
its sites (the newest included run's inventory, cited by any included run's confirmed
rules, dismissed by any run's selectors). A feature with no acts, or a home with no
inventory, shows `-`. They are columns, not rungs: evidence is optional and
independent of grouping and proposing, so the seven rungs keep their meaning. Feature
pages list the rules flagged by legacy evidence (`contradicts`, `broken`, `missed`,
`survived`) and the open sites of the feature's files; stale evidence is never joined;
an unreadable evidence store or inventory skips those columns only
(`W_TRACKER_RUN_SKIPPED`). `ds2 tracker watch` rebuilds when a run's acts, evidence,
inventory or site dispositions change.

**Watching extraction live.** The extract stage checkpoints its catalog after
every barrier — `analysis/rules_result.json` with `partial: true`, no rule ids,
the candidates still awaiting a referee, and a `progress` block (phase, round,
shards, counts, mined files, calls, cost, updated-at). `ds2 tracker watch`
polls the run files (default every 5 s), rebuilds the views only when something
changed, and prints one delta line per rebuild (`Alpha: +3 confirmed; live:
p0-panel [running/pending/pending]`). STATUS.md's live-runs section shows each
run's phase, counts, cost, last checkpoint, and newest journaled call;
`W_TRACKER_RUN_STALLED` flags an unfinished run that has written nothing for
`--stall-minutes` (default 15) — a warning, never a gate. Run it beside the
pipeline:

```bash
uv run ds2 run /path/to/legacy-repo --runner claude &
uv run ds2 tracker watch --until-done        # exits after the rebuild that sees propose done
```

Rule ids exist only once extraction completes, so `ds2 group`, `ds2 packet
build`, `ds2 packet set`, `ds2 parity prepare`, and `ds2 handoff export` refuse a
partial catalog with `E_EXTRACT_PARTIAL`; `ds2 status` and `ds2 report` show its
phase and counts.

## Steering a run with dispositions (optional)

The pipeline is autonomous and treats every rule as `keep`. When a product call
matters — suspected defects, below-High-confidence rules, P0s the panel left
unjudged, rules the legacy check contradicts (`ds2 acts`) — the packet loop records a
person's answer and the outputs follow it:

```bash
uv run ds2 packet build derived-specs/<system>   # writes DISPOSITION_PACKET.md (--group <slug> for one)
# answer it in markdown: tick one box per rule; change/skip need a note
uv run ds2 packet ingest --stdin < derived-specs/<system>/DISPOSITION_PACKET.md <run-dir>
uv run ds2 packet status <run-dir>               # calls needed / decided / open (carried rules count)
uv run ds2 packet items <run-dir> --json         # the same items as data, with their legacy evidence (writes nothing)
uv run ds2 packet set <run|target> <key> <keep|change|skip|not-sure> --note "<why>"   # one answer
```

`skip` (with its recorded reason) leaves the change's requirements and lands in
the proposal's out-of-scope; `change` seeds a design.md decision without
rewriting the requirement; `not-sure` becomes a spec-affecting Open Question.
Unanswered rules stay keep-by-default and `W_PACKET_OPEN` records what nobody
decided — never a gate. Zero runner calls; the answers are yours, recorded word
for word in `<run>/.derive-spec/dispositions.json` (append-only, latest wins).

Answers recorded after propose don't reach drafts that already exist. Re-draft one
change with them — unchanged calls replay free from the journal; only the calls whose
prompts now carry the new answers cost tokens (a handed-off run is refused):

```bash
uv run ds2 propose derived-specs/<system> --only <slug> --redraft
```

A redraft reopens the propose stage until that change is recorded again, so a
redraft stopped partway (a runner outage) is finished by `ds2 resume <run-dir>`.

A run proposed before ds2 wrote `**Legacy**:` lines gets them the same way, one change
at a time, with no runner call at all — as long as the installed openspec gives the
same instructions it gave when the run drafted (their text is in every drafting
prompt) and no disposition was recorded since. Otherwise the calls whose prompts
changed are paid again, as for any redraft. A handed-off run is refused; add lines to
its target's specs by hand if you want them (`handoff check` does not count them as an
edit).

### Carrying answers to a re-derived run

A new run of the same legacy code starts with no answers, and its rule ids can't
be matched to the old run's: `RULE-NNN` is only a position, and a second
extraction never reuses a rule's name. Citations do repeat, so carry matches by
them — two rules match when they cite the same file and their line ranges overlap
by at least half of the lines they span together:

```bash
uv run ds2 packet build derived-specs/<system>-v2 --carry-from derived-specs/<system>
```

| Option | Meaning |
|---|---|
| `--carry-from <run>` | a prior, complete run of the same code; refused (`E_CARRY_SOURCE_CHANGED`) when the source fingerprints differ |
| `--group <slug>` | scope the packet to one group (the carry still covers the run) |
| `--json` | the packet path and carry counts: items, agreed, conflicting, flagged, unmatched |

Run it after `group` and before `propose`, as with any packet. Each carried rule is
its own packet item, even when clean: it names every prior rule matched to it, with
that rule's reading and answer, beside the new reading. A box is pre-ticked only
when the carried answers agree (and the note pre-filled only when there's exactly
one); conflicts stay open. A prior run that was handed off adds flags: rules its
operator refuted or corrected in the target, and hand-added rules this run found
again. Nothing counts until you ingest the packet; an ingested answer records the
prior rules it was carried from. Answers that find no rule are reported
(`W_CARRY_UNMATCHED`, naming the nearest rule), and a carry into a run already
proposed names each group's `--redraft` command (`W_CARRY_AFTER_PROPOSE`). Parity
verdicts are not carried: they witnessed the old port's code. The match table
lives in `<run>/.derive-spec/carry.json`, so later packet builds reuse it without
the flag.

## What extraction has not accounted for (the site inventory)

A catalog says which rules were found, not what was missed. `ds2 sites build` lists
every place in the mined code where behavior is decided, with zero runner calls, and
joins the list to the catalog's citations. What is left over is the list to read.

```bash
uv run ds2 sites build derived-specs/<system>      # writes analysis/sites.json
uv run ds2 sites status derived-specs/<system>     # cited / not-a-rule / open, per file
uv run ds2 sites set derived-specs/<system> conduit/commands.py not-a-rule --note "CLI plumbing"
```

**What counts as a site.** `branch`, `raise`, `route`, and `write`:

| Files | Finder | Sites found |
|---|---|---|
| Python that parses | `ast` (exact) | `branch`: `if`, `elif`, `while`, conditional expressions, `match` cases, `assert` · `raise` · `route`: a decorator named `route`/`get`/`post`/`put`/`patch`/`delete` whose first argument is a string |
| Java, C#, Go, JavaScript, TypeScript (and TSX), Ruby — and C, C++, Kotlin once their grammar is installed | `tree-sitter` (exact) | `branch`: conditionals, loop conditions (not for-each), `switch`/`case`/`when` arms, conditional expressions, `catch`/`rescue` · `raise`: `throw`, Ruby `raise`/`fail`, Go `panic`, C `abort`/`exit` · `route`: the table below (not for C, C++, Kotlin) |
| COBOL; Java, C#, JS/TS or Go when their grammar cannot be used; Python that does not parse (Python 2) | `pattern` (line patterns: an approximation) | `branch` and `raise` keywords at the start of a line, comment lines skipped |
| any file a `sites.patterns` entry covers | `config` | whatever kind the entry names |

Short-circuit `&&`/`||` are never sites. Go's `errors.New`/`fmt.Errorf` are not raises
under the parser: the `if err != nil` beside them is the decision.

**Routes.** Matched by shape in the syntax tree. Annotations, attributes and
decorators match by name alone; calls match by the last part of the callee's name and
need a *path-shaped* first argument — a string starting with `/`, or with an HTTP
method, a space and `/` (Go 1.22's `"GET /orders/{id}"`):

| Language | Route when |
|---|---|
| Java | `@GetMapping` `@PostMapping` `@PutMapping` `@DeleteMapping` `@PatchMapping` `@RequestMapping` (Spring), `@Path` (JAX-RS) |
| C# | `[HttpGet]` `[HttpPost]` `[HttpPut]` `[HttpDelete]` `[HttpPatch]` `[Route]`; `app.MapGet/MapPost/MapPut/MapDelete/MapPatch("/…")` |
| JavaScript, TypeScript | `x.get/post/put/patch/delete/all/route("/…")` (Express, Koa, Fastify); `@Get` `@Post` `@Put` `@Patch` `@Delete` (NestJS) |
| Ruby | `get/post/put/patch/delete/match "/…"` with no receiver (Sinatra); `resources`, `resource`, `root`. In a Rails routes file (`config/routes.rb`, `config/routes/**/*.rb`) the verbs need no `/`: `get "about", to: "pages#about"` and `post :cancel` are routes |
| Go | `x.HandleFunc/Handle` (net/http, mux), `x.GET/POST/PUT/PATCH/DELETE` (gin, echo), `x.Get/Post/Put/Patch/Delete` (chi, fiber), each with `"/…"` |

A site is a line: `resources :orders` is one site. `cache.get("user:42")` is no route;
a false positive such as `cache.get("/tmp/x")` is dismissed like any other site.
Frameworks outside the table (Struts, JSF, Grape, Django `path()`) take a
`sites.patterns` entry of `kind: route`. ds2 detects no writes: a write depends on what
the receiver is, so `write` sites exist only where the project declares them:

```yaml
sites:
  patterns:
    - kind: write
      glob: "**/*.py"
      regex: 'db\.session\.(add|delete)\('
```

A commented-out branch or a condition inside a string is not a site in a parsed file.
A mined file no finder can read is counted under `uninventoried` and warned once
(`W_SITES_UNINVENTORIED`); a config pattern covering it brings it in. Every site
carries its finder, so the totals say how much of the inventory is exact.

**Grammars.** The six core grammars ship with ds2, so every install parses Java, C#,
Go, JavaScript, TypeScript and Ruby. C, C++ and Kotlin are on demand: ds2 knows their
node types but their grammar packages are not dependencies.

```bash
uv run ds2 sites parsers derived-specs/<system>          # each mined language: finder, grammar, installed?
uv run ds2 sites parsers install derived-specs/<system>  # the missing pinned grammars, into ds2's interpreter
```

`parsers` writes nothing and warns `W_SITES_PARSER_MISSING` (exit 1) while an on-demand
language the run mined has no grammar. `parsers install` installs only those pinned
packages, with `uv pip install --python <ds2's interpreter> --no-deps` (or that
interpreter's pip when `uv` is not on PATH): nothing else is installed, upgraded or
removed. Its payload names the `interpreter` — a checkout's `.venv` (`uv run ds2`) and
a `uv tool install` (`ds2`) are separate environments, so install with the one you
build with. A later `uv sync` or `uv tool upgrade` drops an on-demand grammar; the next
build warns and the install puts it back. A failed install
(`W_SITES_PARSER_INSTALL_FAILED`, e.g. no network) or a grammar that will not load
(`W_SITES_PARSER_UNUSABLE`) never stops a build: that language falls back to line
patterns, or to no finder.

A parse can hold regions the grammar could not read. The tree is kept and
`W_SITES_PARSE_PARTIAL` names the file and line ranges; when more than half a file is
unreadable it is treated as not parsing (line patterns if the language has them, else
`uninventoried`). `sites.json` records each language's finder and grammar version
(`parsers`); a rebuild whose record differs — after an upgrade, an install, or a lost
grammar — warns `W_SITES_FINDER_CHANGED` with old and new, so moved counts have a
reason.

The build covers the files the run mined (a `--pattern` slice inventories its slice).
It refuses a partial catalog (`E_EXTRACT_PARTIAL`) and a legacy tree whose fingerprint
no longer matches the run's (`E_SITES_SOURCE_CHANGED`), because the line numbers must
be the ones the citations use. The same source gives the same file apart from its
timestamp.

**Every site is in one of three classes.**

| Class | When |
|---|---|
| `cited` | its line lies in the citation, or another sighting, of a confirmed rule. Refuted and pending candidates cite nothing |
| `not-a-rule` | a recorded selector covers it |
| `open` | neither |

`ds2 sites set <run> <selector> not-a-rule --note <why>` dismisses sites that are not
business rules. A selector is a site id (`conduit/user/views.py:42:branch`), a file,
or `file:first-last`; the note is required. `ds2 sites set <run> <selector> open`
withdraws it. Records append to `.derive-spec/site-dispositions.json`, the newest
covering a site decides, and selectors are re-applied to every rebuilt inventory. One
that covers no site is reported (`W_SITES_STALE_SELECTOR`), never deleted.

`ds2 sites status [--file <glob>] [--all]` reports totals by kind and class, the files
with open sites (most open first), and the open sites with their source line (the
first 50 unless `--all`). It warns `W_SITES_OPEN` and exits 1 while any site is open,
and exits 0 once none is (a stale selector or an uninventoried file still warns).
A cited range that is wider than its rule marks unrelated branches cited; the coverage
and mutation guards below are the check on that. The inventory shows where to look. It
does not find rules, and open sites are not fed back into extraction.

Site text is legacy source: it is shown by these commands, the report and the tracker,
and never placed in a runner prompt.

Once a run has an inventory, `PIPELINE_REPORT.md` gains a `## Decision sites` section
(the totals and the five files with the most open sites) and `ds2 status` a `sites`
block. Once it has an acts store, the report gains `## Legacy evidence` (acts and
current results by word, and one line per flagged rule) and `ds2 status` an `acts`
block. A run with neither renders exactly as before.

## Drafted acts and legacy evidence (optional, after extract)

The parity harness compares the legacy system with the port. It never asks whether
legacy does what a rule says, or whether the action it ran reached the code the rule
cites. Both questions need the same input: the rule's **act**, the requests that make
the system show the behavior. `ds2 acts draft` has the runner draft that act as data,
once, for every confirmed rule. It is a command of its own: `ds2 run`, `extract`,
`group`, `propose` and `resume` never draft acts, and a run without acts behaves as
it always has.

```bash
uv run ds2 acts draft derived-specs/<system>    # one read-only call per 6 rules, journaled
```

It needs a completed extraction (`E_EXTRACT_PARTIAL` otherwise), uses the run's
recorded runner and model unless `-r`/`-m` is given, and records its invocation like a
stage command. Repeating it over an unchanged catalog replays the journal and spends
nothing. When the runner goes away it exits 2, keeps the acts already answered, and
the same command finishes the rest.

An act is data, never code:

```json
{"key": "RULE-018",
 "steps": [
  {"id": "owner", "method": "POST", "path": "/api/users",
   "json": {"user": {"username": "r018", "email": "r018@parity.local", "password": "Parity-Passw0rd!"}},
   "capture": {"token": "body.user.token"}},
  {"id": "by_email", "method": "POST", "path": "/api/users",
   "json": {"user": {"username": "r018b", "email": "r018@parity.local", "password": "x"}},
   "compare": true}],
 "expect": [{"at": "by_email.status", "op": "equals", "value": 422}],
 "mutation": {"file": "conduit/user/views.py", "line": 42, "before": "is not None", "after": "is None"}}
```

- **steps** (1–12): `id`, `method`, `path`, optional `json` or `body`, `headers`,
  `capture`, and `compare: true` on the responses the rule is about. A capture takes
  `status`, `body.<dotted path>` or `headers.<name>` from the step's response; a later
  step uses it as `{{name}}` in its path, a header, or any string in its JSON body.
- **expect** (up to 8): the rule's THEN as checks over the act's own outcome —
  `<step>.status`, `<step>.body.<path>`, `<step>.headers.<name>` or `state.<path>`,
  with `equals`, `in`, `exists`, `absent` or `contains`.
- **params** and **cases** (up to 6): values the steps use as `{{name}}`, and drafted
  input cases at the boundaries of the rule's conditions and for the card's edge
  cases, each with its own `expect`. A JSON value that is exactly `"{{name}}"` takes
  the parameter's JSON type. Cases are drafted and fixed, never randomly generated.
- **mutation**: one exact text replacement on one cited line that reverses the rule's
  condition, or `noMutationReason` when the lines hold no condition.
- **hand**: a one-line reason when the behavior cannot be triggered by HTTP alone (a
  forged token, a direct database row). The entry then has no steps and the rule keeps
  a hand-written act (`W_ACT_HAND`).

ds2 checks every drafted value before it stores anything, one act at a time:

| Check | When it fails |
|---|---|
| every `path` starts with `/`, not `//`, and holds no scheme, host, backslash or control character; the stored act is at most 16 KB | the act is not stored: `W_ACT_REJECTED` |
| the mutation's file is inside the legacy root, its line is in the rule's citation or another sighting, `before` occurs exactly once on that line, `after` differs | the mutation is dropped, the act kept: `W_ACT_MUTANT_DROPPED` |
| every `{{name}}` in a step's path, headers or body is a declared parameter or was captured by an EARLIER step | the act is not stored: `W_ACT_REJECTED` (names the step and the name) |
| no expected value, in the act or a case, contains `{{` (expected values are compared as written) | the act is not stored: `W_ACT_REJECTED` |
| the reply holds an act for the rule (and the call returned a valid reply within budget) | no entry: `W_ACT_MISSING` |

The command writes `analysis/acts.json` (the run's store, regenerated whole from the
journal on every draft, so a hand edit of it does not survive), the run-level check
set `analysis/legacy-check/parity/{scenarios.json, acts.json, seed.sql}` (every
confirmed rule, shaped like a change's parity directory, so the checks below run
before any change exists), and the `http` harness set under `.derive-spec/parity/`.
Drafted acts are HTTP acts: a workspace that declares `parity.interface: state` keeps
its harness set (`W_ACTS_IGNORED`). `acts.batch_size` (default 6, 1–16) sets the rules
per call. Because the store is rebuilt from the journal, a check added in a later ds2
reaches an existing run on its next `ds2 acts draft` without spending an act call.

The command also makes one more read-only call that names the database tables the
application writes, for the reset below. A name is kept only when it is a plain
identifier (one optional schema prefix) and occurs as a whole word in a mined file;
anything else is dropped (`W_RESET_TABLE_DROPPED`). The list goes to
`analysis/reset.json`; when nothing survives, `W_RESET_MISSING`.

### Checking rules against legacy alone

Legacy is always runnable, so a drafted act can run before a port exists. The
generated harness has a legacy-only mode; the run-level check set makes it usable
straight after `ds2 acts draft`:

```bash
uv run ds2 acts draft derived-specs/<system> --legacy-database conduit_legacy   # PostgreSQL: generates align.py
cd derived-specs/<system>
export DS2_PARITY_LEGACY_URL=http://localhost:5000      # no modernized URL is needed
export DS2_PARITY_LEGACY_DB=postgresql://user:password@localhost:5432/conduit_legacy
python .derive-spec/parity/harness.py analysis/legacy-check --legacy-only > evidence.json
```

**The two adapters it needs.** `read_db.py` is optional here: when no act being run
expects anything under `state.*`, an absent or unfilled reader reads as an empty state
(an act that does read state still needs it, and the harness names that act; parity
mode always needs it). `align.py` resets the database before every run of an act, and
without a reset cases and reruns break: in the first real run, 10 of 53 rules came back
`broken` only because each case re-registered a user the default run had created.

**The generated reset (PostgreSQL).** Declare the database a reset may touch,
`--legacy-database <name>` (and `--modern-database <name>` for parity mode) on
`ds2 acts draft` or `ds2 parity prepare`, or `parity.legacyDatabase` /
`parity.modernDatabase` in the workspace's `openspec/config.yaml`. With drafted tables
and a declaration, ds2 writes `.derive-spec/parity/adapters/align.py`, which before
every run:

1. reads the connection URL from `DS2_PARITY_LEGACY_DB` / `DS2_PARITY_MODERN_DB` (ds2
   never writes a URL or a credential anywhere);
2. refuses, as a setup error, unless the URL's path names the declared database, and
   refuses a URL whose query sets `dbname`, `service` or `servicefile` (libpq would let
   those connect somewhere else);
3. runs `psql <url> -w -c "TRUNCATE TABLE … RESTART IDENTITY CASCADE"` over the drafted
   tables (needs `psql` on `PATH`; never prompts for a password; `PGCONNECT_TIMEOUT`
   defaults to 10 s, and a run that takes over 120 s fails);
4. applies the change's `seed.sql` only when it holds real statements and no unfilled
   `DS2-PARITY: fill` placeholder.

Its messages name variables and databases, never the URL or its credentials (psql's own
messages are redacted). The URL is still on psql's command line, so it is visible in the
local process list while psql runs. ds2 rewrites it only while
it is exactly what ds2 generated (recorded in `.derive-spec/parity/generated.json`);
edit it and ds2 keeps your copy. An untouched generated adapter does not count as an
edit of the harness set, so the harness still upgrades. With tables but no
legacy declaration, `W_RESET_UNDECLARED` and the stub stays (no warning when `align.py`
is your own); other engines keep a hand-written
`align.py`. A flag that contradicts the config is `E_CONFIG` before anything is
written. A run not yet proposed gets an `openspec/config.yaml` holding only the
`parity` block; propose keeps it. Handoff never carries a generated adapter: run
`ds2 parity prepare <target> --legacy-database <name>` to generate one for the target.

Per scenario the harness seeds legacy, performs the act (the default run, then every
case, seeding before each), reads the state, and checks each run's `expect` against
what legacy did:

| Result | Meaning |
|---|---|
| `holds` | every expectation passed |
| `contradicts` | legacy disagrees with the rule: the reason names the first failing expectation, what it asked and what was observed (`case <id>:` first when a case failed) |
| `unchecked` | the act has no expectation, or is hand-written, or no act could run for the key (a hand entry or a missing act with `act.py` not handling it: the reason says so and the run goes on) |
| `broken` | the act could not finish: a capture found no value (the reason names the step and the capture) |

The entry's result is the worst over the default run and the cases, and each case's
own result is listed. The expectations were drafted from the same reading as the rule,
so `holds` is weak evidence and `contradicts` is the signal: it is legacy disagreeing
with the card. Evidence goes to stdout as `{"evidence": [...]}`; a summary goes to
stderr. Exit `0` nothing contradicts, is broken or survived · `1` something did (every
entry is still printed) · `2` a setup error, nothing on stdout. `<dir>` may also be a
change directory (`openspec/changes/<change-id>`) once changes exist; `--scenario KEY`
and `--no-cases` narrow a run.

### The coverage guard: did the act reach the rule?

A drafted act can look right and never execute the code its rule cites; so can a
hand-written one. `--coverage` (which implies `--legacy-only`) asks a trace adapter
which legacy lines ran during each act:

```bash
python .derive-spec/parity/harness.py analysis/legacy-check --coverage > evidence.json
```

Fill in `.derive-spec/parity/adapters/trace.py`: `start(side, scenario)` begins
recording on the legacy system, and `stop(side, scenario)` returns
`{file: [line numbers]}` for the lines that ran in between, each path relative to the
legacy source root (the form citations use). How legacy records is yours. One way is
a line tracer the legacy process switches on and off through a test-only endpoint,
and an adapter that calls it:

<!-- trace-adapter-example -->
```python
import json
import os
import urllib.request

BASE = os.environ["DS2_PARITY_LEGACY_URL"]


def start(side, scenario):
    request = urllib.request.Request(BASE + "/__trace", data=b"", method="POST")
    urllib.request.urlopen(request).read()


def stop(side, scenario):
    return json.loads(urllib.request.urlopen(BASE + "/__trace").read())
```

The harness keeps only the files the scenario's citation and other sightings name,
takes the union over the default run and every case, and emits one `coverage` entry
per scenario. An unfilled trace adapter is a setup error (exit 2). On
`ds2 acts record`, ds2 resolves the rule's citation and stores `reached` when at least
one executed line lies in the cited range, else `missed`, with the count of cited
lines executed and the size of the range. Lines in the rule's other sightings are
counted in the reason and do not decide. `missed` is the unambiguous failure: the act
never got to the rule.

### The mutation guard: does the act notice the rule?

Coverage shows the act ran the cited lines. The mutation guard shows the act's
outcome depends on them. `--mutants` (which implies `--legacy-only`) takes each act's
one-line mutation, applies it to legacy, and runs the act again:

```bash
export DS2_PARITY_LEGACY_SRC=/path/to/a/COPY/of/legacy   # the source legacy is serving
python .derive-spec/parity/harness.py analysis/legacy-check --mutants > evidence.json
```

Per act that names a mutation, the harness runs the act on unmutated legacy, replaces
the named text on the named line of the file under `DS2_PARITY_LEGACY_SRC`, calls
`reload("legacy")` from `.derive-spec/parity/adapters/mutate.py`, seeds, and runs the
act again (the default run and every case):

| Result | Meaning |
|---|---|
| `killed` | the normalized outcome of the default run or of any case changed |
| `survived` | nothing changed: the act does not notice the rule's condition (`W_ACT_SURVIVED`) |
| `invalid` | the line no longer holds the text exactly once, the file is outside the source directory, the reload failed with the mutant applied, or legacy stopped answering under it. Counted, never warned as survived |

Fill in `mutate.py` with one function, `reload(side)`, that makes legacy serve its
current source and returns once it answers again: restart the process or container,
or wait for its auto-reloader. An act without a mutation gets no entry.

The harness changes one line of one file at a time, restores the original bytes
afterwards (also when the act or the reload raises), verifies the file's sha256, and
reloads legacy again. If it cannot restore the file it stops with exit 2 and names
it. Without `DS2_PARITY_LEGACY_SRC` naming an existing directory it exits 2 before
changing anything. It cannot know whether that directory is a copy, so point it at
one: a checkout legacy serves for this purpose, never a tree you cannot afford to
lose. One mutant means two legacy reloads, so `--mutants` is its own flag;
`--scenario KEY` runs one rule. A surviving mutant can be an equivalent one (the
mutation changed nothing observable), which is why the guard warns and does not gate.

The three flags combine: `--coverage --mutants` prints all three kinds in one run.

### Recording and reading evidence

ds2 records what the harness printed; it never runs the harness, starts legacy, or
edits legacy files.

```bash
uv run ds2 acts record --stdin derived-specs/<system> < evidence.json
uv run ds2 acts status derived-specs/<system>     # per rule: act, legacy, coverage, mutation
```

`acts record` validates every entry and appends the valid ones to
`.derive-spec/evidence.json` (append-only; the newest record per rule and kind wins).
An entry for a key the run does not have is `E_ACTS_UNKNOWN`; a kind outside
`legacy` / `coverage` / `mutation`, or a result outside that kind's words, is
`E_ACTS_VOCAB`. Either exits 2, and the other entries are still recorded. A store that
exists and cannot be read is refused with `E_CONFIG` and never written over.

Every entry carries the hash of the scenario and the hash of the act the harness ran
(empty for a hand-written act). **Evidence counts only while both still match.** A
re-drafted or edited act, or a rule whose Given/When/Then or citation changed, makes
its evidence stale: `W_EVIDENCE_STALE`, and the kind counts as missing until the
harness runs again.

`acts status` lists every rule with its act (`drafted`, `hand` or `none`) and its
current results, with totals, and warns:

| Warning | When |
|---|---|
| `W_LEGACY_CONTRADICTS` | the legacy outcome contradicts an expectation drafted from the rule's THEN |
| `W_ACT_BROKEN` | the act could not finish on legacy |
| `W_ACT_UNREACHED` | the act executed none of its rule's cited lines |
| `W_ACT_SURVIVED` | the act's outcome did not change under its rule's mutation |
| `W_EVIDENCE_STALE` | recorded evidence witnessed a scenario or act that has since changed |
| `W_EVIDENCE_MISSING` | rules with a drafted act lack a kind of current evidence (one warning, naming them) |

It exits 1 when it warns and 0 otherwise; a run with no acts and no evidence is clean.
Both commands accept a handed-off target and then work on the target's keys and the
target's `parity/acts.json`. Once a run has an acts store or an evidence store,
`ds2 parity status` adds an `evidence` block per change (its rules by act kind and by
current result) and reports the first five warnings for that change's rules. **Guards
warn; they do not gate:** `closed` and `missing` are computed as before. One thing
does react: a change with a rule whose current legacy evidence is `contradicts` is not
offered as `next`. Status names the following implementable change and lists the
skipped one under `held` with its keys. `broken`, `missed` and `survived` never hold a
change (they are about the act, and fixing the act is part of working the change), and
a stale contradiction holds nothing.

**In the port's apply loop.** The legacy-port schema's apply instruction, and the
guidance handoff writes into the target, tell the implementing agent to check a change
with drafted acts against legacy first: run the harness with `--legacy-only`, record it
with `ds2 acts record --stdin .`, read `ds2 acts status .`. On `contradicts` it stops
and does not implement to the rule; it corrects the acceptance entry and the
requirement to what legacy does, or records `ds2 packet set . <key> not-sure --note …`
when the difference might be intended. On `broken` or `missed` it corrects the act in
`parity/acts.json` (or acts by hand through `OVERRIDES`) and runs the check again.

Reasons quote what legacy answered, cut to 200 characters per value. They are stored
only in the run directory (the evidence store, and the report rendered from it) and
shown only by ds2's status and report output for that run. The tracker's views carry
result words only, and no evidence ever enters a runner prompt.

## Parity and implementation order (after propose)

Once a run's changes are gate-passed, `ds2 parity prepare` generates everything
the implementing project needs to witness behavior — deterministically, zero
runner calls:

```bash
uv run ds2 parity prepare derived-specs/<system>   # the harness + adapter seams,
                                                   # per-change parity/scenarios.json + seed.sql,
                                                   # tests/acceptance.md, openspec/INDEX.md
uv run ds2 parity prepare derived-specs/<system> --interface http   # compare responses too
# fill in the adapters, implement against the acceptance checklists, then run the harness:
export DS2_PARITY_LEGACY_URL=http://localhost:5000 DS2_PARITY_MODERN_URL=http://localhost:8080
python .derive-spec/parity/harness.py openspec/changes/<change-id> > verdicts.json
uv run ds2 parity record --stdin derived-specs/<system> < verdicts.json
uv run ds2 parity status derived-specs/<system>     # verdicts + ledger rows per change, closed, next implementable
```

**Two kinds of evidence close a change.** The harness is the black-box check across
both systems. The **test-plan ledger**, `tests/test-plan.md`, is the target's own
tests: `parity prepare` writes one row per `#### Scenario:` of every keyed requirement
(Key, Requirement, Scenario generated; Test file, Test name, State, Proof yours), and a
later prepare keeps every cell you filled, appends new scenarios `red`, and keeps a
filled row whose scenario vanished as orphaned (`W_TESTPLAN_ORPHAN`). A row counts only
as `green` — or `n/a` for a scenario proven by a mechanical check — **with** a Proof
naming the command that passed; ds2 never runs it. `parity status` reports per change
`tests` (rows, proven, red, unproven, orphaned, keys without rows, open) and `closed`,
true only with no missing or stale verdict and no open row; open rows warn
`W_TESTPLAN_OPEN` (exit 1), and a ledger that cannot be read as a table is `E_TESTPLAN`
(exit 2, the file is never rewritten). The ledger is an artifact of the `legacy-port`
schema that apply waits for, so a port change cannot be implemented without one.

**What is compared.** By default (`--interface state`) the harness compares both
systems' database state. `--interface http` also compares the responses each
action returns; a rule that rejects a request changes no rows, so only a response
can witness it. The declaration is recorded once as `parity.interface` in the
workspace's `openspec/config.yaml` (with the two URL variable names for `http`).
Later prepares read it; a flag that contradicts it is refused (`E_CONFIG`, exit 2,
nothing written). With no declaration nothing is recorded, so the choice stays
open. A handed-off target that declares nothing uses its run's declaration.

**The loop.** For each scenario the harness puts both systems at the change's
seed, performs the action on the legacy system and then on the modernized one,
reads both states, normalizes, and compares, so no scenario inherits another's
changes. The harness is generated and never edited. The seams in
`.derive-spec/parity/adapters/` are yours:

| File | What you write |
|---|---|
| `act.py` | `perform(client, side, scenario) -> list`: the action. Under `http`, return every response the rule is about; an empty list is a setup error |
| `align.py` | `align(side, seed_sql)`: put one system at the seed (clear the objects, apply `parity/seed.sql`, reset id sequences) |
| `read_db.py` | `read(side, seed_sql) -> {object: [row, ...]}`: at least the seeded objects, rows as dicts keyed by column |
| `checks.py` | `CHECKS = {key: fn(legacy, modern) -> (ok, reason)}`: per-rule checks |
| `deliberate.py` | `DIFFS = {key: fn(legacy, modern) -> (ok, note)}`: deliberate differences |
| `normalize.py` | `VOLATILE_KEYS = {...}`: extra keys whose values change from run to run |

`side` is `legacy` or `modernized`. `legacy` and `modern` are each system's raw
outcome, `{"responses": [...], "state": {...}}`. Under `http`, `client` is bound
to that system: `client.call(method, path, json=None, body=None, headers=None)`
returns `(status, body)` (the body parsed when it is JSON; a redirect is never
followed, so a 3xx returns `(status, {"location": <Location>})`), `client.last_headers`
holds the last answer's headers, and each system's cookies are cleared before
every scenario. Under `state`, `client` is `None` and the return value is
ignored. The harness needs Python 3 and nothing else; reaching the databases is
the adapters' job. A helper module beside them in `adapters/` can be imported.

**A difference needs a reason.** Each scenario's verdict, in order:

1. a `DIFFS` entry: `expected_diff` when it confirms each system shows its own
   declared behavior, else `failed`. `parity record` still requires a recorded
   `change` disposition for an `expected_diff`;
2. a `CHECKS` entry that rejects: `failed`, even when the outcomes match;
3. outcomes equal after normalization: `same`. Responses must also match in JSON
   type (`true`, `1` and `1.0` differ); state compares as `read_db` returns it;
4. a difference the rule's check accepts: `meets`;
5. any other difference: `failed`, naming the first one, state before responses
   (for example `responses[0].status: legacy 403, modernized 200`).

Before comparing, values under `created_at`, `updated_at`, `createdAt` or
`updatedAt` (any case) become `<ts>`, bcrypt hashes keep only their cost
(`$2b$<cost 12>$<bcrypt>`), JWT-shaped strings become `<jwt>`, and values under a
`VOLATILE_KEYS` key become `<volatile>`. Checks see the raw values, so a check can
fail what normalization made equal.

**Running it.** `python .derive-spec/parity/harness.py <change-dir> [--scenario KEY]
[--run-id ID]` prints `{"verdicts": [...]}` on stdout, each verdict carrying its
change id, the hash of the scenario it ran, and a `reason`, plus a one-line
summary per key on stderr. It exits `0` when no verdict failed and `1` when one
did. It exits `2` on a setup error (an unfilled seam, a missing, malformed or unreachable
base URL, one that does not answer HTTP, an unreadable scenario or seed file, an
adapter that raised), and then prints nothing on stdout. `parity record` rejects
malformed or unknown verdicts (exit 2) and warns when a verdict's scenario has
changed since (exit 1). A `.derive-spec/parity.json` it cannot read is never
written over: `parity record` refuses it and `parity status` reports it (`E_CONFIG`, exit 2).

**Upgrades.** Prepare replaces the harness and the stub adapters only while every
one of them is still a text ds2 shipped. Once you fill in an adapter, the whole
set is kept. If a newer harness exists and is not installed, prepare warns
`W_PARITY_HARNESS_KEPT` naming the edited files: move the set aside, prepare
again, and port your adapters to the new seams. Filled adapters under the current
harness raise no warning. `ds2 parity prepare` exits `1` on any warning and `2`
on an error.

The bootstrap change leads the INDEX by construction; authored edges may be added
in an optional `analysis/depends.json` (`{"slug": ["other-slug"]}`); any other
shape is `E_CONFIG` and nothing is written. Edges are kept to every proposed change,
gate-failed ones included: each acceptance checklist names its dependencies as
`gate-passed` or `pending` and points at `openspec/INDEX.md`. Execution
stays with the project's runtime: ds2 generates, records, and reports, and never
runs the harness or touches a database.

## Handing off to the target repo

After `parity prepare`, one command turns the run into a configured openspec
workspace in the modern repo — zero runner calls, nothing you edit there is ever
overwritten:

```bash
uv run ds2 handoff export derived-specs/<system> --into ../modern-repo   # --tools <ids>, --json
```

| Option | Meaning |
|---|---|
| `<run>` | the finished, parity-prepared run output directory |
| `--into <target>` | an existing directory (the target repo; handoff never creates it) |
| `--tools <ids>` | openspec `init --tools` ids; default from the run's runner (`claude`, `codex`, `gemini`, `github-copilot`; `none` for a custom runner) |
| `--json` | machine-readable payload: target, run id, exported / adopted / kept / unexported change ids, written files, findings |

It runs `openspec init` once (profile pinned to `core`), adds the port context and
apply/archive guidance to `openspec/config.yaml` where absent, installs the
bundled `legacy-port` schema, copies every gate-passed change (pinned to
`legacy-port`, its `tests/acceptance.md` re-stamped as editable legacy evidence),
exports `openspec/INDEX.md`, `openspec/target-architecture.md`, and the parity
harness set (an untouched set in the target is upgraded), and writes a gitignored `.derive-spec/run.json` pointing back at the run.
A derived change already in the target that the run never recorded — a port copied
in by hand — is **adopted**: only its `.openspec.yaml` schema line is rewritten to
`legacy-port` (and a leading `parity prepare` banner in its `tests/acceptance.md`
re-stamped as the export banner), and the run records it so reconciliation covers it.
From the target, `ds2 parity status .` and `ds2 parity record --stdin .` act on the
linked run. Exported changes are frozen in the run: re-running handoff exports only
new change ids, and `--force` on a handed-off run is refused (`E_HANDOFF_FROZEN`).
Needs openspec 1.15.0 or newer. Exit codes: `0` clean, `1` the target's openspec
gate failed (files kept), `2` refused (nothing written).

### The legacy-port schema

`legacy-port` is the openspec workflow schema port changes use. It ships with ds2
in `src/derive_spec_v2/handoff/schemas/legacy-port/` (`schema.yaml` and
`templates/`) and is forked from openspec 1.15.0's `spec-driven` schema (MIT; see
NOTICE). Handoff installs it at `<target>/openspec/schemas/legacy-port/` and pins
each exported change to it in `.openspec.yaml`. Propose still drafts under
`spec-driven` in the run; only the exported copies are re-pinned. The target
config's default stays `schema: spec-driven`, so target-only work (CI,
observability, a provider swap) stays on it; opt a hand-written port change in
with `openspec new change <name> --schema legacy-port`.

Compared with `spec-driven`, it adds:

- a `parity` artifact, `tests/acceptance.md`: one entry per behavior, headed
  `## <KEY> — <name>`, with `Given:`, `When:`, `Then:`, `Edge cases:` and
  `Citation:` lines, plus optional `Anchor:` (the enclosing function, method or
  class) and `Also cited:` (further ranges) lines. The citation is a
  `path:start-end` range relative to the legacy source root (`legacyRoot` in
  `.derive-spec/run.json`; `legacyCommit` there is the repo's commit at run start,
  so a range still resolves after the legacy code moves);
- a `test-plan` artifact, `tests/test-plan.md`, required before apply: the
  test-first ledger described under [Parity](#parity-and-implementation-order-after-propose);
- a `verify` artifact, `tests/verify.md`, written after apply: the harness run and
  its recording, this change's `ds2 parity status . --json` entry, the full test
  suite's command and result, and one `DECISION: PASS` or `DECISION: FAIL` line
  (PASS needs `closed: true` and a recorded passing suite run);
- port rules in the `specs` instruction and the `spec.md` template: every
  requirement name ends with its evidence key, `(RULE-NNN)` or `(<change-id>/hN)`,
  and each key has one acceptance entry. The entry is the evidence (what legacy
  does); the requirement is the contract (what the new system SHALL do);
- the `**Legacy**:` line in the `specs` instruction and the `spec.md` template: one
  per key, before the first scenario, repeating the acceptance entry's citation,
  anchor and other ranges; evidence, not requirement text, and the one place the
  legacy function name may appear in a spec; a citation fix updates the entry and
  the line together;
- a `proposal` instruction that explains the keys and sends work with no legacy
  counterpart to `spec-driven`;
- an apply step that requires `parity` and `test-plan` as well as `tasks` and
  closes on tests and parity, not on ticked tasks — per key: read the cited legacy
  range (and anchor), write the ledger row's test and see it fail, implement, see
  it pass and record `green` with the command, fill in the parity adapters (never
  the harness), set the two URL variables under the `http` interface, run
  `python .derive-spec/parity/harness.py openspec/changes/<change-id>` (exit 2 is a
  setup error with nothing to record; a failed verdict names its citation), pipe
  the output to `ds2 parity record --stdin .`, and finish when `ds2 parity status .`
  reports `closed: true`.

The `proposal.md`, `design.md` and `tasks.md` templates are `spec-driven`'s,
unchanged (checked against openspec 1.16.1; the schema is `version: 2` and carries
1.16.1's one added specs rule, that every scenario has a WHEN/GIVEN and a THEN step).
openspec's `operations` config accepts only `apply` and `archive`, which is why
verification is an artifact.

| Artifact | Output | Requires | Template |
|---|---|---|---|
| `proposal` | `proposal.md` | — | `proposal.md` |
| `specs` | `specs/**/*.md` | `proposal` | `spec.md` |
| `design` | `design.md` | `proposal` | `design.md` |
| `parity` | `tests/acceptance.md` | `specs` | `acceptance.md` |
| `test-plan` | `tests/test-plan.md` | `specs`, `parity` | `test-plan.md` |
| `tasks` | `tasks.md` | `specs`, `design` | `tasks.md` |
| `verify` | `tests/verify.md` | `tasks`, `test-plan` | `verify.md` |
| apply | tracks `tasks.md` | `tasks`, `parity`, `test-plan` | — |

**Where each part comes from.** A change's rules are its group's `ruleIds` in
`analysis/GROUPINGS.json`, minus rules answered `skip` before propose. A rule
card is that rule's entry under `confirmed` in `analysis/rules_result.json`.
Propose drafts the four `spec-driven` artifacts through the runner. Each prompt
embeds openspec's `spec-driven` instruction and template for the artifact, the
fenced rule cards (`ruleId`, `name`, `category`, `priority`, `source`,
`given`/`when`/`then`, `parameters`, `edgeCases`, `suspectedDefect`,
`confidence`, `smeQuestion`), the group's `name` and `rationale` (fenced too,
since the grouping reply wrote them), the workspace's "Project context" and
"Artifact rules" (see [Configuration](#configuration-derive-specyaml-optional)),
the recorded answers that apply (proposal and design), and the artifacts it
depends on as already written. A gate-repair prompt repeats all of it and adds
the gate's issues, fenced. For the bootstrap change, the
proposal, design and tasks prompts also carry `--target-stack` and
`--target-architecture` (binding). Without them, those prompts say to stay
target-agnostic and leave the stack choice as an open question in `design.md`.
`parity prepare` and `handoff export` write everything else, with no runner call.
Change files are relative to `openspec/changes/<change-id>/`; the rest are
relative to the target root.

| File | Written by | Built from |
|---|---|---|
| `.openspec.yaml` | `openspec new change`, during propose | `schema: spec-driven` and `created` |
| `proposal.md` | propose | the group's `name`, `rationale` and `capability`; the rule cards; rules answered `skip` in `.derive-spec/dispositions.json`, listed as out of scope with their notes |
| `specs/<capability>/spec.md` | propose | one requirement per rule card, its name carrying `(RULE-NNN)`, scenarios from given/when/then; `proposal.md`; under each requirement's description, one `**Legacy**:` line per key, written by ds2 from the card after the draft returns (never by the model): the citation, the anchor, and other sightings — the values `tests/acceptance.md` gets |
| `design.md` | propose | the rule cards and `proposal.md`; `change` answers as Decisions, `not-sure` answers as Open Questions; each `suspectedDefect` and each below-High rule's `smeQuestion` as Open Questions; a `Rule Details` section (rule id → requirement → citation) |
| `tasks.md` | propose | the rule cards, the spec and `design.md`; one group per rule key in test-first order (tests red → implement → rows green with their proof → the harness), naming `tests/test-plan.md`; for the bootstrap change with `--target-stack`, concrete scaffold steps |
| `tests/acceptance.md` | `parity prepare` | per rule: `name`, `given`, `when`, `then`, `edgeCases` (`none` when empty), `source` as the citation, and — when the card recorded them — `anchor` as `Anchor:` and `alsoCited` as `Also cited:`; the change's dependencies, each `gate-passed` or `pending`, and a pointer to `openspec/INDEX.md` |
| `tests/test-plan.md` | `parity prepare` (merged on every later prepare, run or target) | one row per `#### Scenario:` of every keyed requirement in the change's specs: Key, Requirement, Scenario, and empty Test file / Test name / Proof with State `red` |
| `parity/scenarios.json` | `parity prepare` | the same fields as `key`, `given`, `act` (WHEN), `expected` (THEN), `edgeCases`, `citation`, plus `anchor`, `alsoCited`, and a `hash` over the first five |
| `parity/seed.sql` | `parity prepare` | each `dataObjects` entry whose `consumedBy` names one of the change's rules: a commented `INSERT` skeleton from its name, source and fields |
| `openspec/INDEX.md` | `parity prepare`; copied by export | the dependency order: every change depends on the bootstrap change, plus edges from `analysis/depends.json` |
| `.derive-spec/parity/` | `parity prepare`; export upgrades an untouched set and writes absent files (the run's copies when the run's set was edited, else the templates) | `harness.py` for the declared interface and the `adapters/` stubs, from fixed templates |
| `openspec/schemas/legacy-port/` | `handoff export` | the bundled schema |
| `openspec/target-architecture.md` | `handoff export` | the `--target-architecture` file's text, as the run's `state.json` captured it at run start (absent without one) |
| `openspec/config.yaml` | `openspec init`, then `handoff export` | `schema: spec-driven`; a `context` naming the system, the run id, the target stack (or that it is still open), the architecture file, the key convention, `legacyRoot`, and the parity closure rule; `operations.apply.guidance` (INDEX order, the harness, `parity record`, filling the adapters, the URL variables and exit 2) and `operations.archive.guidance` (archive once `parity status` reports nothing missing) |
| `.derive-spec/run.json` | `handoff export` | the run path, the run id, `legacyRoot` (the run's source) and `legacyCommit` (its git commit at run start, empty for a plain directory); gitignored |

Of the other files in the target, the schema's instructions name only
`.derive-spec/run.json` and `.derive-spec/parity/harness.py`; the harness reads
the change's `parity/scenarios.json` and `parity/seed.sql`. `openspec/INDEX.md`
and `openspec/target-architecture.md` are named by the target config, not the
schema.

**On export.** Each change is copied whole, and two files change. In
`.openspec.yaml`, the schema line becomes `legacy-port`; other keys such as
`created` stay. In `tests/acceptance.md`, the `DO NOT EDIT` banner from
`parity prepare` is replaced by one that names the run id and export time and
says an entry is edited only to correct what legacy does. An adopted change
gets the schema line, and its acceptance banner is re-stamped the same way only
while it is still the `parity prepare` banner; no other line is written. The
run's copy is not touched; it is the baseline `handoff check` compares against.
In the target config, `schema` and `context` are written only where absent
(`W_HANDOFF_KEPT` otherwise), missing guidance entries are appended, and `rules:`
is never written, so port rules reach `legacy-port` changes only, through the
schema. Edits are made as text and must parse to exactly that merge; when they
cannot (a flow-style mapping, say), the config is left byte-identical and
`W_HANDOFF_KEPT` names each key not written. The schema copy is replaced while every file in it matches what handoff
last wrote; an edit to any of its files keeps the whole copy (`W_HANDOFF_KEPT`).
The harness set follows the parity upgrade rule: replaced with the templates for
the target's interface while every file is one ds2 shipped, else kept
(`W_PARITY_HARNESS_KEPT` when a newer harness is not installed). A file absent
from the target is the run's copy when the run's set was edited, else the
template for the target's interface. `ds2 parity
prepare <target> --interface ...` is the only thing that adds `parity` keys to
the target's config.

**After export.**

| File | You edit it to | `ds2 handoff check` reads it as |
|---|---|---|
| `tests/acceptance.md` | correct what legacy does (and the requirement with it), add a hand entry `## <change-id>/hN — <name>` with its requirement, or remove an entry and its requirement for a behavior legacy does not have | legacy evidence; an edited or added entry's citation is checked against the legacy source |
| `specs/**/spec.md` | change a requirement on purpose (record `change`) or drop one (record `skip`) with `ds2 packet set`; keep each `**Legacy**:` line in step with its acceptance entry | the contract; `**Legacy**:` lines are read beside it, not as part of it |
| `tasks.md` | tick tasks as you go | not read; ticked tasks do not close a change |
| `tests/test-plan.md` | fill Test file, Test name, State and Proof per row; never the Key or Scenario cells | `ds2 parity status` reads it: proven rows close the change with the verdicts |
| `tests/verify.md` | write it after apply | not read by ds2 |
| `proposal.md`, `design.md` | whatever the port needs | not read |
| `parity/seed.sql` | fill in the values (its header says `DO NOT EDIT except values`) | not read |
| `parity/scenarios.json` | nothing: `ds2 parity prepare <target>` rewrites it from the acceptance entries | not read |
| `.derive-spec/parity/` | fill in the seams (see [Parity](#parity-and-implementation-order-after-propose)) | not read |
| `openspec/INDEX.md`, `openspec/config.yaml`, `openspec/schemas/legacy-port/` | anything; a later export keeps an edited copy | not read |

`handoff check` finds port changes by `schema: legacy-port` in `.openspec.yaml`,
active or archived. ds2's drafts do not always keep one key per requirement:
a requirement may carry `(RULE-017, RULE-039)` and a key may span requirements,
and check accepts both. A requirement whose name ends with no key is
`E_HANDOFF_KEY`. A change opted in by hand has no run copy, so all its
keys are `added`. For such a change, `ds2 parity prepare <target>` writes
`parity/scenarios.json` from its entries and, when it has none, a comment-only
`parity/seed.sql` placeholder the harness can read; fill in seed rows by hand. An
existing seed is never replaced.

### Reconciling the target with its run

Once exported, the target copy of each change is the working copy: fix a misread
rule in place. `ds2 handoff check` reads the run's frozen copy and the target copy
the same way (whitespace collapsed), pairs requirements with acceptance entries by
evidence key — a requirement's name ends `(RULE-NNN)`, `(RULE-017, RULE-039)`, or a
hand key `(<change-id>/hN)` — and classifies every key by which file changed. Zero
runner calls; it writes nothing.

```bash
uv run ds2 handoff check ../modern-repo          # or the run directory; --change <id>, --json
```

| Option | Meaning |
|---|---|
| `<path>` | a handed-off run, or the target its `.derive-spec/run.json` links (same report either way) |
| `--change <id>` | report one port change only |
| `--json` | per change: id, location (`active`/`archived`/`removed` — a recorded export deleted from the target), origin (`exported`/`adopted`/`hand-written`), each key's classification and tier; counts; findings |

| You edited | Classification | Finding |
|---|---|---|
| nothing | `untouched` | — |
| requirement and entry | `correction` (legacy was misread) | — |
| requirement only | `deviation` (the port changes behavior on purpose) | `W_HANDOFF_DEVIATION_UNBACKED` until a `change` disposition is recorded |
| entry only | `evidence-only` | `W_HANDOFF_SPEC_STALE`, unless only its `Citation:` line changed |
| removed both | `refuted` (leaves parity) | — |
| deleted an exported or adopted change | its keys `refuted`, unless another port change holds them | — |
| removed the requirement | `omitted` | `W_HANDOFF_DEVIATION_UNBACKED` until a `skip` disposition is recorded |
| added `<change-id>/hN` (or wrote a port change by hand) | `added` | — |

Untouched derived entries keep tier `verified`; an edited or added entry's
`Citation:` and `Also cited:` ranges are checked against the legacy source —
`resolved`, or `asserted` with `W_CITATION_UNRESOLVED`. A range the working tree
no longer has is tried at `legacyCommit` (the repo's commit at run start, from
`run.json`); one that resolves only there is `resolved` with `resolvedAt: commit`
in the payload. Adding `Anchor:` or `Also cited:` lines to an entry is not an edit.
Fixing only an entry's `Citation:` line is `evidence-only` without
`W_HANDOFF_SPEC_STALE`: requirement text names no legacy path, so nothing in it is
stale. Its parity verdicts do go stale, since the scenario hash includes the citation.

A requirement's `**Legacy**:` lines are not part of what is compared: adding, editing
or removing one leaves the key `untouched`. They are checked against the key's
entry instead — `W_SPEC_CITATION_DRIFT` when a line names other ranges than the
entry's `Citation:` and `Also cited:` (order, repeats and the anchor do not count),
or names no key or a key its requirement does not end with. A spec without such
lines is never a finding.
A requirement whose evidence entry is gone is `E_HANDOFF_KEY`. Back a deviation or omission with one command:

```bash
uv run ds2 packet set ../modern-repo RULE-004 change --note "batched checks, same totals"
```

| Argument / option | Meaning |
|---|---|
| `<path>` | the run, or its handed-off target |
| `<key>` | a rule id or a hand key (`<change-id>/hN`) |
| `<disposition>` | `keep`, `change`, `skip`, or `not-sure` |
| `--note <text>` | recorded word for word; required for `change` and `skip` |
| `--json` | machine-readable payload: the recorded entry, or the findings |

For a handed-off run, parity follows the target: `parity record` and `parity
status` use the reconciled keys, scenarios come from the target's acceptance
entries, and `ds2 parity prepare <target>` rewrites only each active port
change's `parity/scenarios.json` from them (`--json` for the payload). Every
scenario carries a hash the harness echoes onto its verdict; a verdict whose
scenario has since changed is stale (`W_PARITY_STALE`) and stops counting —
re-run the harness. `ds2 tracker build` shows each handed-off run's counts per
classification and its port changes archived in the target, and `tracker watch`
rebuilds when a file in one of the target's port changes changes.

## Configuration (`derive-spec.yaml`, optional)

```yaml
source: /path/to/legacy-repo   # used when the command names no source
output_dir: null        # default ./derived-specs/<source-name>; --output wins
runner:
  type: claude          # claude | copilot | codex | gemini | custom
  model: null           # model override where the CLI supports it
  max_parallel: 4       # concurrent runner calls
  retries: 2            # repair attempts per call (max 3 executions)
  timeout_s: 600
  # custom runner only: argv prefix; {prompt} substitutes the prompt,
  # otherwise the prompt is piped to stdin
  command: []
  extra_args: []        # appended by every adapter (flags that drift between CLI versions)
  env: {}               # merged over the process environment for runner calls
extract:
  batch_size: 8         # extractor calls per barrier (max 16)
  referee_batch_size: 6 # rules per referee call (1 = one-call-per-rule fidelity)
  max_rounds: 2         # lens-mode rounds on tiny estates (max 8)
  module_pattern: ""    # slice the estate (the --pattern flag)
acts:
  batch_size: 6         # rules per act-drafting call, `ds2 acts draft` (max 16)
sites:
  patterns: []          # extra decision sites for `ds2 sites build`: {kind, glob, regex}
budgets:
  max_calls: 600
  max_cost_usd: null    # enforced where the runner reports cost (claude)
  shard_cap: 200        # refuse estates beyond this; slice with --pattern
target:
  stack: "Java 21, Spring Boot 3"
  architecture: docs/target-architecture.md
openspec:
  context: "…"          # written into the run's openspec config; every drafting prompt carries it
# … and one key per command option: run, propose, parity, packet, handoff, tracker,
# output, sites.file/all (below)
```

Every command except `ds2 version` reads one config file: the one `--config`
names, else the nearest `derive-spec.yaml` at or above the current directory.
`derive-spec.yaml.example` lists every key with its default and a one-line
explanation. A relative path in the file (`source`, `output_dir`,
`target.architecture`, `tracker.home`, `packet.carry_from`, `handoff.into`,
`skills.into`) is relative to the file's own directory, so the file means the same
from a subdirectory or through `--config`; a path given on the command line is
relative to the working directory.

**Precedence.** A flag on the command line wins. Otherwise the file's value applies,
and otherwise the built-in default. A value in the file behaves exactly as its flag
would, with the same warnings and refusals. A key you write counts as asked for even
at its default value: on an existing run, `runner.type`, `runner.model`,
`extract.module_pattern`, `target.stack` and `target.architecture` from the file
replace what the run recorded, with `W_CONFIG_CHANGED`, just as `-r`, `-m`,
`--pattern` and the target flags do. `--no-json` turns off `output.json: true` for
one call. A typed `--force` wins over the file's `run.resume: true`: the run moves
aside and starts over. A flag gets the same checks as its key, so
`--stall-minutes 0` is refused like `tracker.stall_minutes: 0`.

**Unknown keys are refused.** A key the config does not define, such as a misspelled
`runer:`, stops every command with `E_CONFIG` (exit 2) naming the file and the dotted
key, before anything is written. A misspelled `runner` would otherwise run on the
default runner and spend money.

**The key for each option,** beside the keys in the block above:

| Option | Commands | Key |
|---|---|---|
| `<source>` | run, extract, tracker init | `source` |
| `--output`, and the run directory argument | run, extract; every command whose only argument is a run directory | `output_dir` |
| `--resume` | run, extract, group, propose | `run.resume` |
| `--only` | propose | `propose.only` |
| `--interface` | parity prepare | `parity.interface` |
| `--legacy-database`, `--modern-database` | acts draft, parity prepare | `parity.legacy_database`, `parity.modern_database` |
| `--group`, `--carry-from` | packet build, packet items | `packet.group`, `packet.carry_from` |
| `--into`, `--tools` | handoff export | `handoff.into`, `handoff.tools` |
| `--change` | handoff check | `handoff.change` |
| `--into` | skills install, skills list | `skills.into` |
| `--agent` | skills install, skills list | `skills.agent` |
| `--file`, `--all` | sites status | `sites.file`, `sites.all` |
| `--home` | tracker init, build, health, watch | `tracker.home` |
| `--stall-minutes` | tracker build, health, watch | `tracker.stall_minutes` |
| `--interval`, `--once`, `--until-done` | tracker watch | `tracker.interval`, `tracker.once`, `tracker.until_done` |
| `--json` / `--no-json` | every command | `output.json` |

```yaml
output_dir: derived-specs/flask
run: {resume: true}
tracker: {home: derived-specs/tracker, stall_minutes: 30}
output: {json: true}
```

**The run directory from the file.** A command whose only argument is a run
directory (or a run or its handed-off target) uses `output_dir` when the argument is
omitted: with the file above, `ds2 status`, `ds2 propose --resume` and
`ds2 parity status` all work on `derived-specs/flask`. `ds2 tracker init` falls back
to `source`, and `ds2 handoff export` to `handoff.into` for `--into`. An argument
given on the command line wins. When neither gives a value, the command exits 2 with
`E_CONFIG` naming the argument and the key. `packet set` and `sites set` keep their
run directory required, because required arguments follow it.

**Declarations from the file are applied like flags.** `parity.interface`,
`parity.legacy_database` and `parity.modern_database` feed the same path as
`--interface`, `--legacy-database` and `--modern-database`. When the workspace's
`openspec/config.yaml` declares none, the value is recorded there; the workspace
config stays the record of what a workspace declares. When the value contradicts the
workspace's declaration, the command exits 2 with `E_CONFIG` and writes nothing.
Database URLs never go in a file: they come only from `DS2_PARITY_LEGACY_DB` and
`DS2_PARITY_MODERN_DB` at run time.

**What stays on the command line.** These arguments have no key, and a key for one
of them is refused as an unknown key:

| Argument | Why |
|---|---|
| `--force` (run, extract, group, propose) | It moves an existing run aside. In a file it would do so on every invocation, and the harm is done before anyone reads a warning. |
| `--redraft` (propose) | It deletes a drafted change. Same reason. The change it deletes is named by `--only` on the command line; a configured `propose.only` does not count. |
| `packet set <run> <key> <disposition> --note`, `sites set <run> <selector> <disposition> --note` | Each names one action on one item; a file value would give the same answer to whatever item is next. Their run directory stays required because required arguments follow it. |
| `--stdin` (acts record, parity record, packet ingest) | A no-op flag: the input is always stdin. |
| `--config` | It selects the file itself. |

The lists live in code (`cli.CONFIG_KEYS`, `cli.COMMAND_LINE_ONLY`), and a test walks
every command's options: a new option with neither a key nor a recorded reason fails
the suite. Environment variables (`DS2_RUNNER_CMD`, the parity URL and database
variables) and the tracker's `tracker.toml` are not configured through this file.

Every `ds2 propose` writes three keys into the run's `openspec/config.yaml`:
`schema`, `context` (from `openspec.context`), and `rules` (ds2's per-artifact
drafting rules: proposal, specs, design, tasks). Every other top-level key, such as
the `parity` block that `ds2 parity prepare --interface` writes, keeps its value.
`openspec instructions` then reports the context and the rules for the artifact
being drafted. Each drafting prompt and each gate-repair prompt carries them as
two trusted blocks before the artifact template: "Project context" and "Artifact
rules". They are operator text, so they are not fenced. Every propose rewrites
`context` and the four artifacts' rules, so a hand edit to either in the
workspace file is lost. Set the context with `openspec.context`. The four rule
lists are ds2's own (`DEFAULT_RULES` in `propose/openspec_cli.py`). Rules under
any other artifact id in the workspace file are kept.

## Runners

| runner | invocation | notes |
|---|---|---|
| claude | `claude -p --output-format json` (prompt on stdin) | read-only calls isolated (below); cost tracked |
| copilot | `copilot -p <prompt> --silent` | no CLI read-only mode: prompt discipline + cwd + orchestrator-writes |
| codex | `codex exec --sandbox read-only <prompt>` | written from docs; not exercised locally; prompt stays in argv (stdin `-` unverified) |
| gemini | `gemini <prompt>` | written from docs; not exercised locally |
| custom | config `runner.command` or `DS2_RUNNER_CMD` | `{prompt}` placeholder or stdin; the guaranteed escape hatch |

**Read-only isolation (claude).** A read-only call adds `--tools Read,Grep,Glob
--safe-mode --strict-mcp-config` and keeps `--disallowedTools` as a second guard:
the model is offered only the file-reading tools, and no CLAUDE.md, hooks,
skills, plugins or MCP servers load — neither the legacy repo's nor your own
`~/.claude` customizations, so pipeline calls are reproducible. Auth (claude's
own login), model selection and the built-in tools work as usual; `--bare` is
not used because it skips the keychain login. `ds2 doctor` warns
`W_RUNNER_ISOLATION` when `claude --help` lacks `--tools` or `--safe-mode`.

**Claude auth.** When `ANTHROPIC_API_KEY` is set, `claude -p` uses that key
instead of your claude login. If the key cannot make calls (one with no workspace,
say), every call fails with a 400 and the run stops with `E_RUNNER_UNAVAILABLE`.
To use the login, unset the key for the run:
`env -u ANTHROPIC_API_KEY uv run ds2 run …`.

**The P0 panel.** Rules the extractor marked P0 go to a two-judge panel. The
compliance judge ("would a regulator, auditor or finance controller care?")
rules on every P0 card in **one** call — it reads no code, so one prompt carries
them all (chunks of 32 on a large estate) — and returns `p0Justified` with a
reason, no fidelity vote. Only the cards it keeps at P0 go to the fidelity judge,
one call each, with the cited lines (± 3 lines, numbered) embedded in the prompt
so the file is read for context, not re-read for the basics; the referee's cards
carry the same excerpt. A rule compliance demotes becomes P1 with an SME
question and keeps its confidence (P1 rules never had a fidelity read); a card
the compliance reply skipped, or a survivor the budget could not read, keeps P0
at confidence ≤ Medium and is listed in `coverage.p0Unjudged`. On the Flask
runs this took the panel from 34 calls to about 7. A run stopped before the
panel was batched warns `W_PANEL_REKEYED` once on resume and runs the panel
again; nothing is read from the old per-rule results.

**Model failure vs runner failure.** A reply is the model's answer only when it
validates against the call's result shape (every required top-level field;
unknown keys ignored; the JSON object is taken from surrounding prose). A reply
that fails gets up to 2 repair prompts, then the call is journaled as exhausted
(`E_RETRY_EXHAUSTED`, never re-run). Everything else is a *silent* attempt —
an error envelope, an empty reply, or a non-zero exit or timeout whose text does
not validate (an error printed on stdout is not an answer) — retried with the
same prompt. When the model never gets its full repair budget, nothing is
journaled for the call, the budgets halt, and the run stops with exit 2 and
`ds2 resume <output>` re-runs the call:

- `E_RUNNER_UNAVAILABLE` — an outage (rate limit, missing credits, …);
- `E_RUNNER_TIMEOUT` — every silent attempt hit `runner.timeout_s`: the finding
  names the call and the limit; raise it and resume;
- `E_RUNNER_FAILED` — the runner process could not start (binary missing or not
  executable, or an argument list too long for a prompt passed in argv): the
  finding names the OS error. No retry; fix the runner and resume.

## Tests

```bash
uv run pytest -q               # stub suite: no AI CLI, no network
uv run pytest -m openspec -q   # real openspec CLI (validate red+green, propose loop, full e2e)
uv run pytest -m agent -q      # opt-in: the whole pipeline on a real AI CLI
# the on-demand grammar fixtures (C, C++, Kotlin) skip unless their pinned grammars are present:
uv run --with tree-sitter-c==0.24.2 --with tree-sitter-cpp==0.23.4 --with tree-sitter-kotlin==1.1.0 pytest -q tests/test_site_parsers.py
uv run ruff check && uv run ruff format --check
```

## Provenance

The sharding logic (`extract/shards.py`) and rule-card rendering
(`extract/render.py`) derive from Anthropic's code-modernization plugin
(Apache-2.0) — see NOTICE. The extraction methodology (per-module shards,
citation referees, P0 panel, consolidation, UNTRUSTED discipline) is a port of
that plugin's "Method A" for cross-platform runners.

The bundled `legacy-port` workflow schema (`handoff/schemas/legacy-port/`:
`schema.yaml` and its templates) is forked from the `spec-driven` schema of
OpenSpec 1.15.0 (MIT License, Copyright (c) 2024 OpenSpec Contributors) — see
NOTICE.
