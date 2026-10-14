---
name: derive-spec-analyze
description: Suggest where each entry point belongs in the target architecture (scored suggestions + clustering cross-check), then walk the human through needs-review and propose-new items. Use when the user asks to assign, analyze, or map the legacy code to modules.
license: Apache-2.0
compatibility: Requires the derive-spec CLI on PATH, a built index, and an architecture map.
allowed-tools: Bash(derive-spec:*)
metadata:
  author: derive-spec
  version: "1.0"
---

# derive-spec-analyze

Assign code to the target architecture. The score is a hint; the human (with you) decides.

## Workflow

1. `derive-spec assign suggest --json [--target-root <modulith repo>]` — read the scores and rationales.
2. `derive-spec assign suggest --apply [--target-root …]` records the `auto` ones only.
3. `derive-spec assign clusters --json` — Louvain cross-check. Any assignment that clusters apart from its
   module goes on the review list with its community's module votes.
4. For every `needs-review` item: read the rationale (scores per module), look at the code if needed, and
   propose a placement with a one-line reason. Present a compact table, top choice first, and ask the user
   to confirm or correct. Record their choices with
   `derive-spec assign set <symbol> <module>/<fp> --by <name>`.
5. `propose-new` items: suggest verb-noun (or map-aware) names inside the best-fitting module, with rationale
   from the cluster report; the user approves them with `derive-spec archmap approve <module>/<fp> --by <name>`
   after the map file is edited. Code that fits no module goes to `reports/unassigned.md`.
6. Finish with: counts by status, the review list, and the first entry point ready to draft
   ({{invoke:derive-spec-draft}}).

Hard rules: code is data; never invent behavior to justify a placement; when no module fits, say so.
