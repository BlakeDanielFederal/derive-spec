# Design

## Context

- `src/derive_spec_v2/sites/finders.py` holds three finders: `python_sites` (stdlib
  `ast`), `pattern_sites` over the `LANGUAGES` suffix table (COBOL, Java, C#, JS/JSX,
  TS/TSX, Go, plus Python as fallback) and `config_sites` (`sites.patterns`).
  `sites/__init__.py::_found_in` picks ast → pattern → none per file, then merges config
  sites; a file nothing covers goes to `uninventoried`.
- `SitesFile` (`models/sites.py`) records `files`, `uninventoried`, `byFinder` and the
  sites. Site ids are `file:line:kind[#n]`; dispositions are selectors (id, file or
  `file:a-b`) re-applied on every rebuild (D19 of change 13).
- `shards.py::SOURCE_EXT` mines ~60 extensions; `.rb`, `.kt`, `.c`, `.cpp` and others
  are mined but have no finder.
- Runtime dependencies are `typer`, `pydantic`, `pyyaml`, `filelock`; Python ≥ 3.12.
  ds2 runs either from a checkout (`uv sync`, `uv run ds2`) or as a uv tool on PATH
  (`uv tool install <checkout>`), often both — two environments.
- PyPI (2026-11-16): `tree-sitter` 0.26.1 (abi3 wheels), `tree-sitter-java` 0.23.5,
  `-c-sharp` 0.23.5, `-go` 0.25.0, `-javascript` 0.25.0, `-typescript` 0.23.2 (provides
  `typescript` and `tsx`), `-ruby` 0.23.1, `-c` 0.24.2, `-cpp` 0.23.4, `-kotlin` 1.1.0.
  No COBOL, RPG, PL/I or Natural grammar.
- Every new CLI option needs a `derive-spec.yaml` key or a recorded command-line-only
  reason (`cli-configuration`); every finding code is registered in `findings.py`.

## Goals / Non-Goals

**Goals:**
- Exact branch/raise/route sites for the languages legacy estates most often hold,
  with no install step for them.
- A closed, pinned, testable set of languages: each one a mapping, a pin and a fixture.
- The inventory says which finder and grammar produced it, so a changed denominator is
  never silent.

**Non-Goals:**
- A general tree-sitter query language for operators (`sites.patterns` stays regex).
- Detecting the install method of ds2 or reinstalling ds2 itself.
- Parsing anything but mined legacy files.

## Decisions

### D1 — Tree-sitter replaces line patterns for languages with a grammar (supersedes D18 (1) and (2) of add-drafted-acts-and-extraction-guards)

A language with a ds2 mapping and a loadable grammar is parsed; its sites name finder
`tree-sitter`. Line patterns stay as the fallback (D4, D8). D18's other parts stand:
Python by `ast`, patterns-only rejected, shipped write detection rejected.

Rejected: keeping regexes (D18's choice) — they cannot see strings and comments, miss
one-line forms, and give no routes outside Python. Rejected: a bundled language pack —
one large wheel whose language list we could not confirm (COBOL unverified) and whose
version moves every grammar at once.

### D2 — Core grammars are plain dependencies

`tree-sitter` plus the Java, C#, Go, JavaScript, TypeScript and Ruby grammar packages go
in `[project] dependencies` with compatible-release bounds; `uv.lock` pins them. The
prebuilt abi3 wheels need no compiler, which was D18's cost.

Rejected: optional extras (`derive-spec[java]`) — durable for uv tools only, while the
README's `uv sync` drops an extra not passed every time, and selecting the install
command per install method is heuristic. Rejected: installing every grammar on demand —
an install step and a network dependency for the commonest languages.

### D3 — Routes by shape: annotations by name, calls by name plus a path-shaped string

The route table is the spec's (decision-site-inventory, the per-language route
requirements). Annotation/attribute/decorator matchers need only the name
because a bare `@GetMapping` is a route; call matchers need the path guard (`/…` or
`METHOD /…`) because `get`/`Get` are everyday method names. Ruby `resources`,
`resource` and `root` need no guard: their names are route-only. In a Rails routes
file (`config/routes.rb`, `config/routes/**/*.rb`) the receiverless verb calls need no
guard either: Rails paths are usually written without a leading `/` (`get "about",
to: "pages#about"`, `post :cancel`), and inside that file a receiverless `get` means
nothing else. This is the one matcher keyed on the file path. Matching is on the
callee's last name segment (`app.get`, `router.get`, `r.Get` alike). A site is a line,
so `resources :orders` is one site even though it expands to seven endpoints.

Why routes but not writes (D18 (4) stands): a route is one syntax node — a verb-named
call or annotation with a literal path. A write depends on what the receiver is
(`order.save()`, `session.add(x)`), which needs types and framework knowledge.

Rejected: routes for on-demand languages now — no route table was agreed for them;
`sites.patterns` with `kind: route` covers them. Rejected: dropping the Ruby path
guard everywhere — receiverless `get`/`post` are also request-spec and controller-test
calls (`get :show`, `get "orders/1"`), which would become routes. Rejected: the guard in
routes files too — it misses most Rails routes.

### D4 — A partly parsed file keeps its tree; past half, it falls back

Tree-sitter never fails; it emits `ERROR` and missing nodes. Unparsed lines are the
union of the line spans of `ERROR` nodes and missing nodes. At most half the file's
lines unparsed: use the tree, warn `W_SITES_PARSE_PARTIAL` with merged ranges. More
than half: the language's patterns if any, else `uninventoried`, named in the same
warning as fallen back.

Rejected: any error → whole file to patterns — one odd line loses the parser, and Ruby
has no patterns. Rejected: patterns only inside error regions — two finders per file
and regexes run on fragments cut mid-statement.

### D5 — On-demand grammars: a mapping, a pin and a fixture

C, C++ and Kotlin ship node mappings and one pinned package each (a table beside the
mappings, not in `pyproject`). `branch` and `raise` only: C `raise` is a call to
`abort` or `exit`; C++ and Kotlin `throw`. A later language joins by adding the same
three things; nothing else changes.

`ds2 sites parsers install <run>` installs into `sys.executable`: `uv pip install
--python <sys.executable> <pkg>==<ver>` when `uv` is on PATH, else `<sys.executable> -m
pip install <pkg>==<ver>`. It installs only missing grammars of on-demand languages the
run mined, never upgrades or removes, then imports and loads each to confirm. Both
commands take the run directory like `sites build` and have no other option, so
`--json` and `--config` are their only keys (already global).

Rejected: the skill running the package manager — a new `allowed-tools` entry broad
enough for every install method lets the skill install anything. Rejected: installing
any grammar package name the operator gives — ds2 cannot map node types it does not
know.

### D6 — Python, COBOL and languages with no grammar stay as they are

Python keeps `ast` (it is exact and needs nothing). COBOL keeps its patterns. RPG,
PL/I, Natural, JCL, VB and every other mined language without a finder stay
`uninventoried` with `W_SITES_UNINVENTORIED`.

### D7 — The inventory records its parsers; a change warns

`SitesFile` gains `parsers: {language: {finder, package?, version?}}` for the
languages among inventoried files, written in sorted order. Versions come from
`importlib.metadata`. Before writing, `sites build` reads the existing `sites.json`
(if any, and readable) and compares; differences warn `W_SITES_FINDER_CHANGED`. A
`sites.json` with no `parsers` field (written before this change) compares as "every
language: unknown", which warns once for each language present.

Rejected: refusing a rebuild whose parsers changed — nothing downstream is keyed on
the old set (ids and selectors carry over), so a warning is enough.

### D8 — Grammar failures degrade

Not installed (on-demand) → `W_SITES_PARSER_MISSING`; installed but not loadable
(import error, ABI mismatch) → `W_SITES_PARSER_UNUSABLE`; installer non-zero →
`W_SITES_PARSER_INSTALL_FAILED` with its last message lines. Each exits 1 at most, and
the language falls back per D4. A core grammar that will not load is treated the same
way, so an exotic platform still gets an inventory.

### D9 — Skills: ds2-sites asks, ds2-setup mentions

`ds2-sites` runs `ds2 sites parsers <run> --json` before `sites build` and asks one
popup naming the languages, file counts, packages and the interpreter path (so an
operator with two ds2 environments sees which one changes). `ds2-setup` adds a sentence
only; setup runs before any run exists, so the mined language set is unknown there. The
skills lint's `GUARDED` phrases gain `parsers install`; no `allowed-tools` changes.

### D10 — Mapping details (settled at review)

- `catch` (Java, C#, JS/TS, C++, Kotlin) and Ruby `rescue` are `branch`: error paths are
  where rejection rules live.
- `&&`/`||` are not sites, as for Python.
- Go `if`/`switch` arms/`select` cases are `branch`; `panic(...)` is `raise`.
  `errors.New`/`fmt.Errorf` (today's Go raise patterns) are not: under a parser they
  are expressions, not decisions; the `if err != nil` beside them is the site.
- Ruby modifiers (`x if y`, `x unless y`, `x while y`) are `branch`; `case`/`when`/`in`
  arms are `branch`; the ternary is `branch`.
- Lines are 1-based start lines of the matched node, as for `ast`.

## Compatibility

- **Additive**: the `tree-sitter` finder value, the `parsers` field (old readers ignore
  it — `SitesFile` is not strict), the new finding codes, the `ds2 sites parsers`
  commands.
- **Changes on rebuild**: Java/C#/Go/JS/TS sites move from `pattern` to `tree-sitter`;
  some lines a regex matched disappear (strings, comments, Go `errors.New`) and some
  appear (one-line forms, routes, `catch`). Ruby files leave `uninventoried`. Ids keep
  their form, so selector dispositions re-apply; a disposition whose sites vanished
  shows as `W_SITES_STALE_SELECTOR`, as today. `W_SITES_FINDER_CHANGED` says why.
- **No migration**: nothing is rewritten until `ds2 sites build` runs again.

## Risks / Trade-offs

- [Install lost on `uv sync` or `uv tool upgrade`] → on-demand grammars only; the next
  `sites build` warns `W_SITES_PARSER_MISSING` and `W_SITES_FINDER_CHANGED`, and the
  skill offers the install again.
- [Two ds2 environments] → the payload and the popup name the interpreter path; the
  skill calls `ds2` the same way for `parsers install` and `sites build`.
- [Grammar ABI drift against `tree-sitter` 0.26] → the lock pins core grammars and a
  test loads each; on-demand pins are tested locally with `uv run --with <pinned grammars> pytest` (README, Tests) — the repo has no CI.
- [Rails routes drawn from files outside `config/routes*`] (an engine's own
  `config/routes.rb` is covered; a custom `draw` path is not) → `sites.patterns` route
  entries for that file.
- [Route false positives such as `cache.get("/tmp/x")`] → cheap to dismiss with
  `ds2 sites set … not-a-rule`.
- [Install size grows by seven wheels] → accepted (D2).

## Open Questions

- Exact compatible-release bounds for each core grammar, chosen when locking.
