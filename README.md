# derive-spec v2

A fully autonomous pipeline that turns a legacy repository into OpenSpec proposal
packages, runnable through **any** AI coding CLI (Claude Code, GitHub Copilot CLI,
Codex CLI, Gemini CLI, or a custom command).

```
legacy repo ──▶ extract ──▶ BUSINESS_RULES.md + DATA_OBJECTS.md   (Method-A rule cards)
                   │
                   ▼
               group ──▶ GROUPINGS.json        (bootstrap/setup set first, then capabilities)
                   │
                   ▼
               propose ─▶ openspec/changes/   (proposal.md, design.md, tasks.md, spec deltas)
                   │
                   ▼
               PIPELINE_REPORT.md             (counts, coverage gaps, open items)
```

## Install

```bash
uv sync
uv run ds2 --help
```

## Quick start

```bash
uv run ds2 run /path/to/legacy-repo --runner claude
# with a concrete target for the setup/scaffolding package:
uv run ds2 run /path/to/legacy-repo --runner claude \
    --target-stack "Java 21, Spring Boot 3" \
    --target-architecture docs/target-architecture.md
```

Stages can be run (and resumed) individually:

```bash
uv run ds2 extract /path/to/legacy-repo --runner claude
uv run ds2 group --output derived-specs/legacy-repo --runner claude
uv run ds2 propose --output derived-specs/legacy-repo --runner claude
uv run ds2 status --output derived-specs/legacy-repo
uv run ds2 resume --output derived-specs/legacy-repo
```

Any runner works the same way: `--runner claude|copilot|codex|gemini|custom`
(custom reads a command prefix from config or `DS2_RUNNER_CMD`).

**Status: early development — see docs/architecture.md for the design.**