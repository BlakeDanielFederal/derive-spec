# Proposal

## Why

ds2's parity rule counts only database state as an outcome, so a rule that rejects a request
cannot be witnessed: it changes no rows on either side. The one real port proved this. The
Go RealWorld port ignored ds2's generated harness and wrote its own rig (`run_parity.py`, 471
lines), which compares normalized responses as well as both databases. Of its 56 recorded
verdicts, 20 are deliberate differences that are almost all about responses (a legacy 500
became a 422, a 404, a uniform 401). The generated harness also has three bugs:
- it never performs the action on the legacy system;
- it lets state carry over from one scenario to the next;
- its `meets` test looks for the THEN text inside the stringified state, so it almost never
  passes.

## What Changes

- **Responses become an outcome for an HTTP interface** (modified `parity-harness`): under a
  declared HTTP interface, the harness compares each scenario's normalized responses as well
  as both systems' database state. The database-only interface compares state alone, as
  today. (D1)
- **A difference needs a reason:** `same` means everything compared matches after
  normalization. Any other difference is `failed`, unless a per-rule check written by the
  operator accepts it (`meets`), or a per-rule deliberate-difference check confirms each side
  shows its own behavior (`expected_diff`, which `parity record` still requires a `change`
  answer for). On the Flask data, only RULE-028 changes: it got `meets` with no check. (D2)
- **Each scenario starts from the seed on both systems:** before every scenario the harness
  re-seeds both sides, then performs the action on the legacy system and on the modernized
  one, and snapshots both. (D3)
- **The seams are named, and the harness calls them:** write-once adapters for acting, seeding,
  reading state, per-rule checks, deliberate differences, and extra volatile values. The
  action seam is told which side it is on. Under HTTP it gets a client for that side, and an
  action that returns no response is a setup error. This closes the known gap where the
  harness's own seams never called the adapters. (D4)
- **Volatile values are normalized before comparison:** timestamps, bcrypt salts (keeping the
  cost), and JWT signatures by default, plus keys the operator declares. (D5)
- **The harness reports by exit code:** 0 when every verdict passes, 1 when any is `failed`,
  and 2 on a setup error, in which case it prints no verdicts. (D6)
- **The interface is declared once:** `ds2 parity prepare <run|target> --interface http`
  records `parity.interface` and the base-URL environment variable names in that workspace's
  `openspec/config.yaml` (a target's config is written only then). Later prepares read it, and a flag that contradicts the config is
  refused with `E_CONFIG`. With no declaration, parity stays database-only. (D7)
- **An unedited harness is upgraded:** prepare (over a run or a target) and `handoff export`
  replace the harness and its stub adapters only while every one of them is still a template
  ds2 shipped. Otherwise they keep them all, and warn `W_PARITY_HARNESS_KEPT` naming the edited
  files when a newer harness is not installed; adapters filled under the current harness raise
  no warning. The Flask run and the Go target fall in the warned case: the port team filled
  their adapters to point at its own rig. (D8)
- **Config keys are written as text** (modified `parity-harness`): missing `parity` keys are
  appended without re-dumping the file, so comments survive. This also matches the existing
  scenario "gains only the missing parity keys", which the code does not do today: it adds
  nothing once a `parity` block exists. (D9)
- **Prepare exits 1 when it warns**, following the 0/1/2 convention. (D10)
- New finding: `W_PARITY_HARNESS_KEPT`.

**Out of scope:**
- An executable response contract per rule (method, route, payload, expected status), and
  generated actions. Actions stay hand-written; a later change can add both.
- Recording on each verdict what it witnessed (state, or state and response). The interface
  is already known per workspace. (D11)
- Any change to `parity record`, `parity status`, the verdict vocabulary, scenario hashes, or
  the tracker. (D11)
- Database drivers, login flows, or running the harness from ds2. The CLI still never executes
  the harness or touches a database.
- Interfaces other than HTTP and database-only (CLI, batch files, queues).

## Capabilities

### New Capabilities

None. The harness belongs to `parity-harness`.

### Modified Capabilities

- `parity-harness`:
  - the harness loop, its seams, and replace-while-unedited;
  - outcomes become state plus responses for a declared HTTP interface, with the verdict rule;
  - re-seeding before every scenario;
  - normalization and exit codes;
  - the declared interface and its config keys, written as text;
  - prepare over a target also writes the harness set;
  - prepare exits 1 on warnings.
- `target-handoff`: the exported harness is replaced while it and its adapters are unedited
  shipped templates, instead of strictly write-once.

## Impact

- **Code:**
  - `parity/templates.py`: a new harness template in two variants (HTTP and database-only),
    new adapter stubs, and the registry of shipped template hashes.
  - `parity/__init__.py`: the `--interface` resolution, the text-level config keys, the
    replace-while-unedited rule over a run and a target, and the new warning.
  - `handoff/__init__.py`: the export uses the same rule.
  - `cli.py`: `parity prepare --interface`, and exit 1 on warnings.
  - `findings.py`: the new warning.
- **Harness requirements:** the generated harness stays Python standard library only (an HTTP
  client and per-side cookies), so a target needs Python 3 and nothing else.
- **Compatibility:** the seam signatures change. An existing filled-in adapter keeps its old
  harness, with the warning. Existing verdicts, stores, and tracker views are unchanged.
- **Tests:**
  - the generated harness run with fake seams, through every verdict path and every
    setup-error path;
  - its HTTP client against a local standard-library server (no network);
  - the interface declaration and its conflict;
  - the upgrade rule, including the real-world shape (a shipped harness with edited
    adapters);
  - the handoff export.
- **Real-data check:** `derive-authentication-access-control` is re-run live on the Go rig,
  using a scratch copy with its actions moved into the new seams, and compared with its
  recorded verdicts. Nothing is committed or recorded in the real repos.
