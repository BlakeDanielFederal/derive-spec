# derive-spec v2 — Architecture

A standalone Python orchestrator that turns a legacy repository into OpenSpec
proposal packages. The pipeline is deterministic code; every agentic step is a
schema-validated, journaled call to a pluggable headless AI coding CLI ("runner").
Runners never write files — the orchestrator is the sole filesystem writer.

## Pipeline

```mermaid
flowchart TD
    SRC[legacy repository\nread-only] --> EXTRACT
    subgraph EXTRACT["Stage A — extract (Method A)"]
        SH[shards.py\nvendored make_shards] --> EXT[runner: extractor\nper shard / 3 lens rounds]
        EXT --> REF[runner: citation referee\nbatched verdicts · cited lines embedded]
        REF --> CON[runner: consolidation\nfold duplicates]
        CON --> P0C[runner: P0 compliance\nONE call over every P0 card]
        P0C -- survivors only --> P0F[runner: P0 fidelity\nper card · cited lines embedded]
        P0C -- not justified --> DEM[demote to P1\nno read]
        P0F --> DTO[runner: DTO catalog]
        DEM --> DTO
        DTO --> REN[render.py\nRULE-NNN contract]
    end
    REN --> BR["BUSINESS_RULES.md + DATA_OBJECTS.md"]
    EXTRACT -. "checkpoint after every barrier:\npartial · no ids · pending · progress" .-> CK[("analysis/rules_result.json")]
    CK -.-> WATCH["ds2 tracker watch\nSTATUS.md live-runs section"]
    BR --> BOOT
    subgraph GROUP["Stage B — group (bootstrap-first)"]
        BOOT[runner: bootstrap selection\nsetup/scaffolding rules, FIRST set] --> GRP[runner: capability grouping\nremainder]
        GRP --> VER{partition verify\neach rule exactly once}
        VER -- violations, ≤3 retries --> GRP
        VER -- exhausted --> FB[mechanical fallback]
    end
    GROUP --> GJ["GROUPINGS.json"]
    GJ --> PROP
    subgraph PROP["Stage C — propose (openspec CLI + runners)"]
        INIT[openspec init\n+ config.yaml patch] --> LOOP["per group (bootstrap first):\nnew change → instructions →\nrunner drafts artifact content →\norchestrator writes → validate --strict"]
        LOOP -- gate fails, ≤3 repairs --> LOOP
    end
    PROP --> OUT["openspec/changes/&lt;id&gt;/{proposal,design,tasks,specs/}"]
    PROP --> REP[PIPELINE_REPORT.md]
    OUT --> PREP["ds2 parity prepare\nscenarios · seed · acceptance · test-plan ledger · INDEX"]
    PREP --> HO["ds2 handoff export --into &lt;target&gt;\nconfigured openspec workspace\nin the modern repo (legacy-port v2)"]
    HO --> CHK["ds2 handoff check\nclassify target edits against the frozen run copy"]
    HO --> ST["ds2 parity status\nverdicts + ledger rows → closed"]
```

## Runner adapter layer

```mermaid
flowchart LR
    P[pipeline stage code] --> RK[run_keyed]
    RK --> J{{journal.jsonl\nkeyed by call hash}}
    J -- replay hit --> RK
    RK -- miss --> R[Runner adapter]
    R --> C["claude -p --output-format json\nread-only: --tools Read,Grep,Glob\n--safe-mode --strict-mcp-config\n+ --disallowedTools"]
    R --> CO[copilot -p --silent]
    R --> CX[codex exec --sandbox read-only]
    R --> G[gemini prompt]
    R --> X[custom command\nDS2_RUNNER_CMD]
    R --> PARSE[parse.py\nfirst candidate that validates:\nwhole text, fences, JSONL, balanced spans]
    PARSE -- schema failure, ≤2 repairs --> R
    PARSE -- payload --> RK
    R -- "silent attempt: error envelope, empty reply,\nexit≠0 or timeout without a valid reply —\nsame prompt, ≤3×" --> UN[RunnerUnavailable\nnothing journaled · budgets halt · exit 2\nE_RUNNER_UNAVAILABLE or E_RUNNER_TIMEOUT]
    R -- "cannot start (OSError):\nno retry" --> SF[RunnerUnavailable\nE_RUNNER_FAILED names the OS error\nnothing journaled · exit 2]
```

A reply is the model's answer only when it validates: every result shape
requires its main field (`rules`, `verdicts`, `dataObjects`, `groups`,
`ruleIds`, `content`) and ignores unknown keys, so a wrapped reply, a key typo
or a CLI event object costs a repair instead of validating as empty. A failed
exit counts as a reply only when its text validates. When every silent attempt
timed out the stop is `E_RUNNER_TIMEOUT` (naming the call and
`runner.timeout_s`), otherwise `E_RUNNER_UNAVAILABLE`; the code rides on the
exception and on the budgets' halt, so a halted sibling reports the same stop.
A read-only claude call loads no CLAUDE.md, hooks, skills, plugins or MCP
servers (the repo's or the user's) and keeps claude's own login (no `--bare`);
`ds2 doctor` warns `W_RUNNER_ISOLATION` when `claude --help` lacks the flags.

Every call is JSON-in/JSON-out. `RunnerCall.call_hash()` = sha256 over
(template name, canonical-JSON inputs, runner, model, schema). Spawn order is a
pure function of inputs (ordered parallel barriers), so hashes reproduce on
resume and the journal replays completed calls without re-spawning.

## Resume semantics

- Stage level: `<out>/.derive-spec/state.json` records stage status; done stages
  are skipped on `ds2 resume` unless the source manifest changed (`W_SOURCE_CHANGED`).
- Call level: `journal.jsonl` holds one `call` line and one `result` line per
  keyed call; `lookup(key)` replays the payload (a null payload = a call that
  exhausted its retries — recorded as a coverage gap, never silently re-run).
- A null is only ever the MODEL's failure. A call whose attempts are silent
  (error envelope, empty reply, or a non-zero exit or timeout whose text does
  not validate — a rate limit, an outage, missing credits, a slow model) is
  retried with the same prompt and, if the model never gets its full repair
  budget, journals nothing: `RunnerUnavailable` halts the budgets, the run
  exits 2 with `E_RUNNER_UNAVAILABLE` (or `E_RUNNER_TIMEOUT` when every silent
  attempt timed out; `E_RUNNER_FAILED` when the process could not start), and
  `ds2 resume <out>` re-runs exactly that call. `state.json` is written at run
  start, so even a run killed mid-stage has `ds2 status` / `ds2 resume`.
- `ds2 resume <out>` re-enters `ds2 run --resume`. Any existing run continues
  on its recorded source, runner, model, target inputs, and module pattern
  (`state.json`): runner and model are in the call hash, so that is what lets the
  journal replay. Asked for = a flag or a value the config file itself sets
  (`model_fields_set`); an asked-for value that differs wins, is recorded, and
  warns `W_CONFIG_CHANGED` (D12, D27):
  - a runner switch without a model drops the recorded model (it named the old
    runner's) — the new runner gets its own default, and both changes are warned;
  - `--target-stack` / `--target-architecture` replace `state.target`; changes
    already drafted keep their drafts;
  - `state.modulePattern` (additive) is the `--pattern` slice recorded at run
    start (`""` = the whole estate); a state written before the field reads as
    `None`, which also means the whole estate.
  Fixed: resume crashed on every run from 5a429ac to dfc82d7; before the restore
  fix a bare resume fell back to claude + the CLI's default model.
- Restart: `ds2 run|extract --force` (not handed off) moves every file the
  earlier run generated or recorded into `.derive-spec/previous/<old-runId>/`
  (`-2`, `-3` when taken), keeping relative paths — state, journal, dispositions,
  carry, parity verdicts, `analysis/`, the report, the packet, `openspec/INDEX.md`,
  `openspec/changes/derive-*` — then starts a clean run (payload `movedAside`).
  `.derive-spec/parity/` (filled adapters) and `openspec/config.yaml` stay. The
  tracker discovers only immediate children, so moved-aside runs are never
  rolled up. `ds2 group|propose --force` exit 2 with `E_CONFIG` (a stage cannot be
  reset in an append-only journal) after the handed-off check, so
  `E_HANDOFF_FROZEN` still wins (D11). `propose --only <slug> --redraft` reopens
  the propose stage until that change is recorded again (D21).
- Recorded invocations: every stage command appends an `InvocationRecord`
  (command, at, calls, findings) to `state.invocations` and adds its calls to
  `state.calls` (both additive). PIPELINE_REPORT.md renders them, so a report
  re-rendered by `ds2 report` or a resume keeps the findings and the call total;
  it says "clean" only when invocations were recorded and none reported a finding.
- Next-step hints: every stage hint `ds2 status` prints carries `--resume`, so it
  runs as printed over the existing run.
- Bounded degradation: per-call failures degrade to recorded gaps/open items;
  only setup errors (bad source, 0 shards, missing binary, unknown runner,
  malformed config or a key it does not define, `--force` on a stage command, a run
  directory neither the command line nor the config gives) abort with exit 2 — before any
  run state is written, and as a JSON payload under `--json`.

```mermaid
flowchart TD
    CMD["ds2 run / extract over an output dir"] --> HAS{"state.json\nexists?"}
    HAS -- no --> NEW["new run: state.json written first\nrecords runner, model, target, modulePattern"]
    HAS -- "yes + --resume\n(ds2 resume)" --> KEEP["continue on the recorded settings;\nasked-for differences win + W_CONFIG_CHANGED"]
    HAS -- "yes + --force" --> FROZEN{"handoff.json?"}
    FROZEN -- yes --> HF["E_HANDOFF_FROZEN · exit 2\nnothing moved"]
    FROZEN -- no --> ASIDE["move aside into\n.derive-spec/previous/&lt;old-runId&gt;/"]
    ASIDE --> NEW
    HAS -- "yes, neither flag" --> REFUSE["E_CONFIG · exit 2"]
    STAGE["ds2 group / propose --force"] --> SF{"handoff.json?"}
    SF -- yes --> HF
    SF -- no --> SE["E_CONFIG · exit 2\nnames run --force and --only --redraft"]
    KEEP --> INV["each stage invocation appends\nits calls + findings to state.json"]
    NEW --> INV
    INV --> REPORT["PIPELINE_REPORT.md\n(same text from ds2 report)"]
```

## Stage contracts

- **A** — rule cards (`RULE-NNN`, category, priority, one `path:line` citation,
  Given/When/Then); every citation referee-checked; P0 rules two-judge panel.
  The catalog is checkpointed after every barrier (`partial: true`, no ids, the
  pending candidates, a `progress` block); ids are assigned once, at completion,
  and the markdown cards are rendered only then. `ds2 group`, `packet build`,
  and `parity prepare` refuse a checkpoint with `E_EXTRACT_PARTIAL`.
- **B** — bootstrap group first (setup/scaffolding rules), then capability groups;
  deterministic partition check spans all groups (each rule exactly once, ≥2 per
  group, ≤3 repairs, then mechanical fallback with `W_GROUP_FALLBACK`).
- **C** — the openspec CLI is the deterministic driver (`init`, `new change`,
  `status`, `instructions`, `validate --strict`); runners only draft artifact
  content (`{content}`), which the orchestrator writes to the resolved output
  path. The gate is validate --strict **plus** our own capability-coverage check
  (openspec 1.14 does not check per-capability deltas). Gate failures get ≤3
  feedback repairs; a change that still fails is recorded gate-failed.
  Optional target stack/architecture makes the bootstrap package concrete.

## Stage C loop (per group, bootstrap first)

```mermaid
flowchart TD
    G[Grouping from GROUPINGS.json\nbootstrap group first] --> NC[openspec new change derive-slug]
    NC --> ST[status --json → artifact DAG]
    ST --> ART{next artifact\nproposal → specs → design → tasks}
    ART --> INS[openspec instructions artifact --json]
    INS --> RC["runner call:\nopenspec instruction + template\n+ fenced rule cards + dependency artifacts\n(the spec copy without its legacy lines)"]
    RC --> WC["orchestrator writes {content}\nto resolvedOutputPath\n(specs: + one **Legacy**: line per key, from the cards)"]
    WC --> ART
    ART -- all written --> GATE{gate:\nvalidate --strict\n+ capability coverage}
    GATE -- issues, ≤3 repairs --> RC2[re-draft affected artifact\nwith issues fed back] --> GATE
    GATE -- ok --> PASS[record gate-passed\n+ trace sidecar]
    GATE -- exhausted --> FAIL[record gate-failed\nrun continues]
```

Bootstrap-package specifics: with `--target-stack` / `--target-architecture`,
proposal/design/tasks get concrete scaffold content (project init, build
tooling, domain model from DATA_OBJECTS.md, persistence, CI, smoke test) and the
design records the stack decision; without them the package stays
target-agnostic and design.md carries a "choose the target stack" open question.

## Development roadmap (this repo's own openspec/)

The repo's openspec workspace carries the three-change series drafted in
derive-spec v1, applied in queue order. Mechanics written against v1's
architecture are adapted to v2's (rule cards, journal, GROUPINGS.json, runner
calls) at apply time — the extraction tracker's amendment is the worked
example.

```mermaid
flowchart LR
    T["add-extraction-tracker<br/>change 2 — APPLIED & ARCHIVED<br/>openspec/specs/extraction-tracker + tracker-inventory"] --> D["add-disposition-packets<br/>change 3 — APPLIED & ARCHIVED<br/>openspec/specs/disposition-packets"]
    D --> P["add-parity-harness-and-implementation-order<br/>change 4 — APPLIED & ARCHIVED<br/>openspec/specs/parity-harness + implementation-order + package-tests"]
    P --> L["add-live-extraction-tracking<br/>change 5 — APPLIED & ARCHIVED<br/>openspec/specs/extraction-checkpoints (new) · extraction-tracker + tracker-inventory (merged deltas)"]
    L --> H["add-target-repo-handoff<br/>change 6 — APPLIED & ARCHIVED<br/>openspec/specs/target-handoff + legacy-port-schema (new) · parity-harness (merged delta)"]
    H --> R["add-handoff-reconciliation<br/>change 7 — APPLIED & ARCHIVED<br/>openspec/specs/handoff-reconciliation (new) · target-handoff + parity-harness + disposition-packets + extraction-tracker + package-tests (merged deltas)"]
    R --> C["add-answer-carry-over<br/>change 8 — APPLIED & ARCHIVED<br/>openspec/specs/answer-carry-over (new) · disposition-packets + extraction-tracker + tracker-inventory (merged deltas)"]
    C --> HP["add-http-response-parity<br/>change 9 — APPLIED & ARCHIVED<br/>parity-harness + target-handoff (merged deltas) · responses as outcomes (--interface http) · strict verdict rule · re-seed per scenario · untouched harness upgraded"]
    HP --> FX["fix-review-findings<br/>change 10 — APPLIED & ARCHIVED<br/>7 new main specs · ~68 review bugs"]
    FX --> TF["add-test-first-port-closure<br/>change 11 — APPLIED & ARCHIVED<br/>openspec/specs/test-plan-ledger (new) · legacy-port v2 (test-plan + verify artifacts) · closed = verdicts + proven rows · legacyCommit · anchors"]
    TF --> TR["trim-redundant-extraction-checks<br/>change 12 — APPLIED & ARCHIVED<br/>rule-extraction + runner-calls + run-report + run-lifecycle (merged deltas) · one compliance call · fidelity for survivors · cited lines embedded · repairs journaled"]
    TR --> LR["add-legacy-reference-in-specs<br/>APPLIED & ARCHIVED (merged into main, PR #9)<br/>change-drafting + handoff-reconciliation + legacy-port-schema (merged deltas) · **Legacy**: line per key · W_SPEC_CITATION_DRIFT · citation-only fix not a stale spec"]
    LR --> DA["add-drafted-acts-and-extraction-guards<br/>change 13 — APPLIED & ARCHIVED<br/>drafted-acts + legacy-evidence + decision-site-inventory (new) · parity-harness, target-handoff, run-report, extraction-tracker, tracker-inventory, legacy-port-schema, implementation-order (merged deltas) · acts as data with input cases · legacy-only check · coverage and mutation guards · decision sites · the port loop checks legacy first"]
    DA --> DR["add-database-reset-and-act-checks<br/>change 14 — APPLIED & ARCHIVED (branch add-database-reset-and-act-checks)<br/>database-reset (new) · drafted-acts + legacy-evidence (merged deltas) · drafted table list · generated PostgreSQL align.py guarded by a declared database · read_db optional for --legacy-only · reference checks at draft time"]
    DR --> CF["add-config-for-every-cli-option<br/>ARCHIVED 2026-11-11 (branch add-config-for-every-cli-option, verify fixes D10)<br/>cli-configuration (new main spec) · run-lifecycle (merged) · a derive-spec.yaml key for every behavior option · --config on every command · --json/--no-json · run directory from output_dir · unknown keys refused · completeness test"]
    CF --> SK["add-ds2-skills<br/>ARCHIVED 2026-11-15 (branch add-ds2-skills, verify fixes D17)<br/>operator-skills (new main spec) · disposition-packets (merged) · eleven SKILL.md as package data following the pipeline setup → handoff · ds2 skills install/list · ds2 packet items with legacy evidence · a contradicted rule needs a call"]
    SK --> TS["add-tree-sitter-site-finders<br/>ARCHIVED 2026-11-16 (branch claude/sharp-cray-5lp0zj)<br/>site-parsers (new main spec) · decision-site-inventory + operator-skills (deltas) · tree-sitter finders for Java, C#, Go, JS/TS, Ruby (core deps) · routes per language · C, C++, Kotlin on demand via ds2 sites parsers install · D1 supersedes D18 (1)(2)"]
    TS --> CP["add-copilot-cli-skills<br/>APPLIED (branch claude/sharp-cray-5lp0zj)<br/>operator-skills (delta) · one agent-neutral text, the Copilot copy rendered with Copilot CLI's allowed-tools into .github/skills · skills.agent / --agent (default copilot; an existing Claude install stays Claude) · ds2-setup asks the agent · untargeted copies left and reported"]
```

### The skill chain (add-ds2-skills, archived)

Eleven Claude Code skills over the CLI, shipped as package data
(`src/derive_spec_v2/skills/<name>/SKILL.md`) and installed with `ds2 skills install`,
which keeps a hash record in `<dir>/.derive-spec/skills.json` so an untouched copy
upgrades and an edited one is kept (`W_SKILLS_KEPT`). The eight chain skills each name
the next; every question a person answers comes before `propose`, so the answers shape
the first draft. `ds2 packet items` gives the review skill the packet's questions as
data, each with its legacy evidence; a rule the legacy check contradicts needs a call
(it joins the packet with its own label, design D17). Skills call `ds2` (and, for the legacy check, the
run's harness); they write nothing themselves except adapter files and
`derive-spec.yaml` (design D13). `tests/test_skills.py` lints every skill against the
real command tree and finding registry, and checks the chain is unbroken. `ds2 status`'s
`next` knows only the three stages; `ds2-status` maps a run to its skill instead.

```mermaid
flowchart LR
    SU["ds2-setup<br/>doctor · derive-spec.yaml<br/>(only chosen keys)"] --> EX["ds2-extract<br/>extract + group<br/>(paid, confirmed)"]
    EX --> SI["ds2-sites<br/>sites build · triage<br/>per file"]
    SI --> LC["ds2-legacy-check<br/>acts draft · harness<br/>--legacy-only · acts record"]
    SI -. "legacy cannot run" .-> RV
    LC --> RV["ds2-review<br/>packet items → popups<br/>→ packet set"]
    RV --> DR["ds2-draft<br/>propose (and redraft)"]
    DR --> PR["ds2-prepare<br/>parity prepare"]
    PR --> HO["ds2-handoff<br/>handoff export · check"]
    HO --> AP["target: openspec apply<br/>(legacy-port schema)"]
    LC <-.-> AD["ds2-adapters<br/>.derive-spec/parity/adapters/"]
    PR -.-> AD
    ST["ds2-status<br/>state → next skill"] -.-> EX
    TK["ds2-tracker<br/>estate view · watch"]
```

### Skills for Claude Code and GitHub Copilot CLI (add-copilot-cli-skills, applied)

The eleven skills ship once, as the Claude copy; `skills.render(name, agent)` derives
the Copilot copy by replacing only its `allowed-tools` line with the same grants in
Copilot CLI's `Kind(argument)` grammar (`shell(ds2:*)`, `read`, `write(PATH)`).
`ds2 skills install` writes each targeted agent's copy where that agent reads skills —
`.claude/skills/` or `.github/skills/` (Copilot CLI's first location, so it wins over
a `.claude` copy) — into one hash record keyed by path. The text itself names no single
agent ("ask", never "popup"), which the skills lint enforces.

```mermaid
flowchart TD
    CMD["ds2 skills install / list"] --> F{"--agent?"}
    F -- given --> T["targets"]
    F -- no --> K{"skills.agent?"}
    K -- set --> T
    K -- no --> R{"record holds copies?"}
    R -- "yes: those agents" --> W["W_SKILLS_AGENT_UNSET"] --> T
    R -- no --> C["copilot"] --> T
    T --> WR["render + write each targeted copy<br/>(keep-when-edited per path)"]
    T --> NT["other agent's copies: left as they are<br/>W_SKILLS_NOT_TARGETED · list: not-targeted"]
```

### Tree-sitter site finders (add-tree-sitter-site-finders, archived)

`ds2 sites build` now parses Java, C#, Go, JavaScript, TypeScript/TSX and Ruby with
tree-sitter (`sites/grammars.py` registry, `sites/syntax.py` mappings as data); their
grammars are package dependencies (prebuilt abi3 wheels, no compiler). This change's
D1 supersedes parts (1) and (2) of D18 in `add-drafted-acts-and-extraction-guards`:
line patterns are now the fallback, not the finder, for those languages; Python stays
on `ast`, COBOL on patterns, and D18's rejection of shipped write detection stands —
routes are matched by shape (a verb-named call or annotation and a path-shaped string;
Rails routes files need no leading `/`), writes would need types. C, C++ and Kotlin
have mappings and pinned packages that `ds2 sites parsers install` adds into ds2's own
interpreter after `ds2-sites` asks (no new `allowed-tools`). A partly parsed file keeps
its tree (`W_SITES_PARSE_PARTIAL`) unless more than half is unreadable; `sites.json`
records each language's finder and grammar version, and a rebuild whose record differs
warns `W_SITES_FINDER_CHANGED`. A missing, failed or unloadable grammar degrades to the
pattern finder or `uninventoried`, never exit 2.

```mermaid
flowchart LR
    F["mined file"] --> PY{".py?"}
    PY -- yes --> AST["ast<br/>(patterns if it does not parse)"]
    PY -- no --> G{"grammar for the suffix?"}
    G -- "core or installed on-demand" --> L{"loads?"}
    L -- yes --> TS["tree-sitter parse"]
    TS --> H{"unreadable lines<br/>&gt; half the file?"}
    H -- no --> TSS["finder tree-sitter<br/>W_SITES_PARSE_PARTIAL if any"]
    H -- yes --> FB
    L -- no --> FB["patterns if the language has them,<br/>else uninventoried<br/>W_SITES_PARSER_MISSING / _UNUSABLE"]
    G -- none --> PAT{"line patterns?"}
    PAT -- "COBOL" --> P2["finder pattern"]
    PAT -- no --> U["uninventoried<br/>(sites.patterns can cover it)"]
```

### Legacy reference lines in specs (applied and archived — branch `add-legacy-reference-in-specs`, merged by PR)

Each drafted requirement gains one `**Legacy**:` line per key (citation, anchor,
other sightings), written by ds2 from the catalog after the specs call returns.
The grammar lives in `derive_spec_v2/spec_grammar.py` (models and textio imports
only): `legacy_line`, `stamp`, `strip` (its exact inverse), `read_line`, and the
requirement-key grammar reconcile re-exports.
openspec reads bold-label lines as metadata, so the line is outside requirement
text; ds2 strips it from every prompt copy, so no call key moves and a redraft
replays for free; reconcile leaves it out of the compared text and warns
`W_SPEC_CITATION_DRIFT` when a target's line disagrees with its acceptance entry.
An entry edit confined to its `Citation:` line stays `evidence-only` but no longer
warns `W_HANDOFF_SPEC_STALE` (D9): requirement text holds no citation, and the
spec's copy of the range is what the drift check covers.

```mermaid
flowchart LR
    CAT["rule cards<br/>source · anchor · alsoCited"] --> ST["stamp after each<br/>specs draft"]
    DR["specs drafting call"] --> ST --> SPEC["spec.md<br/>**Legacy**: line per key"]
    SPEC -->|"strip"| TP["tasks prompt<br/>(key unchanged)"]
    SPEC --> OV["openspec validate<br/>(metadata, not text)"]
    SPEC -->|"handoff export"| TGT["target spec"]
    TGT --> RC["reconcile<br/>line outside compared text"]
    ACC["tests/acceptance.md<br/>Citation · Also cited"] --> RC
    RC -->|"ranges differ"| W["W_SPEC_CITATION_DRIFT"]
    RC -->|"entry edit beyond Citation:"| SS["W_HANDOFF_SPEC_STALE"]
    RC -.->|"Citation:-only edit"| Q["evidence-only, no stale-spec warning"]
```

### Live extraction tracking (applied — change 5)

The tracker used to see a run only after a stage finished, because the extract
stage held its catalog in memory and wrote `rules_result.json` once, at the end.
Progress is now observable while it happens, with zero runner calls: the extract
stage checkpoints its catalog after every barrier (`partial: true` plus a
`progress` block — phase, round, shards, counts, mined files, calls, cost,
updated-at; no `RULE-NNN` ids and no rendered cards until completion; the stage
status is `running` from the first checkpoint; `E_EXTRACT_PARTIAL` guards group,
packet, and parity), the ladder grows `sighted` (a candidate awaiting its referee)
and `verified` (every confirming rule in a gate-passed change has a
`same`/`meets`/`expected_diff` parity verdict), STATUS.md gains a live-runs
section (phase, counts, cost, last checkpoint, newest journaled call) with the
`W_TRACKER_RUN_STALLED` lint (`--stall-minutes`, default 15), and
`ds2 tracker watch` polls the run files by mtime+size (default 5 s), rewrites a
view only when it differs beyond the banner stamp, prints one delta line per
rebuild, keeps the previous views on a torn read, and exits on interrupt,
`--once`, or `--until-done`. Decisions D1–D8 in the change's design.md.

```mermaid
flowchart LR
    RUN["ds2 run (extract stage)"] -- "every barrier" --> CK[("rules_result.json\npartial + progress")]
    RUN -- "first checkpoint" --> ST[("state.json\nextract: running")]
    RUN -- "every call" --> JL[("journal.jsonl")]
    CK & ST & JL -- "poll: mtime + size" --> W["tracker watch"]
    W -- "changed?" --> B["build_rollup\nladder: discovered → mined → sighted →\nconfirmed → grouped → proposed → verified"]
    B -- "write only when content changed" --> V["STATUS.md · features/ · data/tracker.json"]
    B -- "stages not done,\nno write for N min" --> S["W_TRACKER_RUN_STALLED"]
```

### Target handoff (applied — change 6)

A finished run used to end in an openspec workspace inside the run directory
(`--tools none`, stock `spec-driven`, a `parity:` config key openspec drops), and
every port began by hand-copying it into the modern repo. `ds2 handoff export <run>
--into <target>` now delivers it, with zero runner calls:

- **Export, then freeze.** Every gate-passed change is copied once into
  `<target>/openspec/changes/<id>/` — the target copy is the working copy — and
  the run copy stays byte-for-byte as the baseline (`handoff.json` records a
  sha256 per exported file). `parity prepare` skips exported changes, and
  `--force` on `run`/`extract`/`group`/`propose` over a handed-off run is
  `E_HANDOFF_FROZEN`; re-deriving is a new output directory. Gate-failed
  changes stay workable (`W_HANDOFF_UNEXPORTED`) and export on a later handoff.
- **Two schemas.** Propose keeps drafting under `spec-driven` (prompts and call
  hashes unchanged); handoff re-pins each exported copy's `.openspec.yaml` to
  the bundled `legacy-port` schema (`handoff/schemas/legacy-port/`, forked from
  openspec 1.15.0's `spec-driven`): spec-driven's artifacts plus `parity` →
  `tests/acceptance.md` (requires `specs`), apply requires `tasks` and
  `parity`. Acceptance entries are legacy evidence, requirements are the
  contract, keyed `(RULE-NNN)` / `(<change-id>/h<N>)`; port rules live in the
  schema text, never in the config's global `rules:`, so target-only work on
  the default `spec-driven` sees none.
- **Configured, never clobbered.** `openspec init` runs once (tools from the
  run's runner: claude/codex/gemini/github-copilot, none for custom; profile
  pinned to `core`); `schema`, the port `context`, and the
  `operations.apply|archive.guidance` lists are added only where absent, as
  text, so init's comments survive (`W_HANDOFF_KEPT` for edited keys). The
  schema copy and `INDEX.md` are replaced only while unedited since the last
  handoff; the harness/adapters and `target-architecture.md` are write-once.
- **Linked, not copied.** The run stays the ledger (catalog, dispositions,
  verdicts). A gitignored `<target>/.derive-spec/run.json` points back (run
  path, run id, legacy root — the only file carrying machine-local paths), so
  `ds2 parity status|record .` from the target act on the run; a dangling
  pointer is `E_CONFIG`.
- **Gated.** After writing: openspec ≥ 1.15.0 (`E_OPENSPEC_VERSION`),
  `openspec schema validate legacy-port`, and `openspec validate <id> --strict`
  per export, in the target (`E_GATE_FAILED`, exit 1, files kept). Refusals
  (`E_EXTRACT_PARTIAL`, `E_HANDOFF_UNPREPARED`, `E_HANDOFF_TARGET`) write
  nothing and exit 2. Decisions D1–D12 in the archived change's design.md.

```mermaid
flowchart LR
    subgraph RUN["run dir — gitignored ledger"]
        RC["openspec/changes/&lt;id&gt;/\nspec-driven · frozen baseline"]
        RI["openspec/INDEX.md"]
        RH[".derive-spec/parity/\nharness + adapters"]
        HJ[(".derive-spec/handoff.json\nexports + sha256 per file")]
        LED[("dispositions.json\nparity.json")]
    end
    subgraph TGT["target repo — committed"]
        SKL[".claude/skills/openspec-*\ninit --tools from the runner · --profile core"]
        CFG["openspec/config.yaml\nschema: spec-driven · port context\napply/archive guidance (additive)"]
        TS["openspec/schemas/legacy-port/\nproposal → specs → design → parity → tasks"]
        TC["openspec/changes/&lt;id&gt;/\nschema: legacy-port · working copy"]
        TI["openspec/INDEX.md\ntarget-architecture.md"]
        TH[".derive-spec/parity/\nupgraded while untouched"]
        PTR[(".derive-spec/run.json\ngitignored pointer")]
    end
    RC -- "copy once · re-pin schema ·\nre-stamp acceptance banner" --> TC
    RI -- "replace while unedited" --> TI
    RH -- "absent files · untouched set upgraded" --> TH
    TC -. "baseline hashes" .-> HJ
    HJ -. "--force refused:\nE_HANDOFF_FROZEN" .-> RC
    PTR -- "ds2 parity status · record --stdin ." --> LED
    TS -. "governs port changes" .-> TC
    CFG -. "default for target-only work" .-> NEW["openspec new change add-ci-pipeline\nspec-driven · no port rules"]
    GATE{"schema validate legacy-port\nvalidate --strict per export"}
    TC --> GATE
    GATE -- "fails" --> EG["E_GATE_FAILED · exit 1\nfiles kept"]
```

### Handoff reconciliation (applied — change 7)

After handoff the operator fixes derived changes in place in the target. `ds2
handoff check <run|target>` says what each fix was, with zero runner calls and
nothing written; parity, `packet set`, and the tracker read the same result
(`derive_spec_v2/reconcile.py`, which imports models only):

- **One reader, both sides.** The run's frozen copy and the target copy are read
  by the same readers — `### Requirement:` blocks and `## <KEY> — <name>`
  acceptance entries, whitespace collapsed — so re-wrapping is never an edit.
  Port changes are found by schema (`legacy-port`), active or
  `archive/<date>-<id>`; a change not in `handoff.json` is hand-written (every
  key `added`).
- **Keys pair many-to-one.** A requirement carries one or more keys
  (`(RULE-017, RULE-039)`); a key may span requirements; each key has exactly one
  entry. `E_HANDOFF_KEY` for a requirement without a key, a second entry, a hand
  key borrowed from another change, or a requirement whose evidence is gone.
- **Intent from the file that changed** (grid below); deviations and omissions
  need their `change`/`skip` disposition — `ds2 packet set` records one in one
  command. Edited and added entries' citations are checked against the legacy
  source: `resolved`, or `asserted` (`W_CITATION_UNRESOLVED`); untouched derived
  entries stay `verified`.
- **Parity follows the target.** For a handed-off run the parity set is the
  reconciled keys with scenarios from the target's entries; `parity prepare
  <target>` rewrites only active port changes' `scenarios.json`. Every scenario
  carries a hash, the harness echoes it, `parity record` keeps the hash the
  verdict witnessed, and a mismatch is `W_PARITY_STALE` — the verdict stops
  counting. A pre-hash verdict counts only for an `untouched` key.
- **Adoption.** `handoff export` adopts a derived change it finds already in the
  target but not in the record (a port copied in by hand): only the
  `.openspec.yaml` schema line is rewritten, plus a leading `parity prepare`
  banner in `tests/acceptance.md`, re-stamped as the export banner. A recorded
  export deleted from the target reads as a `removed` port change whose keys are
  refuted (moved, across the target, when another change holds them). `ds2 handoff` is a command group
  (`export`, `check`).
- **The tracker measures extraction.** Handed-off runs climb on reconciled keys
  (refuted keys drop their files back, added keys cover their resolved
  citations, only current verdicts verify); STATUS.md and `tracker.json` carry
  per-run counts per classification and archived port changes; watch also polls
  the record and the target's port change files. Decisions D1–D13 in the
  archived change's design.md.

```mermaid
flowchart TB
    subgraph BASE["run copy — frozen baseline"]
        BR["requirement blocks\n… (KEY) / (KEY, KEY)"]
        BE["acceptance entries\n## KEY — name"]
    end
    subgraph WORK["target copy — working copy (active or archived)"]
        TR["requirement blocks"]
        TE["acceptance entries"]
    end
    BR & TR --> RQ{"requirement\nchanged?"}
    BE & TE --> EN{"entry\nchanged?"}
    RQ & EN --> GRID["neither → untouched · both → correction\nrequirement only → deviation (needs change)\nentry only → evidence-only (W_HANDOFF_SPEC_STALE,\nunless only its Citation: line changed)\nboth removed → refuted · requirement removed → omitted (needs skip)\nnew key or hand-written change → added"]
    TR -. "**Legacy**: lines,\nnot compared" .-> DRIFT{"line ranges =\nentry Citation + Also cited?"}
    TE --> DRIFT
    DRIFT -- "no, or no / foreign key" --> DW["W_SPEC_CITATION_DRIFT"]
    GRID --> TIER["tiers: untouched entry → verified\nedited/added entry → citation check →\nresolved · asserted (W_CITATION_UNRESOLVED)"]
    GRID --> PSET["parity set: reconciled keys,\nscenarios from target entries"]
    PSET --> PREPT["parity prepare &lt;target&gt;\nscenarios.json + hash per scenario"]
    PREPT --> HAR["harness echoes scenarioHash"]
    HAR --> REC["parity record keeps the witnessed hash"]
    REC --> CUR{"hash = today's\nscenario?"}
    CUR -- "yes" --> COUNT["counts toward verified"]
    CUR -- "no" --> STALE["W_PARITY_STALE · does not count"]
    GRID --> TRK["tracker: per-run counts ·\nrefuted drop back · added cover their citations"]
```

### Answer carry-over (applied — change 8)

A re-derived run of the same legacy code gets the old run's answers back, with
zero runner calls. Rule ids are positions and names never repeat across
extractions (0 of 96 on the Flask RealWorld data), but citations do (54 of 96).
So `ds2 packet build <run-B> --carry-from <run-A>` matches rules by citation.

- **Match:** two rules match when they cite the same file and their line ranges
  (each rule's citation plus its other sightings) overlap by at least half the
  lines they span together. The 0.5 threshold is fixed and recorded.
- **Store:** the match table goes in run B's `.derive-spec/carry.json`, so later
  packet builds, ingest, `packet status`, and the tracker read it.
- **Pre-fill:** carried answers come back as packet items, pre-filled only where
  they agree, with both runs' readings side by side. Nothing counts until ingest,
  which stamps `carriedFrom`.
- **Flags:** a handed-off run A's refuted, corrected, and hand-added rules become
  flags. Verdicts stay with run A's port.
- **Guard:** the carry is refused when the source fingerprints differ
  (`E_CARRY_SOURCE_CHANGED`).
- **Redraft:** `ds2 propose <run> --only <slug> --redraft` drafts one change
  again from the current answers, replaying unchanged calls.
- **Tracker:** it names rules `<run-dir>:RULE-NNN` and can retire a run by hand
  (`[[retired]]`).

Decisions D1–D13 are in the change's design.md.

```mermaid
flowchart LR
    subgraph A["run A (frozen or not)"]
        AC[("catalog: rules + citations")]
        AD[("dispositions.json")]
        AT["handoff target\n(refuted / corrected / added)"]
    end
    subgraph B["run B (same source fingerprint)"]
        BC[("catalog: new ids, new names")]
        CJ[(".derive-spec/carry.json\nmatch table")]
        PK["DISPOSITION_PACKET.md\ncarried items: both readings"]
        BD[("dispositions.json\n+ carriedFrom")]
    end
    AC & AD & AT --> M{"same file,\nline overlap >= 0.5"}
    BC --> M
    M -- "matched" --> CJ
    M -- "no home" --> U["W_CARRY_UNMATCHED"]
    CJ --> PK
    PK -- "a person confirms\n(agreement pre-ticked)" --> BD
    BD --> PR["propose drafts with them\n(or propose --only slug --redraft)"]
    CJ -. "carried = a call" .-> TR["packet status · W_PACKET_OPEN · tracker callsNeeded"]
```

### The parity stage (applied)

After propose, deterministic and zero-runner-call: `ds2 parity prepare` writes the
workspace harness (for the declared interface) + six adapter seams, per gate-passed change a
`parity/scenarios.json` (one scenario per rule: act from WHEN, expected from THEN),
a `parity/seed.sql` from the data objects the change's rules consume, and a
`tests/acceptance.md` checklist (language-agnostic — v2 is target-agnostic by
design), plus the numbered `openspec/INDEX.md` (bootstrap leads by construction;
authored edges optional in `analysis/depends.json`; cycles are `E_PLAN_CYCLE`).
`parity record` validates and appends verdicts (`same`/`meets`/`expected_diff`/
`failed`; an `expected_diff` requires a recorded `change` disposition — its note is
the expected difference). `parity status` reports coverage per change
(`W_PARITY_MISSING`) and the first implementable change. Execution — stacks,
logins, align — stays with the project's runtime through the adapter seams. The
tracker joins verdicts onto items (per-item `parityVerdicts`, per-feature
`parityDecided` column).

### The parity harness (applied — change 9)

`ds2 parity prepare --interface http|state` declares what the harness compares
(`parity.interface` in the workspace config; a target that declares nothing uses
its run's). The generated harness (`parity/templates.py`, stdlib only) calls six
adapter seams, re-seeds both systems before every scenario, acts on legacy then
modernized, and applies one verdict rule: a difference needs a reason.

```mermaid
flowchart TD
    H["python harness.py &lt;change-dir&gt;<br/>[--scenario KEY] [--run-id ID]"] --> IN["parity/scenarios.json + seed.sql<br/>adapters/: act · align · read_db · checks · deliberate · normalize"]
    IN -- "http" --> CL["one client per side<br/>DS2_PARITY_LEGACY_URL · DS2_PARITY_MODERN_URL · probed"]
    IN -- "state" --> AL
    CL --> AL
    AL["align(legacy, seed) · align(modernized, seed)"] --> AC["perform(client, legacy, scenario) → perform(client, modernized, scenario)<br/>cookies cleared · responses kept under http"]
    AC --> RD["read(legacy) · read(modernized)<br/>raw outcome per side: {responses, state}"]
    RD --> D1{"DIFFS[key]?"}
    D1 -- "yes" --> ED["expected_diff when it passes<br/>else failed"]
    D1 -- "no" --> C1{"CHECKS[key] rejects?"}
    C1 -- "yes" --> F1["failed: the check's reason"]
    C1 -- "no" --> N{"equal after normalizing?<br/>&lt;ts&gt; · bcrypt cost · &lt;jwt&gt; · VOLATILE_KEYS"}
    N -- "yes" --> SAME["same"]
    N -- "no, a check accepted" --> MEETS["meets"]
    N -- "no, no check" --> F2["failed: first difference<br/>state before responses"]
    SAME & MEETS & ED & F1 & F2 --> NEXT{"more scenarios?"}
    NEXT -- "yes: re-seed" --> AL
    NEXT -- "no" --> OUT["stdout: {verdicts} · stderr: summary<br/>exit 0 none failed · 1 some failed"]
    IN -. "setup error: unfilled seam · missing or unreachable URL ·<br/>unreadable file · adapter raised" .-> E2["exit 2 · stdout empty"]
```

The set (harness + the shipped adapter names) is upgraded only while untouched;
`SHIPPED_DIGESTS` lists every text ds2 ever wrote there (never remove an entry).
Prepare (run or target) and `handoff export` share `install_harness`.

```mermaid
flowchart LR
    P["parity prepare (run or target)<br/>handoff export"] --> Q{"every file in the set<br/>(harness + shipped adapter names)<br/>a text ds2 shipped?"}
    Q -- "yes" --> UP["replace with the current templates<br/>for the workspace's interface"]
    Q -- "no" --> K["keep the whole set"]
    K --> W{"harness = current template<br/>for the interface?"}
    W -- "yes" --> OK["no warning<br/>(filled adapters are normal use)"]
    W -- "no" --> WARN["W_PARITY_HARNESS_KEPT<br/>prepare exits 1 · handoff exit unchanged"]
    P --> ABS["absent files written<br/>(handoff: from the run only when its set was edited)"]
    I["interface: --interface flag › own config ›<br/>run's config (target only) › state"] -.-> Q
```

### The extraction tracker (applied)

Estate-scoped coverage, derived across runs with zero runner calls: the
tracker home (`derived-specs/tracker/`, configured by one hand-edited
`tracker.toml`) discovers runs as sibling directories and joins each one's
shard lists, confirmed-rule citations, groups, and gate-passed changes onto the
vendored source walk's inventory. Every minable file gets a ladder rung —
`discovered → mined → confirmed → grouped → proposed` — rendered into
bannered `STATUS.md`, per-feature pages, and `data/tracker.json`; the health
lint flags unassigned items, stale selections/exclusions, and sign-offs older
than the runs touching their feature.

### The disposition packet loop (applied)

Optional product steering between grouping and proposing, with zero runner
calls. `packet build` generates a marker-driven questionnaire over exactly the
rules that need a person — deterministic labels derived from recorded state
(`suspectedDefect` → "possible legacy bug"; below-High confidence → "confirm
as described"; unjudged P0s → "the P0 panel did not judge this rule"), clean
rules only through a per-group bulk keep-all question. `packet ingest`
validates the marker grammar (`E_PACKET_*` on tampering, unknown ids, multiple
answers, bare change/skip) and records answers word for word into the run's
append-only `.derive-spec/dispositions.json` (latest wins, run-scoped ids).
`propose` follows: `skip` leaves requirements and lands in the proposal's
out-of-scope with its reason; `change` seeds a design decision without
rewriting the requirement; `not-sure` becomes a spec-affecting Open Question;
every disposition lands on the trace sidecar. No store, no block — the
pipeline stays keep-by-default and `W_PACKET_OPEN` records what nobody decided.
The tracker joins the stores onto items (per-item `dispositions` keys, per-feature
`callsNeeded`/`decided` columns).

The 2026-10-26/11-03 series is complete: tracker, dispositions, and parity are
applied and shipped as `ds2` commands; change 5 (live extraction tracking,
2026-11-04) is applied on top.

### Test-first port closure (applied — change 11)

A port change closes on two kinds of evidence. The parity harness is the black-box
check across both systems; the **test-plan ledger** (`tests/test-plan.md`) is the
target's own tests, one row per spec scenario of every keyed requirement, filled
before the code and proven by the command that passed. OpenSpec gates only on file
existence, so the ledger is an artifact in `apply.requires` (apply is not ready
without it) and `ds2 parity status` is the mechanical gate for both.

```mermaid
flowchart LR
    SPEC["specs/**/spec.md<br/>### Requirement … (RULE-NNN)<br/>#### Scenario: …"] -- "ds2 parity prepare<br/>(generate + merge, zero calls)" --> LEDGER["tests/test-plan.md<br/>Key · Requirement · Scenario │ Test file · Test name · State · Proof<br/>ds2 owns the left; the implementer the right"]
    ACC["tests/acceptance.md<br/>Citation · Anchor · Also cited"] -- "read the legacy code" --> IMPL["implement (per key):<br/>tests red → code → green + proof"]
    LEDGER --> IMPL
    IMPL -- "python harness.py → ds2 parity record" --> VERD[".derive-spec/parity.json<br/>verdicts with scenarioHash"]
    IMPL -- "State green/n-a + Proof" --> LEDGER
    VERD --> STATUS["ds2 parity status<br/>missing/stale verdicts · open rows<br/>closed = both zero"]
    LEDGER --> STATUS
    STATUS -- "closed: true" --> VERIFY["tests/verify.md (verify artifact)<br/>harness run · status · full suite · DECISION: PASS"]
```

- **Ledger rules.** A row is identified by (Key, Scenario). Generated rows are
  `red` with empty implementer cells; a re-prepare keeps every filled cell, appends new
  scenarios red, and keeps a filled row whose scenario vanished as *orphaned*
  (`W_TESTPLAN_ORPHAN`, counted neither way). A row is *proven* only as `green` or `n/a`
  **with** a Proof command; ds2 never runs it. Open rows and keys with no row warn
  `W_TESTPLAN_OPEN`; an unparseable ledger is `E_TESTPLAN` (status exits 2, prepare keeps
  the file). The exported ledger is write-once like the rest of the change; a v1 target
  gains one from `ds2 parity prepare <target>`.
- **Pointers.** `sourceSnapshot.commit`/`dirty` record the legacy repo's git HEAD at run
  start (best-effort, never a finding); `run.json` carries it as `legacyCommit`, and
  `handoff check` resolves a citation the working tree fails against that commit
  (`resolvedAt: commit`). Rule cards carry an `anchor` (extractor-supplied, referee-
  correctable) and acceptance entries `Anchor:` / `Also cited:` lines — read onto the
  entry, outside the compared text and the scenario hash, so adding them is not an edit
  and no verdict goes stale. A failed verdict's line names the citation and anchor.
- **Schema v2.** `legacy-port` gains `test-plan` (requires specs + parity, in
  `apply.requires`) and `verify` (requires tasks + test-plan, after apply, ends
  `DECISION: PASS|FAIL`); the apply instruction is per key: read citation → tests red →
  implement → green + proof → harness → record. openspec's config accepts only
  `operations.apply|archive`, so verification is an artifact, not guidance. ds2's own
  `tasks.md` drafts are test-first per key (`artifact_tasks.md`, `DEFAULT_RULES`); the
  extractor, lens, referee and tasks prompts re-keyed once.


### Trimmed extraction checks (applied and archived — change 12)

Measured on the two complete Flask runs, the P0 panel was 31% of the whole run and
most of it redundant: 17 per-rule compliance sessions for one text classification, and
fidelity reads on rules compliance had already demoted. The panel is now one batched
compliance call (no fidelity vote) followed by fidelity only for survivors; the referee
and fidelity cards carry the cited lines (±3, numbered, inside the fence) so the judges
answer from the prompt; a multi-citation `source` and a missing `smeQuestion` are coerced
instead of costing a re-mining repair; every repair's schema errors are journaled
(`repairs`) and the report shows calls/replays/repairs/cost per template, so the next
real run measures the effect. New runs only: the panel and referee keys changed; a run
stopped mid-panel warns `W_PANEL_REKEYED` once and re-runs it. Decisions D1–D11 in the
archived change.


### Drafted acts, legacy evidence and the site inventory (applied and archived — change 13)

The parity harness executes one edge of the triangle rule ↔ legacy ↔ port: legacy against
the port. It never asks whether legacy does what a rule says, whether an act reached the
code its rule cites, or what the uncited code decides. This change adds those three
answers, all optional: a run that never calls `ds2 acts draft` or `ds2 sites build`
behaves exactly as before.

```mermaid
flowchart TD
    CAT["analysis/rules_result.json<br/>confirmed rule cards + cited lines"] --> DRAFT["ds2 acts draft<br/>one read-only journaled call per 6 rules<br/>(prompts/draft_acts.md)"]
    DRAFT --> CHECK{"mechanical checks, per act<br/>paths relative · references provided · literal expected values<br/>mutation matches a cited line"}
    CHECK -- "fails" --> WARN["W_ACT_REJECTED / W_ACT_MUTANT_DROPPED<br/>W_ACT_HAND / W_ACT_MISSING"]
    CHECK -- "passes" --> STORE["analysis/acts.json<br/>steps · captures · expect · params + cases · mutation"]
    STORE --> SET["analysis/legacy-check/parity/<br/>scenarios.json · acts.json · seed.sql"]
    STORE --> PREP["ds2 parity prepare<br/>openspec/changes/ID/parity/acts.json"]
    DRAFT --> RC["draft_reset call<br/>tables kept only as identifiers found in the mined source"]
    RC --> RJ["analysis/reset.json"]
    RJ --> GEN["adapters/align.py, generated for PostgreSQL<br/>needs parity.legacyDatabase · URL only from DS2_PARITY_LEGACY_DB<br/>replaced only while untouched (generated.json)"]
    GEN --> H
    SET --> H["harness.py (run by the project)<br/>.derive-spec/parity/ + adapters"]
    PREP --> H
    H -- "--legacy-only" --> LEG["legacy: holds / contradicts / unchecked / broken"]
    H -- "--coverage + trace.py" --> COV["coverage: executed lines of cited files"]
    H -- "--mutants + mutate.py<br/>DS2_PARITY_LEGACY_SRC" --> MUT["mutation: killed / survived / invalid"]
    H -- "both systems" --> VER["verdicts: same / meets / expected_diff / failed"]
    LEG --> REC["ds2 acts record --stdin"]
    COV --> REC
    MUT --> REC
    REC --> EV[".derive-spec/evidence.json<br/>current while scenario hash and act hash match"]
    VER --> PR["ds2 parity record --stdin<br/>.derive-spec/parity.json"]
    EV --> ST["ds2 acts status · ds2 parity status (evidence block)<br/>report · tracker Witnessed column<br/>guards warn, closed is unchanged"]
    PR --> ST
```

- **The act is data** (`models/acts.py`): 1–12 HTTP steps with captures and `{{name}}`
  references, the compared responses, up to 8 expectations restating the THEN, optional
  parameters with up to 6 drafted input cases, and one exact-text mutation of a cited
  line. `acts/pipeline.py` drafts it through `run_keyed` (template `draft_acts`, phase
  `acts`); `acts/checks.py` drops an act whose path could leave the system and a
  mutation that does not match the cited source. Never part of `ds2 run`.
- **One harness text carries every mode** (`parity/templates.py`): it interprets drafted
  acts on both systems for the parity verdict (a key in `act.py`'s `OVERRIDES` stays
  by hand), runs every case, and with `--legacy-only`, `--coverage`, `--mutants` prints
  evidence instead of verdicts. Under `--mutants` it patches one line under
  `DS2_PARITY_LEGACY_SRC`, reloads through `mutate.py`, and restores and verifies the
  file. ds2 itself never runs legacy.
- **Evidence** (`models/evidence.py`, `acts/evidence.py`) is keyed by rule key and kind,
  not by change: it exists before propose and stays current after it. ds2 decides
  `reached`/`missed` from the citation when a coverage entry is recorded. For a
  handed-off run the current act is the target's `parity/acts.json` entry.

```mermaid
flowchart LR
    MINED["files the run mined<br/>shard list + progress.minedFiles"] --> FIND{"finder"}
    FIND -- "Python that parses" --> AST["ast: branch · raise · route"]
    FIND -- "COBOL · Java · C# · JS/TS · Go<br/>Python that does not parse" --> PAT["line patterns: branch · raise"]
    FIND -- "config sites.patterns" --> CFG["project patterns: any kind, incl. write"]
    FIND -- "no finder" --> UN["uninventoried<br/>W_SITES_UNINVENTORIED"]
    AST --> INV["ds2 sites build<br/>analysis/sites.json"]
    PAT --> INV
    CFG --> INV
    INV --> JOIN{"line in a confirmed rule's<br/>citation or other sighting?"}
    JOIN -- "yes" --> CITED["cited"]
    JOIN -- "no" --> SEL{"covered by a recorded selector?<br/>.derive-spec/site-dispositions.json"}
    SEL -- "not-a-rule" --> NAR["not-a-rule"]
    SEL -- "none, or withdrawn" --> OPEN["open<br/>W_SITES_OPEN"]
    SETCMD["ds2 sites set SELECTOR not-a-rule --note"] --> SEL
    CITED --> STAT["ds2 sites status · report · ds2 status<br/>tracker Sites column"]
    NAR --> STAT
    OPEN --> STAT
```

- **The inventory** (`sites/`, `models/sites.py`) is deterministic and outside every
  prompt: zero runner calls, no journal entry. It refuses a legacy tree whose
  fingerprint differs from the run's (`E_SITES_SOURCE_CHANGED`), because line numbers
  must be the citations'. Parsed Python is exact; other languages are line patterns and
  say so per site (`finder`).
- **Report, status, tracker.** `render_report(acts=, sites=)` and `ds2 status` read the
  stores at render time and add nothing when a store is absent. The tracker adds
  Witnessed and Sites **columns** (not rungs: evidence is optional and independent of
  the ladder), per-item `legacyEvidence` and `sites`, and four watch signals.

- **The port loop checks legacy first** (D22, D23). The legacy-port apply instruction and
  `APPLY_GUIDANCE` run the legacy-only check before any test of a key: `contradicts`
  stops the key (correct the acceptance entry and requirement, or record `not-sure`);
  `broken`/`missed` send the agent to fix the act. `parity_status` skips a change with a
  current `contradicts` as `next` and lists it under `held`; `closed` is untouched.

Decisions D1–D24 in the archived change (`openspec/changes/archive/2026-11-10-add-drafted-acts-and-extraction-guards/design.md`).

### The database reset and two more act checks (applied and archived — change 14)

Run 4 of the Flask estate (2026-11-10) was the first run of drafted acts against real
legacy. It needed a hand-written reset (without one, 10 of 53 rules broke on their own
leftovers), no state reader at all, and it exposed two act mistakes a mechanical check
could have caught.

- **Draft-time checks** (`acts/checks.py`): a `{{name}}` must be a declared parameter
  or captured by an earlier step; expected values may not contain `{{`. They run on the
  journaled replies too, so an older run is re-checked by its next draft for free.
- **The reader is optional** under `--legacy-only` when no act being run reads
  `state.*`; parity mode still requires it.
- **The reset**: `ds2 acts draft` drafts the tables (`acts/reset.py`, template
  `draft_reset`) into `analysis/reset.json`; the workspace declares the database each
  side may touch (`parity.legacyDatabase` / `modernDatabase`, flags on `acts draft` and
  `parity prepare`); `parity.install_reset` writes `adapters/align.py` from
  `templates.reset_adapter`, recording its digest in `.derive-spec/parity/generated.json`
  so an untouched copy is ds2's (regenerated, never reset to the stub, not an edit) and
  an edited one is the operator's. A run not yet proposed gets a parity-only
  `openspec/config.yaml`; propose's init now keys on `openspec/changes/`.

Decisions D1–D12 in the archived change (`openspec/changes/archive/2026-11-10-add-database-reset-and-act-checks/design.md`); D12 lists the verification fixes.

### Every setting from derive-spec.yaml (archived — add-config-for-every-cli-option)

Every command except `version` reads one config file and resolves each option the same
way. `cli.CONFIG_KEYS` maps (command, parameter) to a dotted key; `cli.settings` returns
the flag when given, else the config's value at that key (the file's, or the model
default — `config.py` now carries the defaults the options used to). `_prepare` keeps
resolving runner, model, target, pattern, source and output for the stage commands,
adding a recorded run's own values (D12, D27). Every config model is
`extra="forbid"`: an unknown key, including `run.force` or `propose.redraft`, is
`E_CONFIG` naming the file and the dotted key. `cli.COMMAND_LINE_ONLY` records the
arguments with no key and why; `tests/test_cli_config.py` walks the typer tree and fails
on an option that is in neither list. A run records only its run settings
(`Config.recorded()`), so its state is what it was before the command sections existed.
Settled at verify (D10):
- `load_config` anchors a relative path key (`config.PATH_KEYS`) at the file's directory; a flag's path stays relative to the working directory.
- A typed `--force` wins over the file's `run.resume` (`cli._resume_with`).
- `--redraft` needs `--only` typed on the command line.
- `--stall-minutes` and `--interval` get their keys' "greater than 0" rule (`config.POSITIVE_KEYS`).

```mermaid
flowchart TD
    CMD["ds2 &lt;command&gt; [run dir] [flags]"] --> FIND{"--config given?"}
    FIND -- yes --> LOAD["load_config(file)<br/>relative paths anchored at the file's dir"]
    FIND -- no --> NEAR["nearest derive-spec.yaml<br/>at or above the cwd, else defaults"] --> LOAD
    LOAD -- "not YAML · wrong shape · unknown key" --> E2["E_CONFIG, exit 2<br/>file + dotted key, nothing written"]
    LOAD --> SET["settings(command, flags, cfg)<br/>flag › file › default, per CONFIG_KEYS"]
    SET --> JSON["--json/--no-json › output.json"]
    SET --> DIR{"run dir given?"}
    DIR -- no --> OUT["output_dir (tracker init: source;<br/>handoff export --into: handoff.into)"]
    OUT -- "none" --> E3["E_CONFIG, exit 2<br/>names the argument and the key"]
    SET --> DECL["parity.interface / legacy_database / modern_database"]
    DECL --> WS["resolve_interface · resolve_databases<br/>recorded in openspec/config.yaml,<br/>E_CONFIG on a contradiction"]
    SET --> PREP["stage commands: _prepare<br/>runner · model · target · pattern<br/>(a recorded run keeps its own unless asked)"]
```
