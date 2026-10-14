# derive-spec architecture

derive-spec turns a legacy Spring codebase into OpenSpec specs filed by Spring Modulith module and
feature package, with every requirement traceable to code. Deterministic analysis does the parsing,
flow tracing and placement. The host coding agent only drafts schema-shaped statements, and the CLI
rejects anything it cannot ground.

## Components

```mermaid
flowchart LR
  subgraph target["Target repo (legacy Spring app)"]
    src["Java sources"]
    amap["architecture-map.yaml<br/>(human-owned)"]
    state[".derive-spec/<br/>index, bundles, statements, ledger"]
    out["openspec/specs/&lt;module&gt;/&lt;fp&gt;/spec.md<br/>traceability/ · reports/"]
  end

  subgraph cli["derive-spec CLI (Python)"]
    doctor["doctor"]
    graph["graph<br/>(joern runner)"]
    ctx["context"]
    submit["submit + verify"]
    render["render + gate"]
    init["init<br/>(agent integrations)"]
  end

  joern[["Joern<br/>javasrc2cpg + export_all.sc"]]
  openspec[["openspec validate --strict"]]
  agent(["Host agent<br/>Claude Code · Copilot CLI · Codex"])

  src --> graph --> joern --> state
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
  E -- "verified" --> F["judge (subagent) → review"]
  F --> G["render OpenSpec + traceability"]
  G --> H{"openspec validate --strict"}
  H -- "issues" --> D
  H -- "pass" --> I["migrate: OpenRewrite moves, Modulith verify, characterization tests"]
```

## Implementation status

| Phase | Scope | State |
| --- | --- | --- |
| 0 | Bootstrap: CLI skeleton, packaged schemas, `doctor` | done |
| 1 | Fixture app, Joern spike, core verifier | planned |
| 2 | Render, traceability, openspec gate, agent experiment | planned |
| 3 | `graph` command, real-code smoke test | planned |
| 4 | Context bundles, submit loop, refresh | planned |
| 5 | Agent integration (`init` for claude, copilot, codex) | planned |
| 6–11 | Assignment, Spring wiring and flow check, judge and review, migration, distribution, pilot | roadmap |
