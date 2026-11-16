# Tasks

## 1. Agents, rendering and the Copilot tools table (D1, D2, D3)

- [ ] 1.1 Add the agent table to `skills/__init__.py`: `AGENTS = ("copilot", "claude")`, the location of each (`.github/skills`, `.claude/skills`), `COPILOT_BASE_TOOLS` / `COPILOT_EXTRA_TOOLS` per D2, `allowed_tools(name, agent="claude")`, and `skill_rel(name, agent)`. Verify with unit tests that `allowed_tools(n, "copilot")` equals the D2 table for all eleven skills, and that only `ds2-legacy-check` has `harness.py` and only `ds2-adapters` has `adapters`.
- [ ] 1.2 Add `render(name, agent) -> bytes`: the shipped bytes for `claude`; for `copilot`, the same bytes with only the `allowed-tools:` frontmatter line replaced by the `", "`-joined Copilot list. Verify with tests that, for each skill, the two renders differ in exactly one line, the Copilot frontmatter parses with the same `name`, `description`, `license`, `compatibility` and `metadata`, and its `allowed-tools` splits into `allowed_tools(name, "copilot")`.
- [ ] 1.3 Add a test pairing the two tables kind by kind for every skill (Bash ↔ shell, Read ↔ read, Edit ↔ write, with the same command or path stem). Verify that it fails when an entry is planted in only one table.
- [ ] 1.4 Green gate: `uv run pytest -q tests/test_skills.py && uv run ruff check`.

## 2. Agent resolution, install and inventory (D4, D6, D7)

- [ ] 2.1 Add `resolve_agent(flag, key, record) -> (targets, findings)` per D4: flag › key › the agents whose locations the record's keys hold (warning `W_SKILLS_AGENT_UNSET`) › `copilot`. Register `W_SKILLS_AGENT_UNSET` and `W_SKILLS_NOT_TARGETED` in `findings.py`. Verify unit tests for each branch: an empty record gives copilot with no warning; Claude keys give claude with the warning; keys for both agents give both with the warning; a key overrides the record; a flag overrides the key.
- [ ] 2.2 Change `install(into, targets)` to write `render(name, agent)` under each targeted location, using the existing keep-when-edited rule per path. Keep record entries for locations that aren't targeted, and warn `W_SKILLS_NOT_TARGETED` once per non-targeted agent with copies on disk or in the record. Never delete. Verify tests for: a fresh Copilot install (eleven files under `.github/skills/`, none under `.claude/skills/`); `both` (twenty-two record hashes); a Claude-to-Copilot move (`.claude` bytes untouched, warning, record keeps the Claude keys); an edited Copilot copy kept with `W_SKILLS_KEPT`; and a Copilot copy at the old text upgraded.
- [ ] 2.3 Change `inventory(into, targets)` to return, per skill, the state of each targeted or present location, adding `not-targeted` to `STATES`. Verify the mixed-states scenario for the Claude location, a `not-targeted` Claude copy under `--agent copilot`, and that nothing is written.
- [ ] 2.4 Green gate: `uv run pytest -q tests/test_skills.py tests/test_findings.py && uv run ruff check`.

## 3. Configuration and CLI (D4, D7)

- [ ] 3.1 Add `SkillsConfig.agent: Literal["claude", "copilot", "both"] | None = None`, its `CONFIG_KEYS` entries (`("skills install", "agent")`, `("skills list", "agent")` → `skills.agent`), and the commented line in `derive-spec.yaml.example`. Verify the example key-set test, `tests/test_cli_config.py`'s completeness walk, and an `E_CONFIG` for `skills.agent: vscode`.
- [ ] 3.2 Add `--agent` to `ds2 skills install` and `ds2 skills list`, resolved through `_invocation`, then `resolve_agent` with the loaded record. A value outside the three is `E_CONFIG`, exit 2, with nothing written. The install payload gains `agent`. The list payload gains `agent` and each row's `copies: [{agent, path, state}]`, keeps `state` per D7, and the human output prints every copy's state. Verify CLI tests for both commands: fresh default, an existing Claude workspace with the warning (exit 1), `--agent both`, `--agent bogus` (exit 2, no files), `skills.agent` from a config file next to `skills.into`, and the list payload shape.
- [ ] 3.3 Green gate: `uv run pytest -q tests/test_skills.py tests/test_cli.py tests/test_cli_config.py tests/test_config.py && uv run ruff check`.

## 4. Agent-neutral skill text and the setup question (D5, D8)

- [ ] 4.1 Reword every shipped `SKILL.md` per D8. Replace each "popup" with "ask", "a question", or "at most four questions at a time". Make the `ds2-review` description neutral. Change "Claude Code session" to "agent session" in `ds2-setup`, make the `ds2-handoff` apply note name openspec's apply skill only, and change the `ANTHROPIC_API_KEY` note to "start ds2 with it unset". Verify that the skills lint passes and that `grep -ri "popup\|claude code" src/derive_spec_v2/skills/*/SKILL.md` is empty.
- [ ] 4.2 Extend the lint: any `popup` or `Claude Code` in a shipped file fails, naming the skill and the word. `CONFIRM` keeps accepting `popup`. Verify planted-text tests for both words, and that the shipped set passes.
- [ ] 4.3 Rewrite `ds2-setup` step 8 per D5: when `skills.agent` is unset, ask Claude Code / GitHub Copilot CLI / both; show the `skills:` / `agent:` lines; add them after a yes; run `ds2 skills install --json`, then `ds2 skills list --json`. Add the `W_SKILLS_AGENT_UNSET` and `W_SKILLS_NOT_TARGETED` rows to its findings table, and a pause point before writing the key. Verify the lint and a text-level test for the "A Copilot operator" scenario: question, shown lines, write after yes, install.
- [ ] 4.4 Green gate: `uv run pytest -q tests/test_skills.py`.

## 5. Docs and the full gate

- [ ] 5.1 README: the "Claude Code skills" section becomes "Operator skills (Claude Code, Copilot CLI)". It covers: the agent choice first (`--agent`, `skills.agent`, default `copilot`); the two locations and Copilot's load order; the Claude ↔ Copilot tools table; the existing-Claude-workspace rule; `not-targeted`; the BREAKING note for fresh Claude workspaces; and the configuration table row for `--agent`. Verify the README examples and the config-documentation tests in `tests/test_cli_config.py`.
- [ ] 5.2 `docs/architecture.md`: a roadmap node for this change and a short section with the agent-resolution diagram. Verify the mermaid block with the Mermaid validator.
- [ ] 5.3 Full gate: `uv run pytest -q && uv run ruff check && uv run ruff format --check && openspec validate add-copilot-cli-skills --strict`. The one pre-existing root-only failure in `test_acts_harness.py` is acceptable.

## 6. Verification on a Copilot CLI machine

- [ ] 6.1 With Copilot CLI installed and signed in, in a workspace from `ds2 skills install --agent copilot`: `copilot skill list --json` lists the eleven `ds2-*` skills from `.github/skills` with no frontmatter errors. In a session using `/ds2-status`, check four things: `ds2 status --json` runs without a prompt; `uv run ds2 status --json` runs without a prompt (the multi-word stem); `ds2-setup` writes `derive-spec.yaml` without a prompt; and `ds2-adapters` writes under `.derive-spec/parity/adapters/` without a prompt. Record the outcome in this task. For any check that prompts, adjust only the Copilot tools table entry (D2) and its test, or note it as a known prompt in the README.

## Workflow follow-up

- At archive, rewrite the `operator-skills` Purpose so it names both agents. A delta cannot change a Purpose.
