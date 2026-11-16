# Proposal

## Why

The eleven ds2 operator skills only work fully in Claude Code. They install into
`.claude/skills/`, pre-approve their commands in Claude Code's permission grammar
(`Bash(ds2:*)`, `Edit(**/derive-spec.yaml)`), and tell the agent to ask "in a popup".
GitHub Copilot CLI reads the same `SKILL.md` format, but it pre-approves tools in its
own `Kind(argument)` grammar (`shell(ds2:*)`, `write(PATH)`). Copilot CLI does load
`.claude/skills` copies, but it doesn't recognize their tool entries, so it would ask
before every `ds2` call. An operator using Copilot CLI should get the same chain with
the same pre-approvals.

## What Changes

- **One agent-neutral body, frontmatter per agent** (D1). The shipped `SKILL.md` texts
  stop naming one agent: "ask in a popup" becomes "ask", which Claude Code's
  question popup and Copilot CLI's `ask_user` tool both serve, and the Claude-only
  wording is generalized. `ds2 skills install` renders the frontmatter for the agent
  it installs for. Claude copies keep today's `allowed-tools`, and Copilot copies get
  the same permissions in Copilot's grammar (D2): `shell(ds2:*)`, `shell(uv run ds2:*)`
  and `read`, plus `write(derive-spec.yaml)` for `ds2-setup` and `ds2-sites`, a
  `write(...)` rule for the adapters folder in `ds2-adapters`, and the two
  `shell(python[3] .derive-spec/parity/harness.py:*)` rules in `ds2-legacy-check`.
- **Copilot copies go to `<dir>/.github/skills/ds2-*/SKILL.md`** (D3). Copilot CLI
  loads `.github/skills` before `.claude/skills` ("first found wins for duplicate
  names"), so a workspace can hold both copies, and each agent reads its own.
- **A new `skills.agent` key and `--agent` flag** on `ds2 skills install` and
  `ds2 skills list`, taking `claude`, `copilot` or `both` (D4). **The default is
  `copilot`.** With no key, a workspace whose skills record already holds Claude copies
  keeps getting Claude copies, and `W_SKILLS_AGENT_UNSET` says to set the key, so an
  existing Claude workspace is never switched silently.
- **`ds2-setup` asks which agent runs the skills** (D5) when the config doesn't say.
  It writes `skills.agent` to `derive-spec.yaml` after showing the text, then installs
  for that agent.
- **`ds2 skills list` reports each agent's copies** (D6). Copies for an agent that is no
  longer targeted are reported as `not-targeted`. `install` leaves them in place,
  warns `W_SKILLS_NOT_TARGETED` once, and never deletes anything.
- **The skills lint** checks that the shipped bodies are agent-neutral, and that the
  rendered Copilot frontmatter matches the Copilot tools table.

**BREAKING (fresh workspaces only):** `ds2 skills install` with no `skills.agent` and
no prior Claude install now writes Copilot copies under `.github/skills/`. Claude Code
doesn't read that folder, so a Claude Code operator in a new workspace sets
`skills.agent: claude` or passes `--agent claude`. Workspaces that already hold Claude
copies are unaffected (D4).

**Proposed default, open to revision at review:** when the target agent changes, the
copies for the old agent are left in place and reported, not deleted (D6).

### Out of scope

- VS Code agent mode, Visual Studio, JetBrains, and the Copilot cloud agent: the cloud
  agent has no operator to answer the pause points mid-run.
- Copilot prompt files (`.github/prompts/*.prompt.md`), custom agents
  (`.github/agents/*.agent.md`) and `copilot-setup-steps.yml`.
- Installing through `copilot skill add` or personal skill folders (`~/.copilot/skills`).
- Pruning or deleting the copies of an agent that is no longer targeted.
- The runner layer: `runner.type: copilot` (ds2 calling `copilot -p`) is separate and
  unchanged. Either operator agent can use any runner.

## Capabilities

### New Capabilities
<!-- none: the agent choice belongs to the operator skills capability -->

### Modified Capabilities
- `operator-skills`:
  - shipped skills are agent-neutral, with frontmatter rendered per agent
  - install and list work per agent, with Copilot copies in `.github/skills/`
  - `skills.agent` / `--agent`, defaulting to `copilot`, while an existing Claude
    install is kept
  - `ds2-setup` asks which agent runs the skills
  - copies for an agent no longer targeted are reported as `not-targeted`
  - the review skill's "per popup" wording becomes agent-neutral

## Impact

- `src/derive_spec_v2/skills/__init__.py`:
  - an agent table holding each agent's location and tools
  - frontmatter rendering per agent
  - agent resolution in `install` and `inventory`
  - the new findings
- `src/derive_spec_v2/skills/*/SKILL.md`: agent-neutral wording, and the `ds2-setup`
  agent question.
- `src/derive_spec_v2/config.py` (`SkillsConfig.agent`) and `src/derive_spec_v2/cli.py`
  (`--agent`, `CONFIG_KEYS`, list payload); `derive-spec.yaml.example`.
- `src/derive_spec_v2/findings.py`: `W_SKILLS_AGENT_UNSET`, `W_SKILLS_NOT_TARGETED`.
- `tests/test_skills.py`, `tests/test_cli_config.py`; README "Claude Code skills"
  section; `docs/architecture.md` roadmap.
- The `operator-skills` Purpose names Claude Code. It gets updated at archive time,
  since a delta cannot change a Purpose.
