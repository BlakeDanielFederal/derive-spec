# derive-spec

Extract **traceable OpenSpec specifications** from a legacy Spring application, organized by the
Spring Modulith module and feature package each behavior belongs to.

Deterministic analysis does the parsing, flow tracing, and placement: Joern builds a code property graph,
stdlib extractors cover Spring XML, Thymeleaf views, PL/SQL, Kettle ETL, JasperReports and properties, and a
cross-layer linker adds the edges Joern cannot see. A bounded context bundle is issued per entry point, and
**your coding agent** (Claude Code, GitHub Copilot CLI, Codex) drafts small, schema-shaped statements from it
— it never gets free rein over raw files. **The `derive-spec` CLI** verifies every statement against the code
and rejects anything ungrounded: file path, line range, quoted anchors, enclosing method, literals, and
whether the citation lies inside the bundle it was given. Verified statements render as OpenSpec changes (or
baseline specs) with a `traceability/<module>/<feature-package>.json` sidecar mapping every requirement back
to code, and the render gate fails on anything `openspec validate --strict` rejects.

The verifier bounds what an agent may *cite*, not what the model already knows. Grounded is not the same
as correct, so domain review is still required.

## Prerequisites

- `uv` with Python 3.12+ — the tool itself
- **JDK 21** and a **Joern** CLI (v4.x) plus, ideally, Maven — only for `graph` (the index build);
  `derive-spec doctor` reports what is missing and where
- the **openspec** CLI (`npm install -g @fission-ai/openspec`) — only for the render gate

## Install

```sh
uv tool install --editable .     # puts `derive-spec` on PATH so agents can call it
derive-spec doctor               # toolchain check (also lists this tool's runtime deps + version)
```

The editable tool environment does not pick up dependencies added to `pyproject.toml` until it is
reinstalled. After adding or changing a dependency, run:

```sh
uv tool install --editable . --force
```

`doctor` names any missing deps and prints this command.

### Agent skills

`derive-spec init --tools claude,copilot,codex [--force]` copies the four skills (`derive-spec-status`,
`-analyze`, `-draft`, `-publish`) and the drafter subagent into the target repo (`.claude/skills`,
`.github/skills`, `.agents/skills` respectively). For Claude Code they also ship as a plugin via
`.claude-plugin/marketplace.json` in this repo:

```sh
claude plugin marketplace add BlakeDanielFederal/derive-spec
```

then, in Claude Code: `/plugin install derive-spec@derive-spec`. The plugin channel is Claude Code only —
Copilot and Codex still get the skills through `init --tools`.

## Workspace

A workspace lives in the **target** (Spring Modulith) repo: `.derive-spec/`, `architecture-map.yaml`,
`openspec/`, `traceability/`, `reports/`, and the installed skills. The legacy application is the *source*:
record it once with

```sh
derive-spec configure --source-root /path/to/legacy-repo [--target-root .]
```

(paths must exist; stored in `derive-spec.yaml` at the workspace root). Every command that reads source
files (`graph`, `context build/expand`, `submit`, `refresh`, `render`, `verify`) resolves the root the same
way — flag, then `derive-spec.yaml`, then workspace root — so agent skills never pass `--source-root`.

## Quickstart

All commands run in the target repo's workspace; `--json` is available everywhere.

```sh
derive-spec doctor                                   # 1. toolchain check
derive-spec configure --source-root ../legacy-app    # 2. point at the legacy code
derive-spec archmap import [--modulith .]            # 3. seed the map from @ApplicationModule modules
derive-spec graph --no-flows                         # 4. build .derive-spec/index/index.json
derive-spec entrypoints list [--module m[/fp]]       # 5. browse what the index found
derive-spec assign suggest [--apply]                 # 6. scored placements; or `assign set` manually
derive-spec init --tools claude [--force]            # 7. install the skills for your agent
```

Then the agent-driven draft loop, per the `derive-spec-draft` skill (one entry point at a time):

```sh
derive-spec context build <entry>            # issue a bounded bundle (prints its id)
derive-spec context show <bundle-id> --text  # read the bundle without dumping the JSON
derive-spec submit --stdin --json <<'JSON'   # draft JSON goes in; findings or acceptance come back
{ ... }
JSON
derive-spec refresh                          # re-anchor evidence after the index is rebuilt
derive-spec render --mode change --gate --json
```

`submit` takes a quoted heredoc (never `echo '…'`); `submit --dry-run` verifies without storing. Rejected
drafts come back as findings the drafter fixes and re-submits under the same `draft_key`.

## Exit codes

Every command: `0` ok, `1` findings (e.g. `verify` or the render gate), `2` usage/config error.

## Tests

```sh
uv sync
uv run pytest -q                # unit suite; excludes joern, joern_real, openspec, agent markers
uv run pytest -m openspec       # the gate against a real `openspec validate --strict`
uv run pytest -m joern          # regenerates fixture Joern exports (needs a Joern install)
uv run pytest -m joern_real     # full stack on a real Spring app (slow)
uv run pytest -m agent          # drives `claude -p` headlessly (costs tokens)
uv run ruff check && uv run ruff format --check
```

## Status

Early development. `docs/architecture.md` is the design document, phase roadmap, and pilot measurements.
