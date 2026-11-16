# Tasks

## 1. Dependencies and the grammar registry (D2, D5, D8)

- [x] 1.1 Add `tree-sitter` and the Java, C#, Go, JavaScript, TypeScript and Ruby grammar packages to `[project] dependencies` with compatible-release bounds and run `uv lock`; verify `uv sync` in a clean venv and a test that imports each and builds a `Parser` for `java`, `csharp`, `go`, `javascript`, `typescript`, `tsx` and `ruby`.
- [x] 1.2 Add a grammar registry in `sites/` mapping each language to its suffixes, source (`core` | `on-demand`), package name, pinned version (on-demand only) and loader (TypeScript's package gives both `typescript` and `tsx`); C (`.c`, `.h`), C++ (`.cc`, `.cpp`, `.cxx`, `.hpp`) and Kotlin (`.kt`, `.kts`) as on-demand; `load(language) -> Language | Unavailable(reason)` that never raises; verify unit tests that every core language loads, a missing on-demand package returns `Unavailable("missing")`, and a loader raising `ValueError` (ABI mismatch, simulated) returns `Unavailable("unusable")`.
- [x] 1.3 Register `W_SITES_PARSE_PARTIAL`, `W_SITES_PARSER_MISSING`, `W_SITES_PARSER_UNUSABLE`, `W_SITES_PARSER_INSTALL_FAILED` and `W_SITES_FINDER_CHANGED` in `findings.py`; verify the findings-registry test.
- [x] 1.4 Green gate: `uv run pytest -q tests/test_sites.py tests/test_findings*.py && uv run ruff check`.

## 2. Tree-sitter finders (D1, D3, D4, D10)

- [x] 2.1 Add a tree-sitter finder module with per-language node mappings (`branch`, `raise`) as data, walking the tree and returning `(line, kind)` pairs plus the unparsed line ranges (merged spans of `ERROR` and missing nodes); verify per-language fixtures under `tests/fixtures/sites/` for Java, C#, Go, JS, TS, TSX and Ruby each asserting exact lines, including a commented-out branch, a branch inside a string, `&&`/`||` (no site), `catch`/`rescue` (branch), Ruby modifiers and `raise`/`fail`, and Go `panic` (raise) vs `errors.New` (no site).
- [x] 2.2 Add the route matchers per the decision-site-inventory route requirements (annotation/attribute/decorator by name; calls by last name segment plus the path-shaped guard `^/` or `^[A-Z]+ /`; Ruby receiverless verbs with the guard, without it in `config/routes.rb` and `config/routes/**/*.rb`, and `resources`/`resource`/`root` without); verify fixtures for every row of the table: `@GetMapping` bare, `@Path("/x")`, `[HttpGet]`, `app.MapGet("/x", …)`, `app.get("/orders/:id", …)` vs `cache.get("user:42")`, NestJS `@Get()`, Sinatra `get "/x" do`, `get "about", to: "pages#about"` and `post :cancel` in `config/routes.rb` (routes), `get "orders/1"` in `spec/requests/orders_spec.rb` (no route), `resources :orders`, `root "home#index"`, `mux.HandleFunc("GET /orders/{id}", …)`, `r.GET("/x", …)`, `r.Get("/x", …)`.
- [x] 2.3 Add the C, C++ and Kotlin mappings (`branch`, `raise`: C `abort`/`exit` calls, C++ and Kotlin `throw`; no routes); verify fixtures that run when the grammar is importable and are skipped with a reason otherwise, and that they pass locally with the pinned grammars: `uv run --with tree-sitter-c==0.24.2 --with tree-sitter-cpp==0.23.4 --with tree-sitter-kotlin==1.1.0 pytest -q tests/test_site_parsers.py` (the repo has no CI; the command is documented in the README's Tests section).
- [x] 2.4 Rework `_found_in` to choose per file: Python → `ast` (unchanged); a language with a loadable grammar → tree-sitter, falling back to patterns (or `uninventoried`) when unparsed lines exceed half the file; else patterns; else none; config sites merged as today; return per-file parse-partial data and per-language availability; verify `tests/test_sites.py` cases for a 400-line Java file with one error region (tree kept, ranges reported), a Ruby file over the threshold (`uninventoried`), a Java file over the threshold (finder `pattern`), COBOL unchanged, Python 2 unchanged, and `.c` without its grammar (`uninventoried` + missing).
- [x] 2.5 Update the existing pattern-finder tests whose expectations change now that Java/C#/Go/JS/TS parse (finder value, Go `errors.New`), keeping the pattern tests for the fallback path by forcing an unavailable grammar; verify `uv run pytest -q tests/test_sites.py` passes with no deleted assertion lacking a replacement.
- [x] 2.6 Green gate: `uv run pytest -q tests/test_sites.py && uv run ruff check`.

## 3. The inventory record and build warnings (D7, D8)

- [x] 3.1 Add `parsers: dict[str, ParserRecord]` (`finder`, optional `package`, `version` from `importlib.metadata`) to `SitesFile`, written sorted; verify two builds over the same source and grammars are byte-identical apart from `at`, and that a pre-change `sites.json` (no `parsers`) still loads.
- [x] 3.2 In `build_sites`, read the previous `sites.json` when readable, compare `parsers`, and emit `W_SITES_FINDER_CHANGED` naming each language with old → new; emit `W_SITES_PARSE_PARTIAL` (file, ranges, fallen-back flag), `W_SITES_PARSER_MISSING` (language, file count, `ds2 sites parsers install`) and `W_SITES_PARSER_UNUSABLE` once each with all affected items; verify tests for a pre-change file warning per language, a second identical build with no warning, and the three new warnings with exit code 1 from `ds2 sites build --json`.
- [x] 3.3 Show the `tree-sitter` finder in `sites status`, the report and the tracker wherever `byFinder` or a site's finder is shown today; verify a status/report test over a fixture inventory whose sites mix `tree-sitter`, `pattern` and `config`.
- [x] 3.4 Green gate: `uv run pytest -q tests/test_sites.py tests/test_report*.py tests/test_tracker*.py && uv run ruff check`.

## 4. `ds2 sites parsers` and `parsers install` (D5, D8)

- [x] 4.1 Add `sites.parsers_report(ctx) -> (payload, findings)` listing each language among the run's mined files with file count, finder, source, installed/loadable, package, version and `sys.executable`; languages with no mapping grouped with their suffix and count; verify unit tests for the mixed-estate scenario (Java core installed, Kotlin missing, COBOL pattern, `.rpgle` none) and that no file changes.
- [x] 4.2 Add `sites.install_parsers(ctx) -> (payload, findings)`: the missing on-demand grammars of mined languages only, `uv pip install --python <sys.executable> <pkg>==<ver>` when `uv` is on PATH else `<sys.executable> -m pip install <pkg>==<ver>`, never upgrade/remove, then load each; `W_SITES_PARSER_INSTALL_FAILED` with the installer's last lines on failure; verify tests with a stubbed subprocess for: nothing missing (no subprocess call), one missing installed (exact argv asserted), installer failure (warning, exit 1), installed-but-unloadable (`W_SITES_PARSER_UNUSABLE`).
- [x] 4.3 Add the `ds2 sites parsers` typer group with `list` as the default (`ds2 sites parsers [<run>]`) and `install`, both with the run argument, `--config` and `--json/--no-json`; add both to `_RUN_DIR_COMMANDS`; verify CLI tests for payloads and exit codes, run directory from `output_dir`, and `tests/test_cli_config.py`'s completeness walk.
- [x] 4.4 Green gate: `uv run pytest -q tests/test_sites.py tests/test_cli.py tests/test_cli_config.py && uv run ruff check`.

## 5. Skills (D9)

- [x] 5.1 Add `parsers install` to `GUARDED` in `tests/test_skills.py`; verify a lint test where a paragraph naming `ds2 sites parsers install <run>` without a confirmation word fails and one with "ask" passes.
- [x] 5.2 Update `ds2-sites/SKILL.md`: a first step running `ds2 sites parsers <run> --json`; on `W_SITES_PARSER_MISSING` a popup asking to confirm naming languages, file counts, packages and the interpreter path, then `ds2 sites parsers install <run> --json` on a yes; on a no or `W_SITES_PARSER_INSTALL_FAILED`, build anyway and report the fallen-back languages; findings table rows for the five new codes; verify the skills lint passes.
- [x] 5.3 Update `ds2-setup/SKILL.md` with one sentence that `ds2-sites` may offer grammar installs for languages the run mines; no install step and no `allowed-tools` change; verify the skills lint passes and `allowed_tools()` output is unchanged for every skill.
- [x] 5.4 Green gate: `uv run pytest -q tests/test_skills.py`.

## 6. Docs and the full gate

- [x] 6.1 README: the sites section describes the tree-sitter finders, the route table, the partial-parse rule, `ds2 sites parsers` and `parsers install`, and the two-environments note; verify the README command examples test (if any) and a read-through.
- [x] 6.2 `docs/architecture.md`: a roadmap node and section for this change, noting D1 supersedes D18 (1) and (2) of change 13; verify the mermaid block renders (Mermaid validator or `openspec`-free visual check).
- [x] 6.3 Full gate: `uv run pytest -q && uv run ruff check && openspec validate add-tree-sitter-site-finders --strict`.

## Workflow follow-up

- After apply and verify, archive with `openspec-archive-change`; the archive merges the `site-parsers` spec as new and the `decision-site-inventory` and `operator-skills` deltas.
