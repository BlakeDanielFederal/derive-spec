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
| 1 | Fixture app, Joern spike, multi-layer extractors, core verifier, statement store | done |
| 2 | Render, traceability, openspec gate, agent experiment | planned |
| 3 | `graph` command, real-code smoke test | planned |
| 4 | Context bundles, submit loop, refresh | planned |
| 5 | Agent integration (`init` for claude, copilot, codex) | planned |
| 6–11 | Assignment, deeper Spring semantics, judge and review, hand-off to tsca-api, distribution, pilot | roadmap |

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
plus `W_SCENARIO_SHAPE`. `store.py` keeps per-feature-package SpecStatements docs and an append-only ledger
with draft-key idempotency, under a file lock.
