# decision-site-inventory Specification

## Purpose
A deterministic list of the places in the mined legacy code where behavior is decided — branches, raises, routes, writes — joined to the catalog's citations, so every site is either cited by a confirmed rule, marked "not a rule" by a person, or shown as open: the measure of what extraction has not accounted for.

## Requirements

### Requirement: The inventory is built without the runner
`ds2 sites build <run>` SHALL write `<run>/analysis/sites.json` listing every decision site in the files the run mined, with zero runner calls. Each site SHALL carry a stable id `<file>:<line>:<kind>`, its kind (`branch`, `raise`, `route` or `write`), the finder that found it, and its source line cut to 160 characters. The same source and catalog SHALL give a byte-identical file apart from its timestamp.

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
For a file whose language has shipped patterns (COBOL, Java, C#, JavaScript, TypeScript, Go), and for a Python file that does not parse, sites SHALL be found by matching each line against that language's `branch` and `raise` patterns, and each such site SHALL name the finder `pattern`. A mined file with no finder SHALL be counted under `uninventoried` and reported once as `W_SITES_UNINVENTORIED`.

#### Scenario: A Python 2 file falls back
- **WHEN** a mined `.py` file uses `print "x"` and holds `if total > limit:` on line 30
- **THEN** the inventory holds a `branch` site at line 30 with finder `pattern`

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
