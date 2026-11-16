---
name: ds2-setup
description: Set up derive-spec v2 (ds2) for a legacy repository — check the environment, write a derive-spec.yaml holding only the settings the operator picks, and confirm the runner and openspec are ready. Use when the user says "set up derive-spec for this repo", "configure ds2", "check my ds2 setup", or "start deriving specs from this code".
allowed-tools: Bash(ds2:*), Bash(uv run ds2:*), Read, Edit(**/derive-spec.yaml)
license: Apache-2.0
compatibility: Requires the ds2 CLI (uv run ds2) and, for draft/prepare/handoff, openspec 1.15.0+.
metadata:
  author: derive-spec
  version: "1.0"
---

# ds2-setup

The first stage of the derive-spec chain: a workspace whose `ds2` commands work, a
`derive-spec.yaml` that says what the operator chose, and a runner that can be called.
Nothing here spends tokens.

## When to use

- Before the first run in a workspace (the directory the operator's agent session
  runs in; runs land under it).
- When any ds2 command exits 2 with `E_CONFIG`.
- When the operator wants to change the runner, model, target stack or budgets, or the
  agent the skills are installed for.

## Rules

- Call ds2 as `ds2`; inside the ds2 checkout `uv run ds2` works too. Add `--json` and
  branch on the exit code: 0 continue, 1 show the findings and ask, 2 stop and report
  the setup error.
- The one file this skill writes is `derive-spec.yaml`, and only after showing the text
  and getting a yes. Never copy `derive-spec.yaml.example`: every key written counts as
  asked for, so a copied `runner` or `target` would replace what an existing run
  recorded the next time it resumes.
- Never read, print or write a credential (`ANTHROPIC_API_KEY`, a database URL).

## Preconditions

None: this skill is where the chain starts.

## Steps

1. Run `ds2 doctor --json`. Read `checks[]` — `python`, `openspec` (its detail is the
   installed version), `runner:<binary>`, `claude:isolation` — and the findings. An
   `E_CONFIG` here is not a reason to stop: this skill exists to fix it. One naming
   `source_root`, `target_root` or `judge_priority_counts` is a derive-spec v1 file (step
   2).
2. Read `derive-spec.yaml` if one exists at or above the working directory (the same
   file every ds2 command reads). List the keys it sets. If its keys are `source_root`,
   `target_root` or `judge_priority_counts`, it is a derive-spec v1 config: ds2 refuses
   it. Ask the operator to rename it (both versions use the same filename), then
   continue as with no file.
3. Ask, at most four questions at a time, only for what the file does not set:
   - the legacy repository: `source`
   - where runs go: `output_dir` (default `./derived-specs/<source-name>/`)
   - the runner and model: `runner.type` (claude | copilot | codex | gemini | custom)
     and `runner.model`
   - the target: `target.stack` (for example "Java 21, Spring Boot 3") and, optionally,
     a markdown file describing the target architecture: `target.architecture`
   Offer a second round of questions only on request: `budgets.max_calls`, `budgets.max_cost_usd`,
   and a slice of the estate, `extract.module_pattern`.
4. Show the YAML — only the answered keys, under a comment pointing at
   `derive-spec.yaml.example` for the rest — and ask before writing it. Extend an
   existing file with Edit; never replace it. Relative paths in the file are relative
   to the file's own directory. Never write `packet.group` or `packet.carry_from`: they
   would narrow every packet read the later skills make.
   Before writing `runner.type`, `runner.model`, `target.stack` or `target.architecture`
   into a workspace that already holds runs, list those runs (`ds2 status <run> --json`)
   and ask: every one of them takes those values at its next continuation
   (`W_CONFIG_CHANGED`), and a changed runner or model re-spends the calls of any stage
   not finished. A run is a directory under the runs' folder holding
   `.derive-spec/state.json`.
5. Run `ds2 doctor --json` again. An `E_CONFIG` names the key to fix; fix it with the
   operator and run the check again.
6. Runner login. With `runner.type: claude`, ds2 calls `claude -p`, which uses the
   claude login. A shell `ANTHROPIC_API_KEY` that belongs to no workspace with credit
   makes every call fail with a 400; if the operator sees that, they start ds2
   with it unset (`env -u ANTHROPIC_API_KEY …`). Do not inspect the variable.
7. The legacy check pipes the harness into `ds2`, so `ds2` should be on PATH (for
   example `uv tool install <ds2 checkout>`); say so if only `uv run ds2` works.
8. The skills' agent. When `derive-spec.yaml` sets no `skills.agent`, ask which agent
   runs these skills: Claude Code (copies in `.claude/skills/`), GitHub Copilot CLI
   (copies in `.github/skills/`), or both. Show the lines you would add, for example:

   ```yaml
   skills:
     agent: copilot
   ```

   and add them (into an existing `skills:` section if there is one) only after a yes.
   Then run `ds2 skills install --json` and `ds2 skills list --json`, and report each
   copy's state. An `edited` copy is the operator's and stays as it is; a
   `not-targeted` copy belongs to the agent no longer chosen and is left in place.
9. Tell the operator that decision sites in Java, C#, Go, JavaScript, TypeScript, Ruby
   and Python are parsed with no extra install, and that `ds2-sites` may later offer to
   add a grammar for C, C++ or Kotlin once a run shows those files. This skill installs
   no grammar.

## Interpreting findings

| Code | Meaning | Do |
|---|---|---|
| `E_CONFIG` | the file has a key ds2 does not define, or a bad value; `source_root`, `target_root` or `judge_priority_counts` means a derive-spec v1 file | name the key; fix it with the operator; a v1 file is renamed and a v2 file written |
| `E_OPENSPEC_MISSING` | no openspec CLI on PATH | needed from `ds2-draft` on; 1.15.0+ for handoff |
| `E_RUNNER_FAILED` | the selected runner's CLI is not installed | install it or pick another runner |
| `W_RUNNER_ISOLATION` | the installed claude lacks a flag that keeps read-only calls away from the legacy repo's own CLAUDE.md, hooks and tools | update claude before a paid run |
| `W_SKILLS_KEPT` | an installed skill was edited, so install kept it | nothing; the operator owns that copy |
| `W_SKILLS_AGENT_UNSET` | no `skills.agent`; the copies already in the workspace decided the agent | ask which agent (step 8) and add the key |
| `W_SKILLS_NOT_TARGETED` | copies for the other agent are left in place and no longer upgraded | say which folder holds them; nothing to do unless the operator wants them gone |

## Pause points

- Before writing or extending `derive-spec.yaml`: show the text and ask.
- Before adding `skills.agent`: show the lines and ask which agent.

## Hand-off

Next: `ds2-extract`. It starts the run, which spends tokens, after its own
confirmation naming the runner, the model and the expected cost.
