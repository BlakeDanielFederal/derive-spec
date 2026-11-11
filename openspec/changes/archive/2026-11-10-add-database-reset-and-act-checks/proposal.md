# Proposal

## Why

Run 4 of the Flask realworld estate was the first time drafted acts ran against real legacy (2026-11-10). Three gaps showed up:

- **The harness could not run until two adapters were written by hand.** `read_db.py` was not needed at all: no act read database state. `align.py` was needed and was generic: truncate the app tables, restart their ids. Only the table list and the database's address were specific to the estate.
- **Without that reset the results were wrong.** With a no-op `align.py`, 10 of 53 rules came back `broken` only because each case re-registered a user the default run had created. With the reset, 42 held instead of 32.
- **Two act mistakes could have been caught before anything ran.** RULE-007 used a token no earlier step captured. RULE-052 put `{{origin}}` in an expected value, which the harness compares as literal text.

## What Changes

- **`read_db.py` becomes optional for the legacy-only check.** Under `harness.py --legacy-only`, when no drafted act of the run reads `state.*`, an unfilled read adapter is read as an empty state. Parity mode still requires it, since database state is part of the verdict (D1).
- **ds2 drafts the reset's table list.** `ds2 acts draft` makes one more read-only, journaled call that names the app's database tables. Each name must be a plain identifier and must appear in the mined legacy source, or it is dropped. The list is stored in `analysis/reset.json` (D2, D3).
- **The project declares how to reach each database; ds2 never does.** The workspace's `parity:` config names the database each side must point at, set by hand or with `--legacy-database` / `--modern-database`. The connection URL comes only from an environment variable at run time (D4).
- **ds2 generates a working `align.py` for PostgreSQL.** When a table list and a declared database exist, `ds2 acts draft` and `ds2 parity prepare` write an `align.py` that:
  - runs `psql` with `TRUNCATE … RESTART IDENTITY CASCADE` over the drafted tables;
  - applies `seed.sql` only when it holds real statements and no unfilled placeholder;
  - refuses to run, naming both database names but never the URL, when the URL points at a different database than the one declared.

  It is replaced only while it is still exactly what ds2 generated; once edited it is kept, like any adapter (D5, D6, D7).
- **Two draft-time checks.** `ds2 acts draft` rejects an act in which a `{{name}}` in a step's path, headers or body is neither a declared parameter nor captured by an earlier step, and an act whose expected values (in the act or a case) contain `{{`. Rejected acts are `W_ACT_REJECTED`; the other acts of the reply are kept. Because the store is rebuilt from the journal, re-running `ds2 acts draft` on an existing run applies these checks at no cost (D8, D9).

For a workspace that declares no database, `align.py` stays as it is and parity mode is unchanged. But every `ds2 acts draft` now spends one more call, writes `analysis/reset.json`, and warns (exit 1) with `W_RESET_UNDECLARED` while `align.py` is still the stub, or with `W_RESET_MISSING` when no table survives. An outage on that call stops the command resumable.

### Out of scope

- A per-run unique suffix (`{{run}}`) as an alternative to resetting.
- Substituting parameters or captures inside expected values.
- Database engines other than PostgreSQL. They keep a hand-written `align.py`.
- Generated seed rows, and a generated `read_db.py`.
- Re-checking `{{…}}` use in hand-edited acts at run time. The harness already reports a missing name as `broken`.

## Capabilities

### New Capabilities
- `database-reset`: the reset of a parity database before every run of an act. Covers the drafted table list and its checks, the declaration of each side's database, the generated PostgreSQL adapter and its guard, and how a generated adapter is kept or replaced.

### Modified Capabilities
- `drafted-acts`: two more mechanical checks on drafted acts (references are provided before use; expected values hold no references), and `ds2 acts draft` also drafts the reset's table list.
- `legacy-evidence`: the legacy-only check runs without a filled read adapter when no act reads state.

## Impact

- New: `prompts/draft_reset.md` (one new prompt pin; no existing pin moves), `models/reset.py`, `acts/reset.py`, findings `W_RESET_TABLE_DROPPED`, `W_RESET_MISSING`, `W_RESET_UNDECLARED`.
- Changed: `acts/checks.py`, `acts/pipeline.py`, `parity/templates.py` (read adapter optional under `--legacy-only`, the reset adapter template, new harness digests), `parity/__init__.py` (install the generated adapter, the database keys in config), `cli.py` (`--legacy-database`, `--modern-database`), README.
- Cost: one extra call per `ds2 acts draft` on a run that has not drafted its reset yet.
- Requires `psql` on the machine that runs the harness, for the generated adapter only.
