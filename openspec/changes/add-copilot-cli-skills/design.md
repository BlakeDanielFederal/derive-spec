# Design

## Context

- **Shipped skills.** `skills/__init__.py` ships eleven `SKILL.md` files as package
  data (`bundle()`), and `install(into)` writes them to `<into>/.claude/skills/`
  (`SKILLS_SUBDIR`). It keeps a record in `<into>/.derive-spec/skills.json` whose
  `written` table maps each workspace-relative path to the sha256 ds2 last wrote. This
  is the rule by which an untouched copy upgrades and an edited one is kept
  (`W_SKILLS_KEPT`). `inventory(into)` returns one state per skill. The Claude tools
  table is `BASE_TOOLS` plus `EXTRA_TOOLS`, and the lint in `tests/test_skills.py`
  checks each shipped file's `allowed-tools` against `allowed_tools(name)`.
- **Configuration.** `SkillsConfig` has one key, `into`. `CONFIG_KEYS` maps
  `skills install`/`skills list` `--into` to `skills.into`, and every new option needs a
  key (`tests/test_cli_config.py`).
- **Agent-specific wording.** "popup" appears 23 times across the bodies and in
  `ds2-review`'s description. "Claude Code" appears in `ds2-setup` (twice) and
  `ds2-handoff`.
- **Copilot CLI behavior** (from GitHub's Copilot CLI docs: add-skills, allowing-tools,
  CLI command reference):
  - Project skills load from `.github/skills/`, `.agents/skills/`, then
    `.claude/skills/`, and the "first found wins for duplicate names".
  - `allowed-tools` is a "comma-separated list or YAML array of tools that are
    automatically allowed when the skill is active". A tool not listed prompts.
  - Permission patterns are `Kind(argument)`, with the kinds `memory`, `read`,
    `shell` (`shell(git:*)`), `url`, `write` (`write`, `write(src/*.ts)`) and MCP
    server names.
  - An `ask_user` tool exists, and `--no-ask-user` turns it off.
  - Documented frontmatter fields: `name`, `description`, `argument-hint`,
    `allowed-tools`, `user-invocable`, `disable-model-invocation`, and `license` on
    the how-to page.

## Goals / Non-Goals

**Goals:**
- A Copilot CLI operator gets the same chain, text and pre-approvals as a Claude Code
  operator.
- There is one source of truth for the skill text, so the two copies cannot drift.
- An existing Claude workspace keeps working, with no step needed.

**Non-Goals:**
- Supporting Copilot surfaces other than the CLI.
- Detecting which agent is running a skill. The operator says which one, once.
- Removing copies.

## Decisions

### D1 — One shipped text; the Copilot copy is derived at install time

The package keeps shipping today's files, which are the Claude copies.
`render(name, agent)` returns the shipped bytes for `claude`. For `copilot` it returns
the same bytes with the `allowed-tools:` frontmatter line replaced by the Copilot list
(D2). Only that one line differs, so a reviewer can diff the two copies. The
record-and-hash rule works unchanged on rendered bytes: the record stores what was
written, and "installed" means the bytes equal `render(name, agent)`.

The `license`, `compatibility` and `metadata` fields stay in both copies. They are
part of the Agent Skills standard that Copilot follows, and the Copilot docs list
`license`.

Rejected: two shipped trees (`skills/claude/`, `skills/copilot/`). That is eleven
duplicated bodies, which would drift. Rejected: a template body plus frontmatter
generated for both agents. It changes how the shipped files read and lint, for no
gain over one replaced line.

### D2 — The Copilot tools table mirrors the Claude table, kind by kind

```
  Claude                                   Copilot
  Bash(ds2:*)                              shell(ds2:*)
  Bash(uv run ds2:*)                       shell(uv run ds2:*)
  Read                                     read
  Edit(**/derive-spec.yaml)                write(derive-spec.yaml)
  Edit(**/.derive-spec/parity/adapters/**) write(.derive-spec/parity/adapters/*)
  Bash(python .derive-spec/parity/         shell(python .derive-spec/parity/harness.py:*)
       harness.py:*)  (+ python3)          (+ python3)
```

`COPILOT_BASE_TOOLS` and `COPILOT_EXTRA_TOOLS` sit beside the Claude ones, and
`allowed_tools(name, agent="claude")` returns either list. The rendered line is the
list joined by `", "`, the same form as the Claude line. Both entries for the same
skill grant the same kinds of action, which a test checks per skill (shell ↔ Bash,
read ↔ Read, write ↔ Edit).

Rejected: one merged list holding both grammars. Each agent would see entries it
doesn't recognize, and Copilot may read `Bash(...)` as an MCP server named `Bash`.
Rejected: `shell` with no argument. GitHub warns against pre-approving all shell
commands.

### D3 — Copilot copies live in `.github/skills/`

This is Copilot CLI's first project location, so a workspace holding both copies
gives Copilot its own copy and Claude Code its own. The record key carries the
directory (`.github/skills/ds2-review/SKILL.md`), so both sets share one record with
no schema change.

Rejected: `.agents/skills/`. Codex and other agents also read it, and openspec's own
tool configs use it (this repo's environment writes the openspec skills there).
Rejected: relying on Copilot reading `.claude/skills/`. Copilot would not recognize
the tool entries there, so it would prompt on every call.

### D4 — Which agent: flag › key › record › `copilot`

`resolve_agent(flag, key, record)`:
1. `--agent` when given;
2. else `skills.agent` when set;
3. else the agents whose locations hold record keys (`claude`, `copilot`, or `both`
   when both do), warning `W_SKILLS_AGENT_UNSET` with the agents found and the key to
   set;
4. else `copilot`.

Values are `claude | copilot | both`, and anything else is `E_CONFIG`. The config
validates the key, and the flag gets the same check in `_invocation` (exit 2, nothing
written). The warning makes `install` exit 1, like every warning. `list` reports it in
its findings.

Rejected: default `claude`, which keeps today's behavior. The user chose Copilot CLI
as the default. Rejected: switching existing Claude workspaces too. A Claude Code
operator would silently stop getting upgrades, because Claude Code never reads
`.github/skills/`.

### D5 — `ds2-setup` asks once, then installs

Step 8 becomes the following. If `skills.agent` is unset, ask which agent runs the
skills (Claude Code, GitHub Copilot CLI, both), show the two-line `skills:` /
`agent:` addition, write it on a yes (the same rule as setup's other keys), then run
`ds2 skills install --json`, and finally `ds2 skills list --json` to report the
states. The question can't go in step 3's group, which already holds four questions.

The bootstrap: setup itself arrives through a first `ds2 skills install` typed in a
terminal. The README tells a Claude Code user in a fresh workspace to run
`ds2 skills install --agent claude`. With no flag, the copies go to Copilot's
location, per D4 step 4.

### D6 — Copies of an agent not targeted are left and reported (proposed default)

`install` touches only targeted locations. When copies exist (on disk or in the
record) under a location that is not targeted, it warns `W_SKILLS_NOT_TARGETED` once,
naming the agent and the directory. Their record entries are kept, so retargeting
later still knows what ds2 wrote. `inventory` returns `not-targeted` for each such
copy that exists.

Rejected: deleting untouched copies. So far `install` has never deleted anything, and
keeping it that way keeps it easy to trust. Stale copies are harmless: Copilot
prefers `.github/skills/`, and Claude never reads it.

### D7 — `skills list` payload: per-agent copies, `state` kept

Each skill row keeps `state`, the state of the first targeted agent's copy in the
order `copilot`, `claude`. This keeps readers that use `state` working, such as
`ds2-setup` step 8. Each row also gains
`copies: [{agent, path, state}]` for every targeted or present location. The payload
gains `agent` (the resolved target). The human output prints one line per skill with
each copy's state.

### D8 — Agent-neutral text, enforced by the lint

Bodies and descriptions say "ask" (and "at most four questions at a time") where they
said "popup". `ds2-setup`'s "the operator's Claude Code session" becomes "the
operator's agent session". `ds2-handoff`'s apply note names openspec's apply skill
without an agent. The `ANTHROPIC_API_KEY` note stays, because it is about the
`claude` runner, and its "start Claude Code and ds2" becomes "start ds2". The lint
fails on `popup` anywhere in a shipped file, and on `Claude Code` in a sentence that
does not also name Copilot CLI (setup's agent question names both, which assumes
neither). `CONFIRM` keeps `popup`
as an accepted word, so older edited copies still pass.

## Compatibility

- **Additive:**
  - the `skills.agent` key and the `--agent` flag
  - the `.github/skills/` copies
  - the `copies` and `agent` fields in the list payload
  - the `not-targeted` state
  - two new warning codes
- **Unchanged:** existing Claude workspaces. The record holds `.claude/skills/` keys,
  so D4 step 3 keeps targeting Claude. The record's schema and the shipped Claude copy
  format are the same as before, apart from the body rewording.
- **Breaking:** a fresh workspace with no key gets Copilot copies. A Claude Code user
  needs `--agent claude` or `skills.agent: claude`. The README and the proposal say so.
- **Upgrades:** every installed Claude copy reports `outdated` after this release,
  because the body wording changed. The next `install` upgrades untouched copies, as
  for any text change.

## Risks / Trade-offs

- [`shell(uv run ds2:*)` has a three-word command stem, while the docs only show
  single-word stems with `:*`] → If Copilot doesn't match it, `uv run ds2` calls
  prompt, but bare `ds2` stays pre-approved, and the README recommends `ds2` on PATH
  anyway. Verify on a machine with Copilot CLI (task 6.1).
- [How `write(.derive-spec/parity/adapters/*)` globs] → The docs show
  `write(src/*.ts)` for allows and say deny rules have "no glob support yet". If the
  glob doesn't apply, adapter edits prompt, which fails safe. Verify (task 6.1).
- [`write(derive-spec.yaml)` matching a file above the working directory] → The docs
  describe exact or trailing-path-segment matches for writes. Same verification.
- [Unknown frontmatter fields] → Copilot's docs don't say whether unknown fields are
  ignored. `compatibility` and `metadata` are Agent Skills standard fields. If Copilot
  rejected them, `copilot skill list` would show it in the verification step, and the
  Copilot render could then drop them.
- [The default flip surprises Claude users in new workspaces] → The README install
  section leads with the agent choice, and `ds2-setup` asks.

## Open Questions

- Whether the verification on a Copilot CLI machine (task 6.1) should feed back as a
  small follow-up change, or be folded into this one before archive. It changes only
  table entries, not requirements.
