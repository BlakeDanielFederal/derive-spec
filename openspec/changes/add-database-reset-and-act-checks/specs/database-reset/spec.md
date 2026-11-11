# Spec Delta

## Purpose

Puts a parity database back to a known state before every run of an act, so evidence and verdicts are repeatable: ds2 drafts which tables to reset, the project declares which database each side may reset, and ds2 generates a PostgreSQL reset adapter that refuses to touch any other database.

## ADDED Requirements

### Requirement: Drafting also drafts the reset's tables
`ds2 acts draft` SHALL make one read-only, journaled runner call that names the database tables the legacy application writes, including association tables, and SHALL store the result in `analysis/reset.json` with the run id and the engine `postgresql`. Repeating the command over an unchanged catalog SHALL replay the call.

#### Scenario: The tables are drafted with the acts
- **WHEN** `ds2 acts draft <run>` runs and the runner names `users`, `userprofile`, `followers_assoc` and `article`
- **THEN** `analysis/reset.json` lists those four tables, and the journal holds one call of the reset template

#### Scenario: A second draft replays the reset call
- **WHEN** `ds2 acts draft <run>` runs again with nothing changed
- **THEN** no call is spent and `analysis/reset.json` keeps its sha256

### Requirement: Drafted table names are checked
ds2 SHALL keep a drafted table name only when it is a plain identifier (letters, digits and underscores, not starting with a digit, at most 63 characters, optionally one schema prefix) and it occurs as a whole word in at least one file the run mined. A dropped name SHALL be listed in `analysis/reset.json` with its reason and reported `W_RESET_TABLE_DROPPED`.

#### Scenario: An invented table is dropped
- **WHEN** the runner names `users` and `audit_log`, and no mined file contains the word `audit_log`
- **THEN** `analysis/reset.json` keeps `users`, lists `audit_log` as dropped, and the command reports `W_RESET_TABLE_DROPPED [audit_log]`

#### Scenario: A name that is not an identifier is dropped
- **WHEN** the runner names `users; DROP TABLE x`
- **THEN** the name is dropped with `W_RESET_TABLE_DROPPED` and appears in no generated file

### Requirement: No tables, no generated reset
When the reset call returns no valid reply, or every drafted name is dropped, ds2 SHALL report `W_RESET_MISSING` and SHALL NOT generate a reset adapter.

#### Scenario: Every name was dropped
- **WHEN** every table the runner names is dropped
- **THEN** the command reports `W_RESET_MISSING`, and `adapters/align.py` is left as it was

### Requirement: The project declares the database each side may reset
The workspace config SHALL carry, per side, the database name a reset may touch: `parity.legacyDatabase` and `parity.modernDatabase`, set by hand or with `--legacy-database` and `--modern-database` on `ds2 acts draft` and `ds2 parity prepare`. A flag that contradicts a declared value SHALL be `E_CONFIG` before anything is written. ds2 SHALL NOT write a connection URL or a credential anywhere.

#### Scenario: A flag records the declaration
- **WHEN** `ds2 acts draft <run> --legacy-database conduit_legacy` runs over a workspace whose config declares no database
- **THEN** the config gains `parity.legacyDatabase: conduit_legacy` and every other line of it is kept

#### Scenario: A contradicting flag is refused
- **WHEN** the config declares `parity.legacyDatabase: conduit_legacy` and the flag says `--legacy-database conduit_prod`
- **THEN** the command exits 2 with `E_CONFIG` and writes nothing

### Requirement: ds2 generates a PostgreSQL reset adapter
When the run has drafted tables and the workspace declares at least the legacy database, ds2 SHALL write `adapters/align.py` as a reset adapter. Before each run of an act it SHALL truncate the drafted tables with `RESTART IDENTITY CASCADE` through `psql`, using the connection URL in `DS2_PARITY_LEGACY_DB` or `DS2_PARITY_MODERN_DB`. Without a declaration, ds2 SHALL report `W_RESET_UNDECLARED` and leave `align.py` as it was.

#### Scenario: A declared workspace gets a working reset
- **WHEN** `ds2 acts draft <run> --legacy-database conduit_legacy` completes with four drafted tables
- **THEN** `adapters/align.py` truncates exactly those four tables in the database `DS2_PARITY_LEGACY_DB` points at, before every run of every act

#### Scenario: No declaration, no generated reset
- **WHEN** `ds2 acts draft <run>` completes over a workspace that declares no database
- **THEN** `adapters/align.py` is the shipped stub and the command reports `W_RESET_UNDECLARED`

### Requirement: The reset refuses any other database
The generated adapter SHALL refuse to reset, as a harness setup error, when the side's environment variable is unset, when its URL names a database other than the declared one, or when the side has no declared database. Its messages SHALL name the variable and the database names, and SHALL NOT contain the URL.

#### Scenario: The URL points at the wrong database
- **WHEN** `parity.legacyDatabase` is `conduit_legacy` and `DS2_PARITY_LEGACY_DB` names the database `conduit_prod`
- **THEN** the harness exits 2 naming `conduit_legacy` and `conduit_prod`, no table is truncated, and the output does not contain the URL

#### Scenario: The port side is not declared
- **WHEN** only the legacy database is declared and the harness runs in parity mode
- **THEN** the harness exits 2 naming `parity.modernDatabase`, before any act is performed

### Requirement: The seed is applied only when it is real
After truncating, the generated adapter SHALL apply the change's `seed.sql` through `psql` when it holds at least one statement outside comments and no unfilled placeholder, and SHALL skip it otherwise.

#### Scenario: The generated skeleton is skipped
- **WHEN** `seed.sql` still holds a `DS2-PARITY: fill the seeded row` placeholder
- **THEN** the tables are truncated and the seed is not applied

#### Scenario: A filled seed is applied
- **WHEN** `seed.sql` holds only filled `INSERT` statements
- **THEN** after the truncate the rows exist in the reset database

### Requirement: A generated adapter is replaced only while untouched
ds2 SHALL record the sha256 of each adapter it generates. A later `ds2 acts draft` or `ds2 parity prepare` SHALL rewrite the adapter only while the file still has that sha256, or is the shipped stub; an edited adapter SHALL be kept. A generated adapter that is untouched SHALL NOT count as an edit of the harness set, so the set's upgrade rule still applies.

#### Scenario: A new declaration regenerates an untouched adapter
- **WHEN** the generated `align.py` is untouched and `parity.modernDatabase` is declared afterwards
- **THEN** the next `ds2 parity prepare <run>` rewrites `align.py` to reset both sides

#### Scenario: An edited adapter is kept
- **WHEN** the generated `align.py` was edited and `ds2 acts draft <run>` runs again
- **THEN** `align.py` keeps its sha256

#### Scenario: The harness still upgrades
- **WHEN** the harness set holds the generated `align.py` and the previous release's untouched harness
- **THEN** `ds2 parity prepare <run>` installs the current harness and reports no `W_PARITY_HARNESS_KEPT`
