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
        EXT --> REF[runner: citation referee\nbatched verdicts]
        REF --> CON[runner: consolidation\nfold duplicates]
        CON --> P0[runner: P0 panel\ncompliance + fidelity]
        P0 --> DTO[runner: DTO catalog]
        DTO --> REN[render.py\nRULE-NNN contract]
    end
    REN --> BR["BUSINESS_RULES.md + DATA_OBJECTS.md"]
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
```

## Runner adapter layer

```mermaid
flowchart LR
    P[pipeline stage code] --> RK[run_keyed]
    RK --> J{{journal.jsonl\nkeyed by call hash}}
    J -- replay hit --> RK
    RK -- miss --> R[Runner adapter]
    R --> C[claude -p --output-format json]
    R --> CO[copilot -p --silent]
    R --> CX[codex exec --json]
    R --> G[gemini -p]
    R --> X[custom command\nDS2_RUNNER_CMD]
    R --> PARSE[parse.py\nJSON extract + pydantic validate]
    PARSE -- schema failure, ≤2 repairs --> R
    PARSE -- payload --> RK
```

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
- Bounded degradation: per-call failures degrade to recorded gaps/open items;
  only setup errors (bad source, 0 shards, missing binary) abort with exit 2.

## Stage contracts

- **A** — rule cards (`RULE-NNN`, category, priority, one `path:line` citation,
  Given/When/Then); every citation referee-checked; P0 rules two-judge panel.
- **B** — bootstrap group first (setup/scaffolding rules), then capability groups;
  deterministic partition check spans all groups.
- **C** — the openspec CLI is the deterministic driver (`init`, `new change`,
  `status`, `instructions`, `validate --strict`); runners only draft artifact
  content (`{content}`), which the orchestrator writes to `resolvedOutputPath`.
  Optional target stack/architecture makes the bootstrap package concrete.