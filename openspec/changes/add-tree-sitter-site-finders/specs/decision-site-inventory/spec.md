## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: The inventory is built without the runner
`ds2 sites build <run>` SHALL write `<run>/analysis/sites.json` listing every decision site in the files the run mined, with zero runner calls. Each site SHALL carry a stable id `<file>:<line>:<kind>`, its kind (`branch`, `raise`, `route` or `write`), the finder that found it (`ast`, `tree-sitter`, `pattern` or `config`), and its source line cut to 160 characters. The same source, catalog and installed grammars SHALL give a byte-identical file apart from its timestamp.

#### Scenario: A mined file's branches are listed
- **WHEN** `ds2 sites build <run>` runs over a run that mined `conduit/user/views.py`, which holds three `if` statements and two `raise` statements
- **THEN** `analysis/sites.json` holds five sites for that file with their line numbers and kinds, and the journal gains no call

#### Scenario: A file outside the run's slice is not listed
- **WHEN** the run was started with `--pattern conduit/user` and the source also holds `conduit/articles/views.py`
- **THEN** no site of `conduit/articles/views.py` is listed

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
