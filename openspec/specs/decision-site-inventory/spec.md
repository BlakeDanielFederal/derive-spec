# decision-site-inventory Specification

## Purpose
A deterministic list of the places in the mined legacy code where behavior is decided — branches, raises, routes, writes — joined to the catalog's citations, so every site is either cited by a confirmed rule, marked "not a rule" by a person, or shown as open: the measure of what extraction has not accounted for.

## Requirements

### Requirement: The inventory is built without the runner
`ds2 sites build <run>` SHALL write `<run>/analysis/sites.json` listing every decision site in the files the run mined, with zero runner calls. Each site SHALL carry a stable id `<file>:<line>:<kind>`, its kind (`branch`, `raise`, `route` or `write`), the finder that found it (`ast`, `tree-sitter`, `pattern` or `config`), and its source line cut to 160 characters. The same source, catalog and installed grammars SHALL give a byte-identical file apart from its timestamp.

#### Scenario: A mined file's branches are listed
- **WHEN** `ds2 sites build <run>` runs over a run that mined `conduit/user/views.py`, which holds three `if` statements and two `raise` statements
- **THEN** `analysis/sites.json` holds five sites for that file with their line numbers and kinds, and the journal gains no call

#### Scenario: A file outside the run's slice is not listed
- **WHEN** the run was started with `--pattern conduit/user` and the source also holds `conduit/articles/views.py`
- **THEN** no site of `conduit/articles/views.py` is listed

### Requirement: Python sites come from the syntax tree
For a Python file that parses, sites SHALL be found from its syntax tree: `branch` for each `if`, `elif`, `while`, conditional expression, `match` case and `assert`; `raise` for each `raise` statement; `route` for each decorator call named `route`, `get`, `post`, `put`, `patch` or `delete` whose first argument is a string. A condition inside a string or comment SHALL NOT be a site.

#### Scenario: A commented-out branch is not a site
- **WHEN** a Python file holds `# if user is None:` on line 10 and `if user is None:` on line 11
- **THEN** the inventory holds one `branch` site, at line 11

### Requirement: Other files use line patterns
Line patterns SHALL be the fallback: for a COBOL file, for a Java, C#, JavaScript, TypeScript or Go file whose grammar cannot be used or whose parse is more than half error regions, and for a Python file that does not parse, sites SHALL be found by matching each line against that language's `branch` and `raise` patterns, and each such site SHALL name the finder `pattern`. A mined file with no usable finder SHALL be counted under `uninventoried` and reported once as `W_SITES_UNINVENTORIED`.

#### Scenario: A Python 2 file falls back
- **WHEN** a mined `.py` file uses `print "x"` and holds `if total > limit:` on line 30
- **THEN** the inventory holds a `branch` site at line 30 with finder `pattern`

#### Scenario: COBOL stays on patterns
- **WHEN** a mined `.cbl` file holds `IF WS-TOTAL > WS-LIMIT` on line 120
- **THEN** the inventory holds a `branch` site at line 120 with finder `pattern`

#### Scenario: An unknown language is counted, not skipped silently
- **WHEN** the run mined two `.rpgle` files
- **THEN** `sites.json` reports `uninventoried: 2` naming both, and the command reports `W_SITES_UNINVENTORIED`

### Requirement: A project can add its own patterns
The config's `sites.patterns` list SHALL add sites: each entry names a kind, a file glob and a regular expression, and every matching line of a matching mined file SHALL become a site of that kind with finder `config`. An entry with an unknown kind or an invalid expression SHALL be `E_CONFIG`, exit 2, before anything is written.

#### Scenario: Database writes are declared by the project
- **WHEN** the config holds a `write` pattern `db\.session\.(add|delete)\(` for `**/*.py` and a mined file calls `db.session.add(article)` on line 52
- **THEN** the inventory holds a `write` site at line 52 with finder `config`

### Requirement: The inventory needs the code the run read
`ds2 sites build` SHALL refuse, with `E_EXTRACT_PARTIAL`, a run whose catalog is a mid-run checkpoint, and SHALL refuse, with `E_SITES_SOURCE_CHANGED`, a legacy tree whose fingerprint, or recorded git commit and clean state, no longer matches the run's recorded one. Both SHALL exit 2 and write nothing.

#### Scenario: Edited legacy is refused
- **WHEN** a legacy file was edited after the run started and `ds2 sites build <run>` runs
- **THEN** it exits 2 with `E_SITES_SOURCE_CHANGED` and `analysis/sites.json` is not written

### Requirement: A site is cited, dismissed or open
`ds2 sites status <run>` SHALL class every site as `cited` when its line lies in the citation or another sighting of a confirmed rule, else `not-a-rule` when a recorded disposition covers it, else `open`. Rejected and pending candidates SHALL NOT make a site cited. The join SHALL use the citation rule every other command uses and no text similarity.

#### Scenario: A branch inside a rule's range is cited
- **WHEN** RULE-018 is confirmed with citation `conduit/user/views.py:40-47` and the inventory holds a `branch` site at line 42 of that file
- **THEN** the site is `cited` and names RULE-018

#### Scenario: A refuted sighting does not cover a site
- **WHEN** the only candidate citing line 90 was refuted by the referee
- **THEN** the site at line 90 is `open`

### Requirement: A person marks sites that are not rules
`ds2 sites set <run> <selector> not-a-rule --note <text>` SHALL record that every site the selector covers is not a business rule. A selector SHALL be a site id, a file path, or `file:first-last`. The note SHALL be required. `ds2 sites set <run> <selector> open` SHALL withdraw it. Records SHALL be appended to `<run>/.derive-spec/site-dispositions.json`; the newest record per selector wins. Any other disposition word SHALL be `E_SITES_VOCAB`, exit 2.

#### Scenario: A plumbing file is dismissed whole
- **WHEN** `ds2 sites set <run> conduit/commands.py not-a-rule --note "CLI plumbing, no business behavior"` runs
- **THEN** every site of `conduit/commands.py` is `not-a-rule` in the next status, with that note

#### Scenario: A dismissal without a note is refused
- **WHEN** `ds2 sites set <run> conduit/commands.py not-a-rule` runs with no `--note`
- **THEN** the command exits 2 and records nothing

### Requirement: Dispositions follow the selector across rebuilds
A disposition SHALL apply to whatever sites its selector covers in the current inventory. A selector that covers no site SHALL be reported by status as `W_SITES_STALE_SELECTOR` and SHALL NOT be deleted.

#### Scenario: A range survives a rebuild
- **WHEN** `conduit/exceptions.py:1-34` is marked `not-a-rule` and `ds2 sites build <run>` runs again over the same source
- **THEN** the sites in that range are still `not-a-rule`

### Requirement: Status reports what extraction has not accounted for
`ds2 sites status <run> [--json] [--file <glob>] [--all]` SHALL report totals by kind and class, per-file open counts ordered by most open, and the open sites with id and source line (the first 50 unless `--all`). It SHALL warn `W_SITES_OPEN` with the open count and exit 1 while any site is open, and exit 0 when none is. A run with no inventory SHALL exit 2 naming `ds2 sites build`.

#### Scenario: Open sites are listed by file
- **WHEN** the inventory holds 120 sites, 70 cited, 30 dismissed and 20 open across three files
- **THEN** `ds2 sites status <run> --json` reports `open: 20`, the three files ordered by open count, the 20 open sites, `W_SITES_OPEN`, and exit code 1

#### Scenario: Everything accounted for
- **WHEN** every site is `cited` or `not-a-rule`
- **THEN** the command reports `open: 0`, no warning, and exits 0

### Requirement: Site text never enters a prompt
The source lines stored in the inventory SHALL be shown only by `ds2 sites status`, the report and the tracker views. No inventory entry SHALL be placed in a runner prompt, and building or reading the inventory SHALL change no journal key.

#### Scenario: A run resumed after an inventory replays
- **WHEN** `ds2 sites build <run>` ran and `ds2 run <source> -o <run> --resume` runs over the finished run
- **THEN** the resume spends 0 calls

### Requirement: Core languages' sites come from syntax trees
For a Java, C#, Go, JavaScript, TypeScript or Ruby file, and for a C, C++ or Kotlin file whose grammar is installed and loads, sites SHALL be found from its tree-sitter syntax tree, and each such site SHALL name the finder `tree-sitter`. A condition inside a string or comment SHALL NOT be a site.

#### Scenario: A Ruby file is no longer uninventoried
- **WHEN** the run mined `app/models/order.rb` and `ds2 sites build <run>` runs
- **THEN** `app/models/order.rb` is not listed under `uninventoried`

### Requirement: Parsed branches and raises
In a parsed file, `branch` SHALL be each conditional, loop condition, `switch`/`case`/`when` arm, conditional expression and `catch`/`rescue` clause; `raise` SHALL be each `throw`, Ruby `raise` or `fail` call without a receiver, and Go `panic` call. A short-circuit `&&` or `||` SHALL NOT be a site.

#### Scenario: A commented-out Java branch is not a site
- **WHEN** a Java file holds `// if (order == null) {` on line 10 and `if (order == null) {` on line 11
- **THEN** the inventory holds one `branch` site, at line 11, with finder `tree-sitter`

#### Scenario: Ruby modifiers and raises are found
- **WHEN** a Ruby file holds `return head(:forbidden) unless owner?` on line 8 and `raise ArgumentError, "total" if total.negative?` on line 12
- **THEN** the inventory holds a `branch` site at line 8, and a `branch` site and a `raise` site at line 12, all with finder `tree-sitter`

### Requirement: Route calls need a path-shaped string
Where a route below is a call matched by name, its first argument SHALL be a path-shaped string: a string literal that starts with `/`, or with an HTTP method name, one space and `/`. Calls are matched on the last segment of the callee's name. Only core languages SHALL have shipped routes, and Python routes SHALL stay as they are.

#### Scenario: A cache lookup is not a route
- **WHEN** a JavaScript file holds `cache.get("user:42")` on line 5 and `app.get("/orders/:id", show)` on line 9
- **THEN** the inventory holds a `route` site at line 9 and none at line 5

### Requirement: Java and C# routes
A `route` site SHALL be found for a Java annotation named `GetMapping`, `PostMapping`, `PutMapping`, `DeleteMapping`, `PatchMapping`, `RequestMapping` or `Path`; a C# attribute named `HttpGet`, `HttpPost`, `HttpPut`, `HttpDelete`, `HttpPatch` or `Route`; and a C# call named `MapGet`, `MapPost`, `MapPut`, `MapDelete` or `MapPatch`.

#### Scenario: A Spring mapping without a path is a route
- **WHEN** a Java file holds `@GetMapping` on line 20 above a method
- **THEN** the inventory holds a `route` site at line 20 with finder `tree-sitter`

#### Scenario: A minimal API
- **WHEN** a C# file holds `app.MapPost("/orders", Create);` on line 31
- **THEN** the inventory holds a `route` site at line 31

### Requirement: JavaScript and TypeScript routes
A `route` site SHALL be found for a member call named `get`, `post`, `put`, `patch`, `delete`, `all` or `route`, and for a decorator named `Get`, `Post`, `Put`, `Patch` or `Delete`.

#### Scenario: A NestJS handler
- **WHEN** a TypeScript file holds `@Get(':id')` on line 17 above a method
- **THEN** the inventory holds a `route` site at line 17

### Requirement: Ruby routes
A `route` site SHALL be found for a call without a receiver named `get`, `post`, `put`, `patch`, `delete` or `match`, and, with no path check, for one named `resources`, `resource` or `root`. In a Rails routes file — `config/routes.rb` or a `.rb` file under `config/routes/` — the verb calls SHALL need no path check: any first argument (a string with or without a leading `/`, a symbol, or a `"path" => "controller#action"` pair) makes the line a route.

#### Scenario: A Rails route without a leading slash
- **WHEN** `config/routes.rb` holds `get "about", to: "pages#about"` on line 5 and `post :cancel` on line 9
- **THEN** the inventory holds `route` sites at lines 5 and 9

#### Scenario: A request spec is not a route
- **WHEN** `spec/requests/orders_spec.rb` holds `get "orders/1"` on line 12
- **THEN** the inventory holds no `route` site at line 12

#### Scenario: Rails resources
- **WHEN** `config/routes.rb` holds `resources :orders` on line 3
- **THEN** the inventory holds one `route` site at line 3

#### Scenario: A Sinatra route
- **WHEN** `app.rb` holds `get "/orders/:id" do` on line 6
- **THEN** the inventory holds a `route` site at line 6

### Requirement: Go routes
A `route` site SHALL be found for a member call named `HandleFunc`, `Handle`, `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `Get`, `Post`, `Put`, `Patch` or `Delete`.

#### Scenario: A Go 1.22 pattern
- **WHEN** a Go file holds `mux.HandleFunc("GET /orders/{id}", show)` on line 14
- **THEN** the inventory holds a `route` site at line 14

### Requirement: A partly parsed file keeps its tree
When a tree-sitter parse of a file holds error regions covering at most half of the file's lines, sites SHALL be found from the tree and `ds2 sites build` SHALL report `W_SITES_PARSE_PARTIAL` naming the file and each unparsed line range. When error regions cover more than half of the file's lines, the file SHALL be treated as not parsing: it SHALL use its language's line patterns if the language has them, else be `uninventoried`, and the warning SHALL name it as fallen back.

#### Scenario: One bad region
- **WHEN** a 400-line Java file has error regions only at lines 212-215 and `ds2 sites build <run> --json` runs
- **THEN** its sites carry finder `tree-sitter` and the command reports `W_SITES_PARSE_PARTIAL` naming the file and `212-215`

#### Scenario: A mostly unparsable Ruby file
- **WHEN** error regions cover 300 of a 400-line Ruby file's lines
- **THEN** the file is listed under `uninventoried` and `W_SITES_PARSE_PARTIAL` names it as fallen back

### Requirement: The inventory records its parsers
`sites.json` SHALL record, per language among the inventoried files, the finder used and, for `tree-sitter`, the grammar package and version. When a rebuild's record differs from the one in the `sites.json` it replaces, `ds2 sites build` SHALL report `W_SITES_FINDER_CHANGED` naming each language and its old and new finder or version, and SHALL still write the inventory.

#### Scenario: An upgrade moves Java from patterns to the parser
- **WHEN** a `sites.json` written by a previous ds2 records Java under finder `pattern` and `ds2 sites build <run>` runs with the Java grammar available
- **THEN** the new `sites.json` records Java under `tree-sitter` with its grammar version and the command reports `W_SITES_FINDER_CHANGED` naming `java`

#### Scenario: Same grammars, no warning
- **WHEN** `ds2 sites build <run>` runs twice over the same source with the same grammars installed
- **THEN** the second run reports no `W_SITES_FINDER_CHANGED` and its file is byte-identical to the first apart from its timestamp
