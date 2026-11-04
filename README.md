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
- the **openspec** CLI (`npm install -g @fission-ai/openspec`) — only for the render gate (it sends anonymous usage stats;
  `OPENSPEC_TELEMETRY=0` opts out)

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

**Single-repo mode:** when there is no rewrite target yet, run derive-spec in the legacy repo itself —
leave `source_root` unset and set `--output-dir docs`, so rendered specs and reports land under `docs/`
while pipeline state stays in `.derive-spec/`. The `output_dir` key follows the same flag > yaml >
workspace-root resolution; `--output-dir` exists on `render`. Split and single-repo are the same
configuration, not two modes in code.

## The pipeline, start to finish

Run every step in order. A small model can follow this verbatim: each step names the command, the
flags and exactly **when** to include them, what success looks like, and what to do on failure.
`--json` is available on every command — always add it if you parse the output programmatically.
If you are not inside the workspace repo, add `--root <workspace-repo>` to every command.

### Stage 0 — toolchain and workspace (once per repo)

The installed **derive-spec-setup** skill walks this whole stage (plus the Stage 1 scan) with the
single-repo defaults — use it for first-run onboarding; the commands below are what it runs and are
listed so the flow is reproducible by hand.

```sh
derive-spec doctor                                # 1. toolchain check
derive-spec configure --source-root /path/to/legacy-repo   # 2. record where the legacy code lives
     # single-repo (no rewrite target): instead, stay in the legacy repo and run
derive-spec configure --output-dir docs           #    -> specs/reports land in docs/, state in .derive-spec/
```

- `doctor`: success lists JDK, Joern, openspec, Python deps — all present. If it names anything
  missing, install that first; `doctor --json` is machine-readable.
- `configure --source-root`: the legacy repo path must exist. Add `--target-root .` only if the
  workspace is not the current directory. Run once; every later command resolves this path itself.
- `configure --output-dir`: the directory may not exist yet (it is created); a path that cannot be
  created is a usage error. Existing keys (`source_root`, `target_root`) are always preserved.

### Stage 1 — the index and the architecture map (once per source snapshot)

```sh
derive-spec archmap import --modulith .           # 3. seed architecture-map.yaml from @ApplicationModule
derive-spec graph --no-flows                      # 4. build .derive-spec/index/index.json
derive-spec entrypoints list --module <m>/<fp>    # 5. browse what the index found
```

- `archmap import --modulith .` — parse the target's modules. Use `--no-write` first to preview;
  then run again without it to write `architecture-map.yaml`. Warnings go to stderr: fix the causes
  (a module with only technical sub-packages) or accept them. **Then a human curates the
  `purpose:` line of each feature package you will extract** — rewrite it in the legacy app's
  vocabulary; the scoring in stage 2 matches against it.
- `graph --no-flows` — Joern parse of the legacy repo (minutes; large repos: use `--no-flows`).
  Add `--flows` only if you need data-flow facts and can afford the slower second pass.
  Success: `.derive-spec/index/index.json` exists. If the paths are wrong, the error tells you to
  run `derive-spec configure --source-root` again.
- `entrypoints list` — browse. Useful flags: `--module casemanagement/assignment` (one package),
  `--grep <regex>` (name filter), `--unassigned` (not yet placed), `--kind http` (one kind),
  `--limit N`. Use it to pick scope; it changes nothing.

### Stage 2 — assignment (which entry points belong to the package)

```sh
derive-spec assign suggest --json                # 6. scored placements for every unassigned entry point
derive-spec assign set <entry-id> <module>/<fp> --by <your-name>   # 7. place the ones you choose
```

- `suggest` lists scores. Add `--apply` only if you accept every 'auto' suggestion — normally you
  review the JSON and then `assign set` the ones you want, one command per entry point.
- `<entry-id>` is the id from `entrypoints list` (e.g. `http:XController#getThing`); placement is
  `<module>/<feature-package>`. Only assigned entry points get drafted.

### Stage 3 — drafting (the agent loop; one entry point at a time)

```sh
derive-spec init --tools claude                  # 8. install the skills (claude | copilot | codex)
derive-spec context build <entry-id>             # 9. issue a bounded bundle; the JSON prints its bundle id
derive-spec context show <bundle-id> --text      # 10. read the bundle as numbered code
```

- `init --tools claude [--force]` — once per repo; `--force` overwrites edited skill files.
- `context build <entry-id>` — success prints the bundle id and size. Nothing is drafted until you
  build a bundle; the bundle defines what may be cited.
- `context show <bundle-id> --text` — the drafter reads this, never raw files. For big bundles page
  by depth: `--text --depth 2` first, then `--depth 4`, `--depth 6`; `--stub-depth N` lists more
  one-line stubs. If code you need is not shown, run `context expand <bundle-id> --symbol <Class#method>`
  (budget-capped, and the expansion becomes citable). If a `--symbol` name is ambiguous the error
  lists the ids to pass instead.
- The text ends with `## unknowns`: call edges left out because dispatch is ambiguous, methods shown
  only as stubs or trimmed lines, and calls past the depth limit. Code it does not show is unknown, not
  absent. "unknowns — not measured" means the bundle predates the list; `context build` it again.

Then draft one SpecStatements JSON payload per bundle and submit it (quoted heredoc — never `echo`):

```sh
derive-spec submit --stdin --dry-run --json <<'JSON'    # 11. verify the draft; stores nothing
{ "bundle_id": "<bundle-id>", "statements": [ ... ], "decisions": [ ... ] }
JSON
derive-spec submit --stdin --json <<'JSON'              # 12. same payload, minus --dry-run
```

- Always dry-run first. Fix every ERROR and every WARN, resubmit the dry-run, then submit for real.
- Draft rules that the verifier enforces: one statement per business decision or calculation (its
  outcomes and side effects are its scenarios); `requirement` is one line with SHALL/MUST, ≤ 500
  characters; quoted literals must appear in the cited lines; scenarios are WHEN/THEN; every
  `existing_statements` id in the bundle needs a decision
  (`{"id": ..., "action": "keep"|"retire", "reason": ...}`); requirements must not contain legacy
  URLs, class/method names, enum constants or transaction talk (that belongs in evidence/anchors).
  A requirement that says something never happens (SHALL NOT / MUST NOT) sets `"absence": true`.
  Never send `basis`: submit computes it.
- **Draft-only fields** (submit records them on the ledger, never in the statement document):
  - `priority`: `P0` (the system's purpose depends on it, or a wrong result is costly or irreversible;
    needs a one-line `priority_reason`), `P2` (display or convenience) or `P1`. More than one in four
    P0s means re-rate.
  - The rule card: `example` (`{given, when, then}`, one worked example with plainly sample values, not
    checked), `parameters` (`[{name, value}]`: thresholds, rates, code-to-meaning tables), `edge_cases`
    (branch variants) and `suspected_defect` (what looks wrong and what is probably intended — probable
    defects go here, never in a SHALL; the plan must answer each). Quoted strings and numbers in
    `parameters`, `edge_cases` and `suspected_defect` are grounded like the requirement. A revision
    replaces the card (the old one stays in the entry's versions), so carry over what the
    existing-statements digest shows.
- **Submission findings and their remedies:**
  - `E_OUT_OF_CONTEXT` — you cited lines the bundle never showed. Run `context expand` for that
    symbol, or re-cite inside what `context show` displays.
  - `E_ANCHOR_NOT_FOUND` — an anchor is not verbatim in the cited range. Copy the characters
    exactly from the shown lines (whitespace does not matter, characters do).
  - `E_SCHEMA` — wrong shape (too-long requirement, stray key). Fix the JSON shape.
  - `E_PLACEMENT` — the cited method does not belong to the package; re-check the assignment.
  - `W_IMPL_DETAIL` — requirement text contains legacy mechanics. Rewrite in domain language.
  - `W_DECISION_MISSING` — add keep/retire decisions for every listed id.
  - `W_PURPOSE_OVERRIDDEN` — drop the `package_purpose` you supplied; the map wins.
  - `W_ABSENCE_UNDECLARED` — SHALL NOT / MUST NOT without `"absence": true`. Set the flag or reword
    the requirement as a positive rule.
  - `W_ABSENCE_UNPROVEN` — an absence claim sits over code the bundle does not show (the finding names
    it). `context expand` that method and cite it, or drop the requirement and record a gap phrased as
    a decision that names the unknown.
  - `W_PRIORITY_MISSING` — the draft set no `priority`. Add one (a P0 also needs `priority_reason`).
  - `W_EVIDENCE_COMMENT_ONLY` — every cited line is a comment or blank. Cite the code or markup the
    comment describes; a comment says what someone intended, not what the code does.
  - `E_LITERAL_UNGROUNDED` with "rule card <field>" — a quoted string or number in `parameters`,
    `edge_cases` or `suspected_defect` is not in the cited lines. Cite the line that holds it, or drop it.
  - `E_RETRY_EXHAUSTED` — the bundle's retry budget (3) is spent. STOP. Report to a human.
  - `E_BUNDLE_STALE` — the index changed since the bundle was built. `context build` again.
  - `E_REVISE_TARGET` — you revised a statement that is retired/rejected, or would move packages.
    Retire it and draft a fresh one.
- Revise an existing statement by submitting it with `"draft_key": "revise:<ID>"` — it keeps the id,
  replaces the text in place, and clears its judge verdict for re-judging.
- Sanity-check the package doc any time: `derive-spec verify .derive-spec/statements/<module>/<fp>.json`
  (`--strict` for warnings too; exit 0 = clean).
- After rebuilding the index (stage 1 again), run `derive-spec refresh` — it re-anchors evidence
  that moved and marks stale statements for re-drafting.

### Stage 4 — judge and review

```sh
derive-spec judge --dry-run --json                # 13. list what would be judged; asks nothing
derive-spec judge --json                          # 14. ask the local Ollama decision model
derive-spec review list --json                    # 15. the review queue, ranked
derive-spec review set <ID> --status accepted|needs-edits|rejected --by <name> [--note "why"] [--priority P0|P1|P2]
```

- **Priority from the judge.** A third text-only question rates P0/P1/P2; `judge --priority-only` back-fills it.
  It is a suggestion until you measure it (`judge --eval --question priority --json`, against your
  `review set --priority` ratings) and set `judge_priority_counts: true` in `derive-spec.yaml`; even then it
  only fills in statements with no drafted or person's priority. A disagreement with the drafter shows in
  `review list` as "priority disagreement".
- `judge --dry-run` first: it lists the candidates (no model call). Then the real run: one verdict
  (supported / partially_supported / unsupported / contradicted) and one quality label
  (business_rule / implementation_detail / legacy_quirk) per statement. `supported` flips the ledger
  to `judged`; anything else stays `verified` and enters the review queue — **the judge is
  advisory; a human decides.**
- Flags, and when to use them: `--statement <ID>` to judge one statement; `--limit N` for a batch;
  `--quality-only` to label statements judged before the quality question existed;
  `--quality-evidence` to also show the cited code to the quality decision (the verdict question
  always gets it); `--eval --labels <file.json> --json` to score the quality labels against human
  labels (leave-one-out, writes nothing; add `--no-examples` for the baseline).
- Model and server: `DERIVE_SPEC_JUDGE_MODEL=<model>` (default `nimble`, fully local; a `:cloud`
  model needs Ollama 0.40.5+ signed in) and `OLLAMA_HOST=<url>` if the server is remote. If the CLI
  says it cannot reach the judge: start Ollama and pull the model. If the server refuses a cloud
  model: update Ollama, `ollama signin`, or set `DERIVE_SPEC_JUDGE_MODEL=nimble`.
- `review set` records the human decision. `rejected` retires the id forever (draft a fresh
  statement instead); `--quality <label>` also records what kind of requirement it is,
  `--example` promotes its text to a judge example, and `--priority` sets the statement's P0/P1/P2
  (it wins over the drafted one; `--note` is the reason; a later revision clears it with the mark).
- `review list` ranks the queue: judge verdict, quality label and a suspected defect set the rank; within
  a rank P0 comes first, then P1, P2 and unrated, then inferred basis, then id. Each item carries
  `urgency` (`high` for ranks 0–2, else `normal`) and `priority` (`P0`/`P1`/`P2`/`unrated`). **Changed
  2026-10-24:** `priority` used to hold high/normal; that value is now `urgency`.

### Stage 4b — referee and folding

```sh
derive-spec referee briefs --module <m> --fp <fp> --out <dir> --json   # one brief file per statement (+2 per P0)
derive-spec referee record --stdin --json <<'JSON'                     # the subagents' answers
{ "answers": [ ... ] }
JSON
derive-spec fold candidates --module <m>/<fp> --json                   # statements sharing most of their cited code
derive-spec fold --stdin --dry-run --json <<'JSON'                     # then the same without --dry-run
{ "folds": [{"keep": "ID", "fold": ["ID"], "reason": "..."}], "keep_separate": [{"ids": ["ID", "ID"], "reason": "..."}] }
JSON
```

- The **referee** checks that the cited code really does what the requirement says. Run it with the
  `derive-spec-referee` skill: one fresh `derive-spec-referee` subagent per brief, and two separate ones per P0
  statement for the panel (is the P0 justified, is the requirement faithful?).
- Briefs show the whole method when it is at most 60 lines, otherwise the cited lines ±5 plus the signature,
  annotations and every enclosing block's opening line.
- The referee may search the source. A `wrong-citation` answer must quote the real lines verbatim
  (`corrected_anchors`), and `referee record` checks them against the source.
- Verdicts are **advisory**: refuted, wrong citation, a failed panel answer or suspected injection put the
  statement at rank 0 in `review list`; nothing is retired. A revision clears the verdicts.
- **Folding**: `fold candidates` links statements whose shared cited lines cover at least half of the smaller
  one, across packages. The agent folds only true duplicates and answers every other pair `keep_separate`. A
  folded statement is retired with `folded_into`, and its gaps and suspected defects move to the kept
  statement, where the plan must still answer them (`E_PLAN_GAPS`).
- **Findings:**
  - `E_REFEREE_STALE`: the statement changed since its brief; write a new brief.
  - `E_REFEREE_LOCATION`: a corrected location does not exist or does not hold the quoted lines.
  - `E_REFEREE_UNKNOWN`: not a live statement.
  - `E_FOLD_NO_OVERLAP`: the two cite no common code; do not fold them.
  - `E_FOLD_CONFLICT`: an id is kept and folded, or appears in two folds.
  - `E_FOLD_UNKNOWN`: not a live statement.
  - In `proposal check`: `P_REFEREE_MISSING` and `P_P0_PANEL_MISSING` (warnings), and `P_CONTRACT_DISPUTED`
    (an error: a disputed P0 nobody accepted after the dispute).

### Stage 5 — corrections (source review, then revise)

Nothing is corrected on the judge's word alone. Have a reviewer **read the actual legacy code** for
every flagged statement, grade each flag (misread / overstates / understates), and only then revise:

```sh
derive-spec submit --stdin --dry-run --json <<'JSON'   # revise with draft_key "revise:<ID>"
{ "bundle_id": "...", "statements": [ {"draft_key": "revise:RPT-027", ...} ], "decisions": [...] }
JSON
```

Re-submit the revision like any draft (dry-run, fix, real). Re-judge the revised statements with
`judge --statement <ID>`. Keep corrections as re-runnable scripts (a file that calls `submit` with
the same payloads) so the run is reproducible.

### Stage 6 — the proposal plan

```sh
derive-spec proposal facts --module <m> --fp <fp> --json   # 16. computed facts the plan must rest on
derive-spec proposal submit --dry-run --json < plan.json   # 17. validate the plan; stores nothing
derive-spec proposal submit --json < plan.json             # 18. store it
```

- `facts` returns the live statements, every gap, the tables touched, the entry points and the
  target package layout. The plan MUST address every gap (a decision, a planned fix, a deferred
  question, or an out-of-scope item) and cover every statement with a theme — `proposal submit`
  checks both and rejects otherwise.
- Plan shape (the schema enforces limits — keep each string one line): `why` ≤ 600 chars for a PM;
  `themes` (name ≤ 60, summary ≤ 300, `statement_ids`, `layer` backend|frontend);
  `decisions` (question, today, why_it_matters, options, recommendation, decided_by, decide_by,
  if_unanswered, statement_ids); `planned_fixes` (area, fix, today, statement_ids);
  `deferred_questions` (question, statement_ids, optional spec_affecting); `out_of_scope`
  (item, reason); `glossary` (term, meaning); `impact` (users, data, integrations, report_domains);
  `design` (context ≤ 1500, goals, non_goals, decisions [{decision, rationale, alternatives[]}],
  risks [{risk, mitigation}], migration, payload_shapes, schema_changes — a single line);
  `setup_tasks` [{task, verify}]; `delivery`; `fixes_reviewed_by`; `fix_area_reviewers`.
- PM-facing language everywhere except `design`: no code identifiers, no URLs, no class names.

### Stage 7 — render, gate, check

```sh
derive-spec render --mode change --gate --json    # 19. render openspec/changes/derive-<module>-<fp>/ + gate
derive-spec proposal check --module <m> --fp <fp> --json   # 20. definition of done (exit 1 on any error)
openspec validate derive-<module>-<fp> --strict  # 21. OpenSpec's own contract
```

- `render --mode change` renders proposal.md, design.md, tasks.md and the spec deltas from the
  plan + statements. `--gate` runs `openspec validate --strict` per rendered change and **fails on
  zero validated items** — always include it. `--mode baseline` is for already-landed specs.
- `proposal check` is the package's definition of done: artifact contract, coverage, gaps addressed,
  PM and dev both served. **Do not proceed until it reports 0 errors / 0 warnings.**
- proposal.md's `## Behavior Contract` lists the package's P0 requirements; design.md's `## Rule
  Details` shows each statement's worked example, parameters and edge cases. Contract findings:
  `P_CONTRACT_SECTION` (missing or stale contract: re-render), `P_CONTRACT_NEEDS_EDITS` (a P0 reviewed
  as needs-edits: revise it), `P_CONTRACT_UNREVIEWED` (P0s with no review mark), `P_PRIORITY_UNRATED`
  (statements with no priority: `review set --priority` or a `revise:` draft) and `P_P0_SHARE` (more P0s
  than `p0_share_max` in `derive-spec.yaml` allows, default `0.25`; a value outside (0, 1] exits 2).

### Stage 8 — hand-off and the review site

```sh
python3 .derive-spec/viewer/build.py              # 22. rebuild the LAN review site
python3 -m http.server 8641 --bind 0.0.0.0        # 23. serve the workspace root; browse /.derive-spec/viewer/
derive-spec handoff plan|record --stdin|tasks|report   # 24. implementation hand-off (runs in the target repo)
```

- Run `build.py` after every render so the site shows the current packages.
- `handoff plan` produces the implementation plan from the rendered change; `handoff record` adds
  added/modified/satisfied labels with target evidence; `handoff tasks` writes tasks.md; use them
  when the change moves to implementation.

### Two failure rules that override everything

1. `E_RETRY_EXHAUSTED` and unknown-statement errors are STOP conditions: report to a human; never
   loop or delete state to get past them.
2. Never edit `.derive-spec/statements/*.json`, `ledger.json` or `openspec/changes/**` by hand —
   every write goes through `submit`, `review set`, `proposal submit`, or `render`. Manual edits
   break idempotency and the traceability sidecars.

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
