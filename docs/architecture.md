# derive-spec architecture

derive-spec turns a legacy Spring codebase into OpenSpec specs filed by Spring Modulith module and
feature package, with every requirement traceable to code. Deterministic analysis does the parsing,
flow tracing and placement. The host coding agent only drafts schema-shaped statements, and the CLI
rejects anything it cannot ground.

## Components

```mermaid
flowchart LR
  subgraph source["Source repo (legacy Spring app, e.g. ncr-dev)"]
    src["Java · XML · views · SQL"]
  end

  subgraph target["Target repo = workspace (Spring Modulith, e.g. tsca-api)"]
    mods["@ApplicationModule<br/>package-info.java"]
    cfg["derive-spec.yaml<br/>source_root · target_root"]
    amap["architecture-map.yaml<br/>(human-owned)"]
    state[".derive-spec/<br/>index, bundles, statements, ledger"]
    out["openspec/changes · specs<br/>traceability/ · reports/"]
  end

  subgraph cli["derive-spec CLI (Python)"]
    doctor["doctor"]
    configure["configure"]
    importer["archmap import"]
    graphcmd["graph<br/>(joern runner)"]
    ctx["context"]
    submit["submit + verify"]
    render["render + gate"]
    init["init<br/>(agent integrations)"]
  end

  joern[["Joern<br/>javasrc2cpg + export_all.sc"]]
  openspec[["openspec validate --strict"]]
  agent(["Host agent<br/>Claude Code · Copilot CLI · Codex"])

  configure --> cfg
  mods --> importer --> amap
  src --> graphcmd --> joern --> state
  src -.->|cited lines| ctx
  src -.->|cited lines| submit
  amap --> ctx
  state --> ctx --> agent
  agent -- "draft JSON (stdin)" --> submit --> state
  state --> render --> out
  render --> openspec
  init -- "skills + subagents" --> agent
```

## Pipeline stages

```mermaid
flowchart TD
  A["graph: parse once, export index JSON"] --> B["assign: entry/class → module/feature package"]
  B --> C["context: bounded bundle per entry point"]
  C --> D["agent drafts statements"]
  D --> E{"submit: schema + verifier"}
  E -- "findings" --> D
  E -- "verified" --> F["judge (Ollama System One: nimble by default) — verdict, quality, priority"]
  F --> R["referee (host-agent subagents, one fresh brief each) + P0 panel (2 per P0) → referee record"]
  R --> K["fold candidates → fold (agent decides) → review (human marks)"]
  K --> G["render OpenSpec + traceability · metrics"]
  G --> H{"openspec validate --strict"}
  H -- "issues" --> D
  H -- "pass" --> I["handoff: label vs target repo (added/modified/satisfied) → tasks.md"]
```

### What each stage produces — and why the rewrite cares

Every stage emits one durable artifact, and each artifact is the *input contract* of a later stage. Nothing
downstream trusts prose: consumers read the previous stage's machine-checked output.

```mermaid
flowchart LR
  subgraph analysis["Analyze legacy (Joern + extractors)"]
    index["index.json<br/>symbols · 834 entry points · 49k edges<br/>(ncr-dev only)"]
  end
  subgraph intend["Pin the intent (human)"]
    amap2["architecture-map.yaml<br/>modules · fps · purposes"]:::human
    assign["assignment.json<br/>entry → module/fp (auto + reviewed)"]
  end
  subgraph capture["Capture behavior (agent + verifier)"]
    bund["context bundle<br/>bounded, citable code slice"]
    stmts["statements + ledger<br/>SHALL-requirements, citations,<br/>gaps instead of guesses"]
    verdicts["judge verdicts + review marks<br/>(local model screens, human decides)"]
  end
  subgraph port["Port (target repo)"]
    change["openspec/changes/derive-m-fp/<br/>spec.md + traceability + tasks.md"]
    goal["tsca-api implements the tasks;<br/>ApplicationModules.verify() green"]:::goal
  end

  analysis --> intend --> capture --> port
  index --> assign
  amap2 --> bund
  index --> bund --> stmts --> verdicts --> change --> goal
  classDef human fill:#eef4ff,stroke:#446;
  classDef goal fill:#eaf7ea,stroke:#353,stroke-width:2px;
```

| Stage | Key output | Feeds | Why it matters for legacy → modernized |
| --- | --- | --- | --- |
| `graph` | `index.json` — every symbol, entry point, edge across Java/XML/views/SQL/ETL | assign, context, refresh | One honest map of *everything* the legacy app does — no behavior hides in a layer nobody reads. |
| `archmap import` + curation | `architecture-map.yaml` — modules, feature packages, curated purposes | assignments, placement checks, id prefixes, bundle purposes | The rewrite's intended structure becomes the enforceable filing system: every behavior must land in a real target package or a human-approved proposal. |
| `assign` | `assignment.json` (+ `clusters.md` cross-check) | context builds, placement | Answers "where does this behavior live in the rewrite?" *before* any spec is written — wrong homes are caught while cheap. |
| `context build` | context bundle (text render, citable coverage) | the drafting agent | The agent sees only the code it may cite; bundle size bounds the blast radius of any drafting mistake. |
| `submit` | verified statements + append-only ledger + `submissions.jsonl` | judge, review, render, metrics | Legacy behavior becomes structured, testable requirements with mechanical proof of grounding — the corpus the rewrite is built from. |
| `judge` + `review` | verdicts, quality labels, the judge's priority suggestion, review marks and a person's priority on the ledger | render (status), metrics, humans | A cheap local model screens semantics at scale; humans spend their time where the model is unsure (the queue is ranked by flag, then P0 first). |
| `referee` | per-statement referee verdicts and two P0-panel answers per P0, each tied to the statement's `check` | review queue, `proposal check` (`P_CONTRACT_DISPUTED`), facts, sidecar | A strong model in a fresh context reads the cited code the way a reviewer would — catching what grounding and the small judge cannot: code that is cited correctly but does something else. |
| `fold` | folded statements retired with `folded_into`; the kept one absorbs their gaps and defects | proposal plan (`E_PLAN_GAPS`), facts | Shared behavior drafted from several entry points is specified once, without losing a question any copy raised. |
| `render --gate` | OpenSpec change `derive-<module>-<fp>` + sha256-pinned traceability | openspec validate; implementers | The porting contract in tsca-api's own native format, validated by the target repo's own tool — every requirement traceable to the exact legacy lines. |
| `handoff` | per-requirement verdicts (added/modified/satisfied) + `tasks.md` | implementers in tsca-api | Each scenario becomes an implementation task with the repo's verify step; existing target behavior is credited, not re-implemented blindly. |
| `refresh` | re-anchored or stale evidence | store health | When legacy code moves, statements move with it — or go stale instead of silently lying. |
| `metrics` | accept rates, finding histograms, judge distribution | the operator | Each pilot run has targets to beat; regressions show up as numbers, not vibes. |

The end goal of the chain: tsca-api implements `tasks.md` while `ApplicationModules.verify()` stays green —
and every implemented task traces back through a reviewed requirement to cited legacy code.

### A day in the life (who does what)

```mermaid
sequenceDiagram
  autonumber
  actor H as Human (owns the map + review)
  participant A as Host agent (Claude · Copilot · Codex)
  participant C as derive-spec CLI
  participant Jn as Joern
  participant Jd as Ollama judge (nimble)
  participant O as openspec validate

  H->>C: doctor, then configure (source root + target root)
  C->>Jn: graph (java + js frontends, then the extractors)
  Jn-->>C: raw JSON merged into index.json (symbols, entry points, edges)
  H->>C: archmap import, then curate domain text + purposes
  H->>C: assign suggest (autos applied) or assign set
  loop per entry point
    A->>C: context build the entry, read it with context show
    A->>C: submit statements: dry-run first, then the real submit
    C-->>A: accepted ids, or findings to fix and resubmit
    Note over A,C: gaps recorded where the code cannot answer
  end
  C->>Jd: judge each verified statement (verdict + support score)
  Jd-->>C: supported | partially_supported | unsupported | contradicted
  A->>H: review list (judged-unsupported first)
  H->>C: review set: accepted / needs-edits / rejected, with name
  A->>C: render the change and run the gate
  C->>O: strict validation of the rendered change
  O-->>A: pass, or findings routed back to drafting
  loop per statement (handoff, run in the target repo)
    A->>C: handoff plan, compare with the target code
    A->>C: handoff record: added / modified / satisfied (+ target evidence)
  end
  A->>C: handoff tasks → tasks.md (one per scenario + the repo's verify command)
  H->>H: implement the tasks, keeping ApplicationModules.verify() green
```

## Implementation status

| Phase | Scope | State |
| --- | --- | --- |
| 0 | Bootstrap: CLI skeleton, packaged schemas, `doctor` | done |
| 1 | Fixture app, Joern spike, multi-layer extractors, core verifier, statement store | done |
| 2 | Render (change/baseline), traceability sidecars, openspec gate, agent experiment | done |
| 3 | `graph` command (all layers), cross-layer linker, real-code smoke test on ncr-dev | done |
| 4 | Context bundles, submit loop, refresh, archmap import, assignment | done |
| 5 | Agent integration (`init` for claude, copilot, codex) + skills + MVP exit run | done |
| 6 | Automatic assignment (BM25/affinity/tables/target), Louvain cross-check, analyze skill | done |
| pilot 1 | 4 real ncr-dev entry points → tsca-api `casemanagement/assignment` (see "Pilot 1") | done |
| pilot-1 fixes | bundle text rendering, budget order, grounding links, dry-run, purpose precedence, overlap dedup, scorer calibration | done |
| 7 | Deeper Spring semantics (Qualifier/Primary/Profile + class-hierarchy pruning, events, Activiti delegates, Spring Data/QueryDSL sinks) + `W_FLOW_UNPROVEN` | done |
| 8 | Judge (local Ollama System One model), review marks + queue, metrics | done |
| 9 | Hand-off skill + plan/record/tasks/report against the target repo | done |
| 10 | Plugin marketplace manifest, README, doctor dependency check | done |
| 11 | Pilot 2 on a full ncr-dev area with the fixed tooling + metrics targets | done |
| 12 | Bundle v3 unknowns + path confidence, computed statement basis, absence claims (`W_ABSENCE_*`) | done; archived 2026-10-22 (main specs in `openspec/specs/`) |
| 13 | Statement priority (P0/P1/P2), draft-only rule cards, the Behavior Contract, `W_EVIDENCE_COMMENT_ONLY` (from the code-modernization plugin comparison) | done; archived 2026-10-24 (main specs in `openspec/specs/`) |
| 14 | Host-agent citation referee + P0 panel, duplicate folding, the judge priority question | done; archived 2026-11-03 (main specs `statement-referee`, `statement-folding`, `judge-priority`, `behavior-contract`) |
| 15 | Single-repo mode: `output_dir` config + deliverables/state split, the `derive-spec-setup` skill | done; archived 2026-11-03 (main specs `output-directory`, `project-setup`) |

### Pilot 2 (2026-10-14): AssignmentController core, fixed toolchain + local judge

Five further `AssignmentController` entry points (3.9k–60k char bundles, incl. a 1,647-method reachability
fan-out) were drafted on the pilot-1 tooling fixes: **39 statements (CASE-057–095), 0 grounding rejections
again**, every real submit preceded by a dry-run; ~10.5k tokens/statement. The judge (local nimble) covered
all 95 statements: 69 supported, 25 partially, 1 unsupported (a negative/absence requirement — correctly
flagged for human review), 0 contradicted. Render gate green. Detailed report (quotes legacy behavior) stays
local: pilot workspace `reports/pilot-2026-10-14-pilot2.md`. Metric targets for the next pilot: accept rate
≥90% with 0 grounding rejections, ≤12k tokens/statement, dry-run before every real submit, 0 contradicted,
gate green.

**Pilot measurement (2026-10-22, change `add-statement-basis-and-bundle-unknowns`, tasks 5.2/5.3).** The nine
pilot entry points rebuilt as v3 bundles (4–1,881 methods): CLI build 1.5–2.0 s each, ~1.2 s of it index load;
the best-path search took ≤0.34 s, so the shallowest-path fallback is not needed. Unknowns per bundle: 0 on four
entries, 1–3 depth-limit on two, 51 stubs + 2 depth-limit on one, and 1,725 / 1,963 on the two big fan-outs
(64 omitted edges = 4 call sites × 16 unwired candidates, 1,601 / 1,856 stubs, 60 / 43 depth-limit).
A fix during the run stopped counting depth-limit methods whose callees the bundle already shows (22 of 131,
17%). The `## unknowns` text adds 95 B–5.7 kB per bundle, ≈38 tokens/statement on average and ≈157 on the
worst entry, so ~10.7k against the 12k target. Basis of the 94 live CASE statements re-evaluated on the new
bundles: 94 direct, 0 inferred (no false alarms to grade; of the 2 uncertain call sites in the bundles, both on
uncited accessors, 1 is a false alarm). Review queue: CASE-013 still listed (94 of 219, rank 3), order
unchanged because every stored basis is `unmeasured`. Decision 8 stays "basis not rendered". Local report:
pilot workspace `reports/pilot-basis-2026-10-22.md`.

**Priority and rule cards on the pilot (2026-10-24).** All three finished packages re-rendered on the new tool:
0 errors each, and the only new finding is `P_PRIORITY_UNRATED` (94, 62 and 63 statements: the 219 drafted before
priority existed). proposal.md and design.md came out byte-identical (no P0 and no cards yet, so no Behavior
Contract or Rule Details), and each gate passed 1/1.

**Referee and folding on the pilot (2026-10-25, read-only).** `referee briefs` for casemanagement/assignment: 94
referee briefs and no panel briefs, because nothing is P0 yet. A brief holds a median of 49.5 code lines (max 176).
Of the evidence ranges, 118 were shown as whole methods, 66 by structure and 25 as plain context. Fold candidates
across the whole pilot: with "any overlap" the grouping chained a shared 10-line message builder into groups of
33 and 23 statements (140 pairs). With the ≥ 50% shared-lines rule there are 30 groups and 68 pairs, the largest
group has 7 members, and 2 groups span packages. All three packages still have 0 errors in `proposal check`, and
the only new finding is `P_REFEREE_MISSING`.

### Next: REA-derived ideas (not yet proposed)

From a comparison of derive-spec with REA (`morluto/rea`, a TypeScript reverse-engineering MCP). REA's own
skill says to skip it when full source is available, so what transfers is mostly design discipline plus
runtime observation. Its first idea, separating observed from inferred evidence and treating missing
coverage as unknown, became phase 12.

In suggested order:
1. Gap registry: stable IDs from question, domain and scope; revisions; `depends-on` and `contradicts` links; resolution needs qualifying evidence. It would dedupe gaps across entry points and replace the `prior_gaps` workaround. It also addresses pilot finding #6 (shared behavior re-specified per entry point).
2. Obligation-based hand-off closure: each scenario becomes an obligation that closes only when a tagged tsca-api test passes. Replaces agent-judged `satisfied` labels.
3. Runtime observation as an evidence kind: use REA's browser scenario capture and HAR `api-surface` view against a running legacy test environment. Compare entry points hit versus indexed, and diff old versus new behavior after porting. Needs a running legacy app with test data.
4. Cheaper wins: `init --dry-run --json` with backups, a `doctor` check for stale installed skills, a `metadata.version` on skills, splitting skills into `references/`, a token-measurement harness in the style of REA's `experiments/analysis-efficiency` (bytes saved did not mean tokens saved there), and possibly an MCP surface later.
5. Not worth taking: REA's binary providers, process-supervision lifecycle code and the large domain layer. REA is MIT-licensed; its README names `morluto/rea` as the official source, so check provenance before copying code.

Separately, from the 2026-10-26 exploration (port-tracker pattern at `~/programs/ncr-port`): the setup
change above is change 1 of 3. **Change 2** is an extraction tracker — a shipped template plus a
deterministic `tracker build` rollup over `.derive-spec/` state (assignments → ledger → judge → review →
proposals), a hand-edited `tracker.toml` per project, and an inventory-extractor SDK (fixed item schema;
Spring built in; projects plug in PL/SQL, Kettle, Drools, batch). **Change 3** is disposition packets —
per-slice (between judge and proposal) plus repo-wide, with keep/change/skip/not-sure per business rule,
a new dispositions store separate from review marks, skip rendered as auditable out-of-scope, change
feeding proposal decisions, and not-sure feeding deferred questions.

### Referee and folding (phase 14)

```mermaid
flowchart LR
  briefs["referee briefs<br/>(statement + cited code in context ·<br/>check hash)"] --> sub(["one fresh subagent per brief<br/>(derive-spec-referee, read-only)"])
  sub --> rec{"referee record --stdin<br/>schema · live · check · corrected<br/>location quotes the source"}
  rec -- "E_REFEREE_STALE / _LOCATION" --> briefs
  rec -- "recorded (advisory)" --> queue["review list: disputes at rank 0"]
  cand["fold candidates<br/>(≥ 50% shared cited lines)"] --> agent(["agent decides:<br/>fold or keep_separate"])
  agent --> fold{"fold --stdin --dry-run, then real<br/>direct overlap · all or nothing"}
  fold -- "applied" --> plan["kept statement carries folded<br/>gaps and defects → E_PLAN_GAPS"]
```

## Multi-layer index (added in Phase 1)

ncr-dev's behavior lives in more than Java, so extraction covers the whole WAR stack. Joern frontends
(javasrc2cpg, jssrc2cpg) export methods/calls/annotations/flows; stdlib extractors (`extract/`) cover Spring XML
(beans, intercept-url, task:scheduled, batch jobs, web.xml), Thymeleaf views (th:action, sec:authorize,
validation), Oracle PL/SQL units and tables, Pentaho Kettle ETL, JasperReports queries and properties files.
Everything normalizes into one `Index` (`symbols`, `entrypoints`, `edges`, per-symbol `units`).

```mermaid
flowchart TD
  javasrc["javasrc2cpg<br/>(Java)"] --> rawjoern["export_all.sc<br/>raw JSON"]
  jssrc["jssrc2cpg<br/>(JS/TS)"] --> rawjoern
  xml["spring_xml<br/>beans · security · batch · web.xml"] --> pyidx
  views["thymeleaf"] --> pyidx["stdlib extractors"]
  sql["plsql · kettle · jasper · properties"] --> pyidx
  rawjoern --> norm["index joern_java / joern_js<br/>normalize"] --> uni["Index<br/>(fixture + target)"]
  pyidx --> uni
  cp["joern/classpath.py<br/>(resolve-or-strip Maven classpath)"] --> javasrc
```

The verifier (`verify/`) rejects ungrounded statements: `E_SCHEMA, E_FILE_MISSING, E_RANGE,
E_ANCHOR_NOT_FOUND, E_SYMBOL_MISMATCH (lambdas resolve to the enclosing method), E_LITERAL_UNGROUNDED
(constants and properties count when cited), E_PLACEMENT, E_DUP_ID, E_DUP_TITLE, E_NO_SHALL, E_PURPOSE_LEN`
plus `W_SCENARIO_SHAPE` and `W_PURPOSE_OVERRIDDEN`/`W_EVIDENCE_OVERLAP` from the submit loop. `store.py` keeps per-feature-package SpecStatements docs and an append-only ledger
with draft-key idempotency, under a file lock.

## Rendering and the gate (Phase 2)

Verified statements render **as ADDED-delta OpenSpec changes** (`openspec/changes/derive-<module>-<fp>/`)
because the target (tsca-api) is delta-first; baseline mode writes main specs directly. Output is sorted by
statement id for minimal diffs; the change embeds a `## Purpose` (≥50 chars) so `openspec validate --strict`
passes even before the change is archived. Every requirement gets a sidecar `traceability/<module>/<fp>.json`
with the cited range's sha256, git commit and Joern ids. The gate is literally `openspec validate --strict`,
with issues mapped back to statement ids.

The Phase 2 experiment (marked `agent`, excluded by default) drives `claude -p` headlessly with a hand-made
bundle and checks the drafted statements pass `derive-spec verify`. It found a real verifier edge case —
prose apostrophes falsely paired as quoted literals — so literal grounding now only treats double-quoted
strings as literals.

The agent suite also runs on Ollama models through `ollamacode` (Claude Code against Ollama's
Anthropic-compatible endpoint): `DERIVE_SPEC_AGENT=ollamacode uv run pytest -m agent`, defaulting to
`glm-5.3-flash:cloud` (`DERIVE_SPEC_AGENT_MODEL` overrides). First run (2026-10-15): the **MVP exit test
passes** — the installed skill's dry-run → findings → fix loop carried it — while the **one-shot draft test
fails** on instruction following, not on grounding: of 9 statements, 8 were fully grounded, but the model
wrapped the JSON in a code fence, added an unknown top-level `cross_cutting_gaps` field (`E_SCHEMA`) and
invented a `qty = -1` example (`E_LITERAL_UNGROUNDED`). The verifier caught all three; the lesson for scaling
on cheaper models is that the submit loop's findings, not the first draft, are what make them viable.

## Cross-layer linker and `graph` (Phase 3)

After merging, `index/link.py` adds the edges Joern cannot see: bean wiring that prunes class-hierarchy
dispatch to the wired impl (per injecting class; XML field name → `@Qualifier` name → `@Primary` → the
concrete declared class over its subclass overrides → single non-`@Profile`'d impl), `renders_view`,
`posts_to`/`ajax_calls` → http entries, `secures` (intercept-url ant patterns, roles merged into the
entry), `invokes_procedure` (named query → PL/SQL), `reads_property` (@Value → key), `runs_step` (batch
chunk refs → tasklet beans), `notifies` (`publishEvent(new FooEvent())` → `@EventListener` methods on
FooEvent), `delegates` (BPMN service tasks — `extract/bpmn.py` turns processes into `workflow` entry
points — reach the delegate's `execute()` via `activiti:class` FQN or `delegateExpression ${bean}`), and
`touches_table` (Spring Data repository calls by receiver type, read/write in the reason; QueryDSL Q-class
usages found by scanning the source of files that import `mysema.query`/`querydsl` — the Q-reference lives
in a local assignment invisible to Joern call records). Linking is idempotent.

On ncr-dev (rebuilt after Phase 7): 1,342 `touches_table` edges (705 from QueryDSL — ncr-dev's dominant
data-access idiom), e.g. the assignment area's 36 paths touching `ASSIGNMENT`, `CASES` and the
`*_LK` lookups. `notifies`/`delegates` are correctly absent there (no `publishEvent`, no BPMN files —
ncr-dev's workflow is table-driven). The 490 remaining ambiguous dispatches are `this`-calls on the
abstract LK-service base (16 subclasses at runtime): genuine late binding with no injection to resolve
them, so they stay ambiguous by design.

The flow check (`W_FLOW_UNPROVEN`) fires when a statement's `reads`/`writes` claim names an entity the
cited code has no known path to — positive knowledge only (SQL unit reads/writes, `invokes_procedure`
targets, `touches_table` edges); a `--no-flows` index without those links simply never warns.

## Proposal packages

A rendered change used to be a requirements list. A full OpenSpec change also needs the why, a grouping,
what is out of scope, the decisions a human owes, a design and an ordered task list — OpenSpec's own
artifact instructions (`openspec instructions <proposal|design|tasks|specs>`) and the target repo's
`openspec/config.yaml` rules define each one. That part is synthesis, so it follows the same split as the
statements: the agent writes a **proposal plan**, the CLI computes the facts under it, verifies it and
renders the artifacts.

```mermaid
flowchart LR
  facts["proposal facts<br/>(statements · gaps incl. prior versions · labels ·<br/>priority · rule card · suspected defects ·<br/>tables · legacy entry points · target package<br/>+ module sibling packages incl. gateways/api)"] --> agentp(["agent writes the plan<br/>(derive-spec-proposal skill)"])
  agentp --> psub{"proposal submit<br/>every statement in one theme ·<br/>every gap and suspected defect addressed ·<br/>no jargon/tool talk"}
  psub -- "findings" --> agentp
  psub -- "stored" --> rend["render --gate<br/>proposal.md (+ Behavior Contract) ·<br/>design.md (+ Rule Details) · tasks.md ·<br/>spec delta ordered by theme"]
  rend --> chk{"proposal check<br/>(rubric incl. P_CONTRACT_* · P_PRIORITY_UNRATED · P_P0_SHARE)<br/>+ openspec validate --strict"}
  chk -- "errors" --> agentp
  chk -- "0 errors" --> readers(["PM + developer reviewers"])
```

- `proposal.md`: Why (business problem), optional Terms (glossary), What Changes by theme (screen themes
  marked as built in the new screens; behavior carries over except where a fix or decision says otherwise),
  Capabilities, Impact (users, data, integrations, report domains — grouped sub-bullets), Out of Scope
  (the only place that may cite retired/rejected statements), When Users Get It (`delivery`: order and
  milestones), Decisions Needed (only real product choices: today's behavior, options one per line,
  recommendation with user impact, who decides, by when, and what happens if unanswered; affected
  requirements live in design.md), then Fixes We Will Make Unless You Object (`planned_fixes`: probable
  legacy defects grouped by `area`, each with what happens today, plus who may object). When the package
  has P0 statements, a Behavior Contract section (after When Users Get It, outside the core-narrative
  word count) lists their titles with the decision or planned-fix pointer that may change each.
- `design.md`: Context (legacy endpoints covered, target package and its classes), Goals/Non-Goals,
  Decisions with alternatives, Product Decisions and the Requirements They Affect (each pending decision's
  question, why it matters, options, recommendation and the requirement titles it gates), Risks →
  mitigations, Migration plan, payload/schema notes (migrations go to `tsca-db`), Open Questions
  (deferrable only), traceability pointer. Rule Details (after the planned fixes, only when a statement has
  a rule card): per requirement title, the worked example marked illustrative, edge cases, the suspected
  defect as a pointer to the plan item that answers it, and parameters as a table. spec.md never shows
  priority or cards.
- `tasks.md`: a decisions group first (ONE ratification task: walk the product owner through the
  decisions, record answers in design.md, re-verify gated requirements — not one checkbox per decision),
  then the plan's Setup and conventions group (`setup_tasks`), then one numbered group per theme with one
  verifiable task per requirement (each carries 'as settled by decision N / planned fix Fn' when one gates
  it; a pure sign-in gate gets a @WebMvcTest slice; anything whose scenarios
  assert a save/delete/email gets an H2 @SpringBootTest) and `mvn clean test` closing each group. A theme
  marked `layer: frontend` (pure screen behavior) renders as hand-overs to the front-end team instead —
  no src task, no suite run — and spec.md notes the front-end ownership on each of its requirements.
- The spec delta marks every requirement a pending decision gates with a blockquote ("Pending decision N …
  records the verified legacy behavior"), so the spec (legacy truth) and the proposal (proposed change)
  never read as contradicting; a deferred question whose answer could change a requirement sets
  `spec_affecting: true` in the plan and renders the same kind of note ("Open question … design.md").
- `proposal check` fails a package on missing sections, more than 12 What Changes bullets, a core
  narrative (Why + What Changes + Capabilities + Impact) over ~1100 words (extra sections are
  shape-checked instead), code identifiers in proposal.md, unnumbered or unverifiable tasks, any
  requirement written in legacy mechanics, an implementation-detail share above 10%, or a probable
  legacy defect with no decision. The Behavior Contract adds `P_CONTRACT_SECTION` (missing or stale) and
  `P_CONTRACT_NEEDS_EDITS` (errors), and `P_CONTRACT_UNREVIEWED`, `P_PRIORITY_UNRATED` and `P_P0_SHARE`
  (warnings; the share limit is `p0_share_max` in `derive-spec.yaml`, default 0.25). A suspected defect,
  current or from an earlier version, counts as an open question for `E_PLAN_GAPS`.

Re-drafting for this goal exposed and fixed: `revise:<id>` created duplicates instead of revising; the
bundle digest hid judged statements; verifier warnings never reached submit; revisions dropped gaps (now
every replaced version is kept in the ledger and the plan must address `prior_gaps`).

## Judge, review, metrics (Phase 8)

Grounding is mechanical; entailment is not. `judge.py` asks an Ollama System One decision model whether the
cited code supports each verified statement: one `POST /v1/systemone` to the local server per statement with
two typed questions — a `choice` verdict (supported/partially-supported/unsupported/contradicted) and a `noul`
support probability — over the requirement, scenarios and the cited lines (anchor-centered windows capped at
6k chars). The default model is `nimble` (fully local decision model; measured 12/13 on the pilot quality
labels — clef:cloud scored 6/13 there, too business_rule-biased to keep as the default). A `:cloud` model
such as `clef:cloud` is still available via `DERIVE_SPEC_JUDGE_MODEL` — forwarded by the local server to
ollama.com, needs Ollama 0.40.5+ signed in, and the requirement and cited code leave the machine. No host agent: the judge is a decision
model and stays advisory — a verdict of `supported` flips the
ledger to `judged`, anything else keeps `verified` and enters the review queue with high urgency.
`review.py` records human marks (`accepted`/`needs-edits`/`rejected`; rejected flips the ledger status). A
statement rejected while the judge is asking is never resurrected: the judge's record path skips rejected
entries under the workspace lock, so a mid-run review mark wins over an in-flight verdict or label. The
verdict question always carries the cited code; the quality question is requirement-text-only by default
(scenarios in state drop its accuracy) — `judge --quality-evidence` adds the cited lines to the quality
state for decision models that read code.
`metrics.py` aggregates the submission log, ledger and store (accept rates, finding histograms, retry
distribution, judge verdicts, queue depth) — the pilot's instrumentation. New CLI: `judge` (--dry-run lists
candidates without calling the model), `review list/set`, `metrics`; new skill `derive-spec-review`.

### The quality question (added after pilot 2)

Grounded is not the same as useful: pilot 2's statements were faithful to the legacy code, but many were
written as legacy mechanics (`.do` URLs, `MessageBean`, `REQUIRES_NEW`, DataTables parameters — the
verifier's `W_IMPL_DETAIL` lint, which also scans titles and flags `null` talk, camelCase identifiers,
message keys and transport detail) or wrote
probable defects as SHALL. A second System One request per statement now asks a `quality` choice —
`business_rule` / `implementation_detail` / `legacy_quirk` — with **the requirement text only** as state
and **worked examples inside each label's criteria** (the API has no examples field). Measured on 13
hand-labelled pilot statements (deterministic across reruns):

| State | Criteria | Correct | Quirks caught |
|---|---|---|---|
| requirement + scenarios | plain or with examples | 8/13 | 0/3 |
| requirement only | plain | 9/13 | 0/3 |
| requirement only | with examples | **12/13** | **3/3** |

```mermaid
flowchart LR
  defaults["judge_examples.json<br/>(packaged, made-up shop domain)"] --> ex["examples per label<br/>(max 3, never the statement itself)"]
  promoted["review set --quality L --example<br/>(reviewer-promoted statements, newest first)"] --> ex
  ex --> crit["quality criteria"]
  req["requirement text only"] --> q{"decision model: quality choice"}
  crit --> q
  q --> label["ledger entry.quality<br/>(status untouched)"]
  label --> queue["review queue rank<br/>quirk 0 · partial 1 · detail 2"]
  human["review set --quality L"] --> evalq["judge --eval<br/>(leave-one-out vs human labels)"]
  q --> evalq
```

Labels live in `entry["quality"]`, apart from the verdict in `entry["judge"]`; `judge --quality-only`
labels statements judged earlier. Reviewer labels (`review set --quality`) are the evaluation set for
`judge --eval [--labels file] [--no-examples]`, and `--example` promotes a statement's requirement into the
examples ahead of the packaged defaults, so the judge's guidance comes from this project's own decisions.
The review queue sorts by `rank`. On the 95 pilot statements: 56 business rules, 35 implementation
details, 4 quirks — including CASE-013 (an email failure reported as a successful deletion) with no gap
pointing at it.

## Hand-off to the target repo (Phase 9)

`handoff.py` closes the loop into tsca-api: `plan` packs each verified/judged statement with its legacy
evidence; the host agent (skill `derive-spec-handoff`, running in the TARGET repo) compares it with the
code that exists and labels it `added`/`modified`/`satisfied` — the latter two must cite target code, and
the legacy requirement is never weakened to match (disagreements are `modified`). `tasks` turns
added/modified statements into the OpenSpec change's `tasks.md`: one task per scenario, a collapsible
"Already satisfied" section with target citations, and a final verify task from the target repo's own
conventions (`AGENTS.md`/`openspec/project.md`, default `mvn clean test`; keep `ApplicationModules.verify()`
green). `report` tracks label coverage. CLI: `handoff plan|record --stdin|tasks|report`.

## Distribution (Phase 10)

`.claude-plugin/marketplace.json` exposes the six skills over the Claude plugin channel
(`/plugin install derive-spec@derive-spec` after adding the marketplace); Copilot and Codex use
`init --tools` as before. `doctor` now also reports the runtime dependency set and the installed
derive-spec version with the `uv tool install --editable . --force` remediation for stale editable envs.

`derive-spec graph <src> --root <ws> [--no-flows]` runs: classpath build → javasrc2cpg → structural/Java
export (add `--flows`), jssrc2cpg → export (no flows), all extractors, linker → `.derive-spec/index/index.json`.
Failures exit 2 with a finding.

Measured on ncr-dev (whole stack, `--no-flows`, ~2 min):
- 59,974 symbols, 834 entry points (731 http, 42 db_unit, 37 etl_job, 5 batch, 5 event, 5 message,
  5 scheduled, 4 report); files: 1,210 java, 440 sql, 424 views, 253 ktr, 218 js, 43 ts, 37 kjb.
- 46,986 call edges, 1,476 injects; 106 renders_view, 50 ajax_calls, 12 invokes_procedure, 5 runs_step.
- 74,982 Java call sites, 3,875 unresolved (5.2%) with the `classpath.py` jar list.

## Draft → verify loop (Phase 4)

`derive-spec context build <entry>` issues a bundle: assignment, package purpose, depth-/budget-bounded call
tree over linked edges (trivial accessors demoted two depth levels), per-method numbered source (full if it
fits, control-lines ±2 on overflow, signature-only beyond budget), linked
views/security/procedures/properties/batch, grounding declarations (constants, enums, message properties the
shown code references, with values), literals, flows, and an `existing_statements` digest the drafter must
keep or retire. The bundle records `coverage` (allowed citation windows) and a `bundle_id`; bundles land in
`.derive-spec/bundles/<id>.json`. `context expand` enlarges coverage *and* shows the added source
(`expansions`, count-capped); drafters read the bundle with `context show --text [--depth N] [--stub-depth N]`.

Bundles are version 3. Each method carries `path_confidence`: over all call paths from the entry within
`MAX_DEPTH`, the highest value of the lowest edge confidence on the path (a call Spring wiring selected,
`WIRED_CONFIDENCE` 0.95, counts as 1.0), plus `inferred_via`, the uncertain edges on that best path. The
`unknowns` list names what the bundle does not show: `omitted_edge` (call edges below 0.5 at a call site where
no candidate was kept, such as unwired dispatch to three or more beans), `stubbed_method` (reason `budget` or
`trimmed`) and `depth_limit` (a method at `MAX_DEPTH` that calls methods the bundle does not show). `context show --text` prints
them under `## unknowns`, counts complete and the first 10 per group listed (omitted edges one line per call
site, so one wide dispatch cannot hide the others). Version 2 bundles have no list
and read as "not measured", never as complete. `context expand` drops a stub from the list once the whole
method is shown.

`derive-spec submit --stdin` takes a `DraftSubmission` (own schema — draft_key and bundle_id cannot ride
inside the immutable SpecStatements schema): schema → E_BUNDLE_UNKNOWN/E_BUNDLE_STALE (cpg match) → retry cap
(E_RETRY_EXHAUSTED) → E_OUT_OF_CONTEXT per citation → placement filled from the assignment of the cited method,
its class, or the entry point → id allocated up front (append-only, burns on reject) → core verifier → store
(per-package SpecStatements doc + ledger; accepted/retired/rejected JSON). Retire decisions tombstone ids via
the store. A `draft_key` re-submission returns the same id (idempotent), and `revise:<id>` rewrites in place.
Two advisory findings cover absence claims: `W_ABSENCE_UNDECLARED` (SHALL NOT / MUST NOT without the draft-only
`absence: true`) and `W_ABSENCE_UNPROVEN` (an absence claim with a bundle unknown at a cited method or below it
in the bundle's call tree; callers and sibling branches do not count). `absence` never reaches the
SpecStatements document.
Each accepted statement gets a computed `basis` on its ledger entry: `direct` (every cited method has path
confidence 1.0), `inferred` (some cited method rests on an uncertain edge, listed with caller, callee, line and
candidate count, or was cited from an expansion outside the call tree) or `unmeasured` (a version 2 bundle, or
an entry written before basis existed). A revision recomputes it; `refresh` does not. The basis reaches the
traceability sidecar, `proposal facts`, `review list` (inferred first within a rank; unmeasured and direct in id order)
and `metrics` (`by_basis`), but not the rendered `spec.md`.
Two more draft-only parts land on the ledger entry, never in the SpecStatements document (the schema is the
user's, verbatim): `priority` (`P0`/`P1`/`P2`, a `priority_reason` required for P0, `W_PRIORITY_MISSING` when
absent; `review set --priority` overrides it) and the rule card (`example`, `parameters`, `edge_cases`,
`suspected_defect`). `store.priority_of`/`rule_card_of` are the only readers. Quoted strings and numbers in
`parameters`, `edge_cases` and `suspected_defect` are grounded like the requirement (`E_LITERAL_UNGROUNDED` names
the card field); `example` values are illustrative and unchecked. A revision replaces both and keeps the
replaced ones in `versions`. Both reach the bundle's existing-statements digest, `proposal facts`, the sidecar
and `metrics` (`by_priority`, `with_rule_card`). The core verifier also warns `W_EVIDENCE_COMMENT_ONLY` when every
cited line is a comment or blank (per-extension syntax; unknown file types never warn).
`review list` ranks by flag (a suspected defect is rank 0), then priority (P0 first), then basis, then id; its
items carry `urgency` (high/normal, the field formerly called `priority`) and `priority` (P0/P1/P2/unrated).
`derive-spec refresh` re-anchors evidence whose anchors moved inside the same unit; statements whose anchors
disappeared are marked `stale`.

Assignment lives in `.derive-spec/assignment.json` (`derive-spec assign set/list`, manual in the MVP);
`archmap import --modulith <target>` seeds the map from a target's `@ApplicationModule` packages (see
"Source and target roots" below).

## Agent integration (Phase 5)

`derive-spec init --tools claude,copilot,codex [--force]` installs three skills and the drafter subagent into
each tool's directories (skills: `.claude/skills`, `.github/skills`, `.agents/skills`; subagents:
`.claude/agents`, `.github/agents/*.agent.md`, `.codex/agents/*.toml`). Frontmatter follows the Agent Skills
spec and carries `metadata.generatedBy`. A per-tool sha256 manifest in `.derive-spec/integrations/` makes
re-init safe: unchanged files are kept, locally edited files block unless `--force`.

Skills call the CLI only (`allowed-tools: Bash(derive-spec:*)`) and carry the hard rules: bundle-only
citations, no invented literals, keep/retire decisions for existing statements, gaps for unknowns.

**MVP exit (measured on the fixture, headless)** `claude -p` with the installed skill: the entry's bundle
listed the seeded quantity statement as existing, the agent kept it, refused to draft on the unassigned
batch entry (E_PLACEMENT working), surfaced malformed-input handling as a gap, and `render --gate` passed
`openspec validate --strict`. Statements: 1 (ORD-001), no duplicates.

## Automatic assignment (Phase 6)

`assign suggest [--apply] [--target-root]` scores each unassigned entry point against the map with four
signals — BM25 over tokenized names vs module domain text, call-graph affinity to already-assigned
neighbors, shared table/entity tokens, and class-name overlap with classes already in the target repo's
feature packages. Scores produce `auto` (margin over runner-up), `propose-new`, `needs-review`; only auto
needs no human. `assign clusters` runs Louvain (hub-pruned, fixed seed) over the type-level call graph and
writes `reports/clusters.md`; assignments that cluster away from their module are flagged.
`archmap approve <m>/<fp> --by <name>` flips proposals (proposed: false, approved_by). The
`derive-spec-analyze` skill walks the user through the review list and proposes names for new packages.

## Source and target roots

The workspace (`.derive-spec/`, `architecture-map.yaml`, `openspec/`, `traceability/`, `reports/`, installed
skills) lives in the **target** Modulith repo. Evidence paths point into the **source** legacy repo, named
by `derive-spec.yaml` (`derive-spec configure --source-root <legacy> [--target-root <modulith>]`; with no
options it prints the resolved config). Every command that reads source files (`graph`, `context
build/expand`, `submit`, `refresh`, `render`, `verify`) resolves the root the same way, so the agent skills
never pass `--source-root`. `assign suggest` uses the target only when one is flagged or configured.

`output_dir` (change `add-project-setup-and-output-dir`) is the third configured path: it roots the
**deliverables** — the rendered `openspec/` tree (the gate validates where the render landed) and the
report writers — while `.derive-spec/` state (ledger, bundles, index, traceability sidecars, proposal
stores) never relocates. Unset means the workspace root, so existing workspaces are byte-identical. In
**single-repo mode** (no rewrite target) the setup flow is the installed `derive-spec-setup` skill:
doctor, init, `configure --output-dir docs` in the legacy repo itself, then the entry-point scan;
archmap import runs only when a target exists.

```mermaid
flowchart LR
  flag["explicit flag<br/>--source-root · --target-root · --output-dir · --modulith · graph &lt;src&gt;"]
  yaml["derive-spec.yaml<br/>source_root · target_root · output_dir<br/>(relative to the workspace)"]
  ws["workspace root<br/>(find_root: map, .derive-spec/ or derive-spec.yaml)"]
  flag -->|unset| yaml
  yaml -->|unset| ws
  ws --> out["output root<br/>rendered openspec tree · reports"]
```

`archmap import` counts a package as a module only when its `package-info.java` carries an actual
`@ApplicationModule` annotation (bare or fully qualified; comments and imports ignored), so `@NamedInterface`
packages such as `users/api` or `status` never become modules. The base package is the common parent of the
module packages; feature packages are each module's immediate sub-packages minus technical ones. A module
whose sub-packages are all technical is kept with `W_ARCHMAP_NO_FEATURE_PACKAGES` (no names are invented).
`--no-write` previews. On tsca-api the import yields six modules (casemanagement, common,
documentmanagement, reportmanagement, usermanagement, workflowmanagement) and warns on documentmanagement.

## Pilot 1 (2026-10-14): real ncr-dev code into tsca-api

Four `AssignmentController` entry points of very different size (a 15-line lookup up to a 547-line save) were
drafted by four agents following the installed draft skill, in a workspace on a worktree of tsca-api's
`openspec` branch with `source_root` = ncr-dev. The detailed report (it quotes legacy behavior) stays local in
that workspace under `reports/`.

| Metric | Value |
|---|---|
| Index build (`graph --no-flows`) | 2.4 min, 4 GB peak, 59,974 symbols, 834 entry points |
| Statements accepted | 56 (3 / 14 / 15 / 24 per entry point), 49 gaps recorded |
| Verifier grounding rejections | 0; one schema rejection (evidence shape guessed) |
| Reviewed against source | 38 of 56: 36 accepted as written (95%), 2 needed edits, 0 wrong |
| Agent cost | 661k tokens, 96 CLI calls, ~11 min wall clock with 4 drafters in parallel |
| `openspec validate --strict` on the rendered change | passes |

Drafters also surfaced several real legacy defects as gaps (swallowed exceptions reported as success, an
email path that dereferences a just-deleted row, a wrong email template for new assignments).

Fixed during the pilot: the render gate passed vacuously (validated `--specs`, 0 items) — it now validates the
rendered changes by name and fails on zero items; `assign suggest` went from 3 minutes to 1.6 s; the draft
skill submits through a quoted heredoc. Fixed after the pilot (findings 1–5): bundles now have a compact text
rendering (`context show --text`, paged with `--depth`, stubs listed to `--stub-depth`; 166 KB–1.34 MB JSON
became 36–65 KB of readable text), the budget demotes trivial accessors and falls back to control-lines views
on overflow, `context expand` shows the code it adds, constant/enum/message-property declarations referenced
by the shown code are linked (with values) and citable, the draft skill documents the evidence shape and
`submit --dry-run`, the archmap purpose always wins (`W_PURPOSE_OVERRIDDEN`), and `W_EVIDENCE_OVERLAP` is
deduped per statement pair with ranges (same-bundle siblings skipped). Open findings:
6. Shared behavior (permission check, response shape) is re-specified per entry point — addressed in the
   draft skill (one statement at the shared method), still unenforced.
7. ~~Assignment scores never clear the auto floor~~ — calibrated on the pilot repo's distribution (top scores
   median 0.14/p90 0.28): AUTO_FLOOR 0.30, AUTO_MARGIN 0.10, and `auto` additionally requires the
   feature-package name to hit the entry's own tokens; `Index.add` dedupes the repeated DDL rows legacy repos
   ship across per-environment .sql files (6,685 duplicate symbol rows in the pilot index). The repo now
   yields 8 `auto` assignments, all plausible casemanagement placements.

### Bundle structure (bundle v3)

```mermaid
flowchart TD
  subgraph bundle["context bundle (per entry point)"]
    hdr["entry · assignment · package_purpose · budget"]
    meth["methods: numbered source (full → control-lines ±2 → stub),<br/>budget order = depth + accessor penalty,<br/>path_confidence + inferred_via"]
    unk["unknowns: omitted edges · stubbed/trimmed methods · depth limit"]
    gr["grounding: constant/enum + message-property declarations<br/>referenced by shown code (citable)"]
    lk["linked: views · procedures · properties · ajax · secures · batch"]
    ex["existing_statements digest (keep/retire/revise)"]
    xp["expansions (context expand materializes source)"]
    cov["coverage: every citable window (verifier enforces)"]
  end
  hdr --> meth --> gr
  meth --> lk
  meth --> unk
  agent2(["drafter reads `context show --text`"]) --> bundle
  bundle --> sub["submit --stdin [--dry-run]"]
```
