# Design

## Context

Decisions D2 (a separate reset call), D5 (`psql` on `PATH` only), D6 (apply only a real seed) and D9 (reject references in expected values) were confirmed by the user on 2026-11-10, choosing each recommended option over its alternative.


See proposal.md — Why. What shapes the approach:

- The harness is generated, stdlib-only (no YAML parser, no database driver), and run by the project. Adapters are write-once: the set is replaced while every file is a text ds2 shipped (`SHIPPED_DIGESTS`), and kept whole once any file is edited (`W_PARITY_HARNESS_KEPT`).
- `align(side, seed_sql)` runs before every run of an act: the default run and each case, in every mode. `read(side, seed_sql)` runs after each.
- `ds2 acts draft` rebuilds `analysis/acts.json` from the journaled replies plus the mechanical checks every time it runs, so a new check reaches existing runs without a call.
- Runners never write files. ds2 never writes secrets: the parity config holds environment variable names, never URLs.
- Run 4 (Flask, 2026-11-10): no act read `state.*`. The working reset was `TRUNCATE` over eight tables `RESTART IDENTITY CASCADE`; a hand reset took 0.09 s. Five of the eight table names appear in source as `__tablename__`; three association tables appear as `db.Table("…")` strings.

## Goals / Non-Goals

**Goals:**
- A project on PostgreSQL gets a repeatable legacy-only check with no hand-written adapter, after declaring one database name and setting one environment variable.
- A generated reset cannot touch a database the project did not name.
- Two kinds of act mistake are rejected before they are stored.

**Non-Goals:**
- Knowing whether a drafted table list is complete. `CASCADE` covers tables that reference the truncated ones; a missing unrelated table is the project's to add by editing the adapter.
- Supporting connection strings other than URLs (`postgresql://…/dbname`).

## Decisions

### D1 — The read adapter is optional only where nothing reads state

Under `--legacy-only`, `Seams` loads `read_db.py` lazily. If every drafted act being run has no expectation whose location starts with `state` (in `expect` or any case), an absent file or a `read()` that raises `NotImplementedError` yields `{}`. Otherwise the current setup error applies, naming the first key that reads state. Parity mode is unchanged.

Rejected: always optional under `--legacy-only` — an act that reads state would silently compare against `{}` and report `contradicts`. Rejected: optional in parity mode too — state is half of the verdict there, and an empty read on both sides would compare equal.

### D2 — The table list is one extra call in `ds2 acts draft`

A new template `draft_reset.md` (embeds `untrusted.md`): the source root, the catalog's data objects (name and source, fenced as `CATALOG`), and the engine `postgresql`. It asks for the physical table names the application writes, including association tables, read from the models. Read-only call, phase `acts`, label `acts:reset`, inputs `{"dataObjects": [names], "engine": "postgresql"}`, schema `ResetTables {tables: [str], notes: str}` (`tables` required). It runs after the act batches, under the same budget and outage rules; an outage stops the command resumable as the act calls do.

Rejected: adding the tables to each `draft_acts` reply — it moves every act-drafting call key, so every existing run would pay its acts again. Rejected: deriving tables deterministically from the source — `__tablename__`, `db.Table(…)`, JPA `@Table`, Django `db_table` and conventions differ per framework; ds2 ships no framework knowledge.

### D3 — Mechanical checks on table names

A name is kept when it matches `^([A-Za-z_][A-Za-z0-9_]{0,62}\.)?[A-Za-z_][A-Za-z0-9_]{0,62}$` and the bare table part occurs as a whole word in at least one mined file (the shard list and `progress.minedFiles`, as the site inventory reads them). Dropped names are kept in `reset.json` under `dropped` with their reason. Duplicates collapse, case-sensitively, in the model's order.

The identifier rule makes the names safe to place in SQL unquoted. The source check is the guard against invented tables. It cannot prove a name is a table rather than a variable, which is why the guard against the wrong *database* (D6) is the one that protects data.

### D4 — Declarations live in the workspace config; URLs live in the environment

`parity.legacyDatabase` / `parity.modernDatabase` are the database names a reset may touch. They are set by hand or with `--legacy-database` / `--modern-database` on `ds2 acts draft` and `ds2 parity prepare`, written with the same text-insert path and contradiction rule as `--interface`. The URL variables are fixed names, `DS2_PARITY_LEGACY_DB` and `DS2_PARITY_MODERN_DB`, recorded as `parity.legacyDb` / `parity.modernDb` beside the URL keys when a database is declared, so the config documents them.

The declaration is baked into the generated adapter at generation time, because the harness cannot read YAML. A changed declaration reaches the adapter on the next `acts draft` or `parity prepare` while the adapter is untouched (D7).

Rejected: the database name in a second environment variable — the URL and its expected name would then come from the same place, and the guard would protect against nothing. Rejected: ds2 writing the URL — it carries credentials.

### D5 — The generated adapter runs `psql`

`reset_adapter(tables, databases)` in `parity/templates.py` renders a stdlib-only `align.py` with the drafted tables and declared names as constants. Per side it:

1. reads the side's variable, or raises naming it;
2. parses the URL with `urllib.parse` and compares the path's database name with the declared one;
3. runs `psql <url> -v ON_ERROR_STOP=1 -q -c "SET lock_timeout = '10s'; TRUNCATE TABLE … RESTART IDENTITY CASCADE;"`;
4. applies `seed.sql` per D6.

Failures raise `RuntimeError` with the variable and database names only. The harness turns an adapter exception into exit 2, and the adapter never puts the URL in a message. `psql` is found on `PATH`; its absence is a setup error naming it.

Rejected: a Python database driver — the harness and its adapters stay stdlib-only, and `psql` is the client every PostgreSQL installation ships. Rejected: reproducing the Go rig's `setval(…, 999999)` — `RESTART IDENTITY` already makes ids deterministic, and parity rows use the reserved range 990000–999999, which tests never reach from 1.

### D6 — The seed is applied only when it is real

After the truncate, `seed.sql` is applied with `psql -f -` when it contains no `DS2-PARITY: fill` marker and at least one line that is neither blank nor a comment. Otherwise it is skipped without a message. The generated skeleton is never valid SQL, so applying it would fail every run.

### D7 — A generated adapter has a recorded digest

ds2 records each generated file's sha256 in `.derive-spec/parity/generated.json` (`{"adapters/align.py": "<sha256>"}`). One installer, `install_reset(home, reset, declared)`, is called by `ds2 acts draft`, `parity prepare <run>` and `parity prepare <target>`. It writes `align.py` when the file is absent, is a shipped stub, or matches the recorded digest. Otherwise it keeps the file. `edited_harness_files` treats a file matching the recorded digest as untouched, so a generated adapter neither blocks a harness upgrade nor triggers `W_PARITY_HARNESS_KEPT`. Handoff copies no generated adapter: `parity prepare <target>` generates one from the run's `reset.json` and the target's own declaration.

Rejected: listing generated digests in `SHIPPED_DIGESTS` — they depend on each run's tables. Rejected: a marker comment inside the file — an edit that keeps the marker would be overwritten.

### D8 — A reference must be provided before it is used

`check_act` walks the steps in order with `known = set(params)`. For each step it collects `{{name}}` from the path, header values, and every string in `json` and `body`; any name not in `known` rejects the act (`step '<id>' uses {{name}}, which no parameter or earlier capture provides`). It then adds that step's capture names. Cases set only declared parameters (already validated), so the default walk covers them.

### D9 — Expected values hold no references

Any string containing `{{` anywhere inside an `expect` value, in the act or a case, rejects the act (`the expectation at '<at>' compares against a {{reference}}`).

Rejected: substituting parameters into expected values in the harness — useful (a case could expect its own parameter echoed back), but a behavior change in the harness and in the drafting prompt; a captured value would also differ per system in parity mode. Left for a later change; rejecting is safe now.

### D12 — Fixes from the verification pass (2026-11-10)

An independent read of the code against these specs found the following, all fixed before archiving:

- **The guard could be bypassed.** libpq lets a URL query's `dbname` override the path, so `…/conduit_legacy?dbname=conduit_prod` passed the guard and psql connected to `conduit_prod`. The adapter now refuses a query setting `dbname`, `service` or `servicefile`.
- **A timeout leaked the password.** `subprocess.TimeoutExpired` carried psql's argv, URL included, into the harness message. `_psql` now catches it (and `OSError`) and names only the variable. It also passes `-w` (never prompt for a password) and defaults `PGCONNECT_TIMEOUT` to 10 s.
- **A malformed password leaked.** libpq echoes a bad percent-encoded token. psql messages are now redacted for the URL, its userinfo and its password, raw and decoded.
- **A stale table list generated an adapter.** `ds2 acts draft` fell back to an earlier `reset.json` when this invocation's reset call failed, and crashed on an unreadable one. It now generates only from this invocation's reply.
- **The legacy side is required.** A modern-only declaration generated an adapter; the legacy declaration is now required, as the spec says.
- **Names are re-checked at install,** since `reset.json` is a file and `prepare <target>` reads the run's.
- **No warning beside a hand-written `align.py`.** `W_RESET_UNDECLARED` is now reported only while `align.py` is the stub.
- **The generated-file record holds every digest ds2 wrote, and is written before the file,** so a crash between the two never makes ds2's file look edited.
- **Smaller fixes:**
  - the no-config declaration is written with `yaml.safe_dump`, so `null` and `on` stay strings;
  - names are matched with `fullmatch`;
  - dict keys inside expected values are checked too;
  - a missing reader names the act that reads state;
  - the adapter template is rendered in one pass.

Left as known limits: the URL is on psql's argv, so it is visible in the local process list, and in parity mode the legacy side is truncated before the modern side's guard runs.

### D11 — A run not yet proposed gets a parity-only config (found while applying)

`ds2 acts draft --legacy-database` usually runs before propose, when the run has no `openspec/config.yaml`. It then writes one holding only the `parity` block. Propose used to skip `openspec init` whenever `openspec/` existed, so `init_workspace` now keys on `openspec/changes/` instead. Checked against the real openspec CLI: `openspec init` over an existing config keeps it byte for byte and adds `changes/` and `specs/`; `write_config` then merges `schema`, `context` and `rules` and keeps `parity`.

Rejected: a ds2-owned declaration file under `.derive-spec/` — two places to declare one thing. Rejected: refusing the flag before propose — the run-level check set exists precisely to be used before propose.

### D10 — Compatibility

Additive:
- `analysis/reset.json`, `.derive-spec/parity/generated.json`, the two config keys, two CLI flags, three warning codes, and one new prompt template with its pin.
- The harness's read-adapter rule under `--legacy-only`, which yields new digests (old ones kept).

Changes for existing runs:
- The next `ds2 acts draft` spends one reset call, replays every act call, and applies D8/D9 to the stored acts. On run 4 that drops RULE-007 and RULE-052 with `W_ACT_REJECTED`; their evidence then has no act and reports `W_EVIDENCE_STALE`.
- A workspace that declares no database keeps its `align.py` and its parity behavior, but every `ds2 acts draft` spends one more call and writes `analysis/reset.json`. It exits 1 with `W_RESET_UNDECLARED` while `align.py` is the shipped stub (no warning when it is the operator's own), or with `W_RESET_MISSING` when no table survives, for example an application with no database.
- A hand-written `align.py` (run 4's, the Go rig's) is never touched: its digest is neither shipped nor recorded.

Unchanged: `draft_acts.md` and every other prompt pin, the act schema, the verdict and evidence vocabularies.

## Risks / Trade-offs

- [A drafted table that is not a table] → `TRUNCATE` fails and the harness exits 2 naming the adapter; edit the adapter (it is then kept). The source check makes this rare.
- [A missing table keeps rows between runs] → `CASCADE` covers referencing tables. Anything else shows up as cases going `broken` the way run 4 did; add the table to the adapter.
- [Truncating the wrong database] → it needs a declaration matching the URL's database name. Two names must agree, and ds2 writes neither the URL nor a default name.
- [`lock_timeout`] → an idle-in-transaction legacy connection blocks `TRUNCATE`; after 10 s it fails as a setup error instead of hanging.
- [psql output reaching stdout] → the harness already redirects adapter stdout to stderr, so the evidence JSON stays clean.

## Migration Plan

1. Ship. Nothing changes until a workspace declares a database.
2. For run 4: `ds2 acts draft <run> --legacy-database conduit_legacy`, `export DS2_PARITY_LEGACY_DB=<url>`, move the hand-written `align.py` aside if the generated one should be used, then run the legacy-only check.
