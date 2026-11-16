# Proposal

## Why

The decision-site inventory is the denominator for "what extraction has not accounted
for", but outside Python it is built from line regexes (D18 of
`add-drafted-acts-and-extraction-guards`). A regex cannot tell a `switch` in a string
from a live one, misses one-line forms, finds no routes at all for Java, C#, JS/TS or Go,
and Ruby — mined by `shards.py` today — has no finder, so every Ruby file is
`uninventoried`. Prebuilt tree-sitter wheels now exist for every major platform with no
compiler involved, which removes the build pain D18 rejected tree-sitter for.

## What Changes

- **Tree-sitter finders for six core languages** — Java, C#, Go, JavaScript, TypeScript
  (incl. TSX) and Ruby — shipped as regular package dependencies, so every install has
  them (D1, D2). Each site they find names the finder `tree-sitter`. Python stays on the
  stdlib syntax tree; COBOL keeps its line patterns (D6).
- **Routes for every core language** (D3): Spring and JAX-RS annotations, ASP.NET
  attributes and minimal-API `Map*` calls, Express/Koa/Fastify verb calls and NestJS
  decorators, Rails/Sinatra verb calls and `resources`/`resource`/`root`, and Go
  `net/http`/mux/gin/echo/chi/fiber registrations. Call-shaped matchers require a
  path-shaped string; annotation-shaped matchers match by name. In Rails routes files
  (`config/routes.rb`, `config/routes/**`) verb calls need no leading `/`, so
  `get "about", to: "pages#about"` is a route. Shipped write detection
  stays rejected.
- **Partly parsed files** (D4): a tree with error regions is kept; its sites come from
  the tree and `W_SITES_PARSE_PARTIAL` names the file and the unparsed line ranges. When
  more than half a file's lines are unparsed, the file is treated as not parsing — the
  language's line patterns if it has them, else `uninventoried`.
- **On-demand grammars** (D5): C, C++ and Kotlin get node mappings in ds2 but their
  grammar wheels are not dependencies. `ds2 sites parsers <run>` lists, for the
  languages the run mined, which grammar each would use and whether it is installed;
  `ds2 sites parsers install <run>` installs the pinned wheels for the missing ones into
  the interpreter ds2 runs in. `ds2 sites build` warns `W_SITES_PARSER_MISSING` per
  language that has a mapping but no installed grammar, and those files fall back to
  patterns or `uninventoried` as before.
- **The inventory records its parsers** (D7): `sites.json` gains a per-language record
  of the finder and grammar version used; a rebuild whose record differs from the last
  one warns `W_SITES_FINDER_CHANGED`.
- **Failures degrade** (D8): a failed install or a grammar that will not load is a
  warning (exit 1) and the language falls back; nothing exits 2 for want of a parser.
- **Skills** (D9): `ds2-sites` offers `ds2 sites parsers install` after a confirmation
  naming the languages and packages; `ds2-setup` mentions that `ds2-sites` may offer it.
  No `allowed-tools` entry is added: the install runs through `ds2`. The skills lint's
  confirmation rule gains `parsers install`.

**Settled with the user at review** (2026-11-16): the on-demand first batch (C, C++,
Kotlin; `branch` and `raise` only); the half-file threshold; `W_SITES_FINDER_CHANGED` as a
warning rather than a refusal; `catch`/`rescue` as `branch` in every core language and
`&&`/`||` not sites; Go `errors.New`/`fmt.Errorf` no longer `raise` sites (`panic` is);
C `raise` = `abort`/`exit` calls (D10).

### Out of scope

- The modernized/target stack: the inventory reads only the legacy files the run mined.
- Shipped `write` detection (still `sites.patterns` only, as in D18).
- Grammars for COBOL, RPG, PL/I, Natural, JCL or VB: none is on PyPI; COBOL keeps its
  patterns and the rest stay `uninventoried`. Checking whether a bundled language pack
  covers COBOL is a separate spike.
- Routes for on-demand languages, and frameworks outside the route table (Struts, JSF,
  Laravel, Grape, Django `path()`): `sites.patterns` with `kind: route` covers them.
- Packaging grammars as extras or reinstalling ds2 with them; ds2 never upgrades or
  removes packages.

## Capabilities

### New Capabilities
- `site-parsers`: which languages ds2 parses with tree-sitter (core vs on demand), how an
  operator sees and installs the grammars a run needs, and how a missing, failed or
  unloadable grammar degrades.

### Modified Capabilities
- `decision-site-inventory`: the core languages' sites come from syntax trees (branches,
  raises, routes); line patterns become the fallback; partly parsed files; the inventory
  records its finder and grammar per language and warns when a rebuild's differs.
- `operator-skills`: `ds2-sites` offers the grammar install after a confirmation;
  `ds2-setup` mentions it; the lint requires a confirmation word beside `parsers install`.

## Impact

- `pyproject.toml` / `uv.lock`: `tree-sitter` and six grammar packages become runtime
  dependencies.
- `src/derive_spec_v2/sites/`: a tree-sitter finder module with per-language node and
  route mappings; `_found_in` chooses tree-sitter → patterns → none; `SitesFile` gains
  the parser record.
- `src/derive_spec_v2/cli.py`: `ds2 sites parsers` and `ds2 sites parsers install`.
- `src/derive_spec_v2/findings.py`: `W_SITES_PARSE_PARTIAL`, `W_SITES_PARSER_MISSING`,
  `W_SITES_PARSER_UNUSABLE`, `W_SITES_PARSER_INSTALL_FAILED`, `W_SITES_FINDER_CHANGED`.
- Skills `ds2-sites` and `ds2-setup`; `tests/test_skills.py` guarded phrases.
- `tests/test_sites.py` plus per-language fixtures; README and `docs/architecture.md`
  (roadmap entry and the D18 supersession).
- Existing inventories: a rebuild after upgrading changes the finder of Java/C#/Go/JS/TS
  sites from `pattern` to `tree-sitter` and adds Ruby and route sites; site ids
  (`file:line:kind`) and selector dispositions are unchanged in form.
