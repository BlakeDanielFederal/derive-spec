# derive-spec

Extract **traceable OpenSpec specifications** from a legacy Spring application, organized by the
Spring Modulith module and feature package each behavior belongs to.

- **Joern** builds a code property graph and exports methods, calls, entry points and data flows.
- **Your coding agent** (Claude Code, GitHub Copilot CLI, Codex) drafts small, testable statements from
  bounded context bundles. It never gets free rein over raw files.
- **The `derive-spec` CLI** verifies every statement against the code and rejects anything ungrounded:
  file, line range, quoted anchors, enclosing method, literals, and whether the citation lies inside the
  context it was given.
- Approved statements render to `openspec/specs/<module>/<feature-package>/spec.md`, with a sidecar
  `traceability/<module>/<feature-package>.json` that maps every requirement back to code.

The verifier bounds what an agent may *cite*, not what the model already knows. Grounded is not the same
as correct, so domain review is still required.

## Status

Early development. See `docs/architecture.md` for the design and the phase roadmap.

## Install (development)

```sh
uv tool install --editable .     # puts `derive-spec` on PATH so agents can call it
derive-spec doctor               # checks Java 21, Joern, Maven, openspec
```
