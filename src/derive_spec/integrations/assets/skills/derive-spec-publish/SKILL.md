---
name: derive-spec-publish
description: Render verified derive-spec statements into OpenSpec (change mode by default) with traceability sidecars, then run openspec validate --strict. Use when the user asks to publish, render, or export the specs, or to build the openspec change.
license: Apache-2.0
compatibility: Requires the derive-spec CLI on PATH and the openspec CLI (npm i -g @fission-ai/openspec).
metadata:
  author: derive-spec
  version: "1.0"
---

# derive-spec-publish

Turn verified statements into an OpenSpec change this repo can review and apply.

## Workflow

1. `derive-spec render --mode change --gate --json` (or `--mode baseline` when the user wants main specs).
2. If the gate fails, map issues back to statement ids (the report names requirement titles); fix the
   statement by re-drafting it (`revise:<id>` against its bundle), not by hand-editing spec.md — the store
   is the source of truth.
3. On success, summarize: change dirs written, traceability files, gap reports, and the next step
   (review with the domain owner, then this repo's openspec apply skills).

Rule: never edit `openspec/` or `traceability/` files directly; always fix the store and re-render.
