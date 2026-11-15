---
name: ds2-handoff
description: Hand a prepared ds2 run's openspec changes off into the target repository — export them under the legacy-port schema, then check how the target's copies have been edited since. Use when the user says "hand off to the target", "export the changes to the new repo", "check the target's changes against the run", or "what did the port change".
allowed-tools: Bash(ds2:*), Bash(uv run ds2:*), Read
license: Apache-2.0
compatibility: Requires the ds2 CLI (uv run ds2) and, for draft/prepare/handoff, openspec 1.15.0+.
metadata:
  author: derive-spec
  version: "1.0"
---

# ds2-handoff

The last stage. Once the operator confirms, `ds2 handoff export` copies every
gate-passed change into the target repository's `openspec/changes/`, re-pinned to the
legacy-port schema, with the schema, the implementation index and the parity harness. From then on the run is frozen: the
changes are fixed in the target, and `ds2 handoff check` reports what the target did to
them.

## When to use

- After `ds2-prepare`.
- Later, to check a target's edits against the run.

## Rules

- Call ds2 as `ds2` (or `uv run ds2` in the ds2 checkout) with `--json`; exit 0
  continue, 1 show the findings and ask, 2 stop and report the setup error.
- The export cannot be undone from the run's side: it freezes the run (`--force` and
  redrafts are refused afterwards). Ask before it, every time.
- Files in the target are written by ds2 or by the implementer through openspec's apply
  flow, never by this skill: it reports what to correct and who corrects it.

## Preconditions

- The run is prepared: every gate-passed change has `tests/acceptance.md` and
  `parity/scenarios.json` under `<run>/openspec/changes/<id>/` (`ds2 parity status` does
  not tell: it reports `W_PARITY_MISSING` on an unprepared run and a prepared one alike).
- openspec 1.15.0 or newer (`ds2 doctor --json`'s openspec check).

## Steps

1. The target. Ask for the target repository's directory (or use `handoff.into` from
   `derive-spec.yaml`) and the openspec tool ids for its skills (`--tools`; the default
   follows the run's runner: claude, codex, gemini, github-copilot). One target per run.
2. Confirm in a popup naming the run, the target directory, the tools, and the
   gate-passed changes that will be exported; say that the run is frozen afterwards. Go
   on only on a yes.
3. After that confirmation,
   `ds2 handoff export <run> --into <target> [--tools <ids>] --json`. Report `exported` (change ids copied now), `adopted` (changes already in the target,
   re-pinned only), `kept` (change ids exported before and recorded, left as they are),
   `unexported` (changes whose gate did not pass), `keptFiles` (target files edited
   there that the export left alone) and the gate result.
4. `ds2 handoff check <target> --json` (or the run; `--change <id>` for one change).
   Explain each key's class:
   - `untouched` — as derived;
   - `evidence-only` — the acceptance entry (legacy evidence) changed, not the contract;
   - `correction` — the requirement was corrected to what legacy does;
   - `deviation` — the port deliberately differs (needs a `change` answer);
   - `omitted` — dropped (needs a `skip` answer);
   - `refuted` — shown not to be a rule;
   - `added` — a rule the target added by hand.
5. Next in the target: openspec's own apply flow implements each change under the
   legacy-port schema — per key: read the citation, run the legacy check for it, write the
   tests red, implement, prove them green, run the parity harness, record the verdict.

## Interpreting findings

| Code | Meaning | Do |
|---|---|---|
| `E_HANDOFF_UNPREPARED` | the run was not prepared | `ds2-prepare` first |
| `E_HANDOFF_TARGET` | the target is missing, is the run itself, is nested in it, or belongs to another run | pick another directory |
| `E_OPENSPEC_VERSION`, `E_OPENSPEC_MISSING` | openspec too old or absent | update to 1.15.0+ |
| `E_GATE_FAILED` | an exported change failed the target's validation | show the issues; the implementer fixes them in the target |
| `W_HANDOFF_KEPT` | a target file or config key was edited there and kept | nothing; the target owns it |
| `W_HANDOFF_UNEXPORTED` | a change whose gate did not pass was not handed off | `ds2-draft` can repair it before a later export |
| `W_HANDOFF_SPEC_STALE` | the spec changed in the target but its acceptance entry did not | the entry should follow the requirement |
| `W_HANDOFF_DEVIATION_UNBACKED` | a deviation or omission without its change or skip answer | record the answer: `ds2 packet set <target> <key> change --note "…"` |
| `W_SPEC_CITATION_DRIFT` | a requirement's Legacy line names other ranges than its acceptance entry | report it; the implementer aligns the two in the target |
| `W_CITATION_UNRESOLVED` | an edited entry cites lines that do not exist in legacy | report it; the implementer corrects the citation |
| `E_HANDOFF_KEY` | a requirement or entry has no key, a duplicate, or a borrowed one | report it; the implementer corrects the key |
| `E_HANDOFF_FROZEN` | a stage command over a handed-off run | expected: the changes now live in the target |

## Pause points

- Before `handoff export`: ask in a popup naming the target, the tools and the changes.

## Hand-off

The chain ends here. In the target repository, openspec's apply flow takes over (for
Claude Code, the `openspec-apply-change` skill installed by the export), guided by the
legacy-port schema's per-key instructions.
