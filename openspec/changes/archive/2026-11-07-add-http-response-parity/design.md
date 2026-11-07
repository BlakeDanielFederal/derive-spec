# Design

## Context

See proposal.md (Why). The relevant current state:

- **The template.** `parity/templates.py` holds one `HARNESS_TEMPLATE` and three adapter stubs
  (`act.py`, `read_db.py`, `align.py`). Prepare writes them into
  `<workspace>/.derive-spec/parity/` only when they are absent. Handoff copies the run's set
  into the target the same way.
- **The harness loop.**
  - The harness defines its own `act`, `snapshot`, and `reduce_state`, each raising
    `NotImplementedError`, and never imports the adapters.
  - It snapshots the legacy system once, before any action, and acts only on the modernized
    one.
  - Its `meets` test is `str(expected) in str(new_state)`.
- **Shipped versions.** Three harness versions have shipped: 2b73a71, 2fd48c3 (adds `change`),
  and 516e81b (adds `scenarioHash`). The adapter stubs never changed.
- **The real copies.**
  - The Flask run's harness and the Go target's harness are byte-identical to the 2b73a71
    template.
  - Both copies' adapters were edited. The port team rewrote them as pointers to its own rig
    ("FILLED 2026-11-04 by the port team").
- **Config keys.** `_config_keys` writes the `parity` block with `yaml.safe_dump` (comments
  are lost), and adds nothing once a `parity` block exists. The current spec scenario says
  "gains only the missing parity keys".
- **Exit code.** `ds2 parity prepare` exits 2 on an error and 0 otherwise, even when it warns.

The Go port's rig (`go-realworld/parity/run_parity.py` and `acts.py`) is the working reference:
- before every scenario it re-seeds both databases and resets their sequences to the reserved
  range;
- it acts on both APIs with the same payloads;
- it snapshots every app table and normalizes volatile values;
- it compares the response and the state;
- it consults per-rule `EXTRA_CHECKS` and `DELIBERATE_DIFFS`, which see the raw values;
- it prints verdicts on stdout and a summary on stderr, and exits 0, 1, or 2.

Its `meets` accepts any response difference when the databases match. RULE-028 passed that way
with no check.

## Goals / Non-Goals

**Goals:**
- The generated harness, with its adapters filled in, runs as it is. No one edits the
  "DO NOT EDIT" file.
- One verdict rule for both interfaces. Every difference is accepted only by code the operator
  wrote for that rule, or is reported.
- A target needs Python 3 and nothing else to run the harness.
- A filled-in adapter is never broken by an upgrade.

**Non-Goals:**
- Choosing database drivers, or how the seed reaches a database. That stays in the adapters.
- Making the harness configurable at run time. It reads no YAML (the standard library has no
  YAML parser).
- Generating actions or checks from rule cards.

## Decisions

**D1 — Responses are an outcome under a declared HTTP interface.**
- Under `http`, each scenario's outcome is the responses the action returns plus both systems'
  state.
- Under `state`, the outcome is state alone. The action's return value is ignored, and the
  removed requirement's scenario ("same data, different message text → `same`") still holds.

Alternatives considered:
- Always compare both. Rejected (decided 2026-11-07): a database-only system has nothing to
  return, and the declared interface tells a reader what a verdict witnessed.
- Infer HTTP from the rule cards' routes. Rejected: it is guesswork, and it differs between
  estates.

**D2 — A difference needs a reason.** Each scenario is evaluated in this order:
1. A rule with a deliberate-difference check gets `expected_diff` when the check passes, and
   `failed` with the check's reason otherwise. `parity record` still requires the `change`
   answer.
2. A rule's check runs on every scenario and sees the raw outcomes. If it rejects, the verdict
   is `failed`, even when the normalized outcomes match (for example, timestamps a minute
   apart).
3. Normalized outcomes that match are `same`.
4. A difference that the rule's check accepts is `meets`.
5. Any other difference is `failed`, naming the first difference: state first (object, row,
   field), then responses (call index, status, path in the body).

Checks may accept state differences as well as response differences, so `meets` stays reachable
under `state`. That keeps its original meaning: the result differs from legacy but satisfies
the rule.

Alternatives considered:
- The rig's rule (matching databases make any response difference `meets`). Rejected (decided
  2026-11-07): RULE-028 passed with no one checking it.
- Strict on status, free on the body. Rejected: it lets data changes through, such as RULE-002's
  per-article `favorited` flag.

**D3 — Every scenario starts from the seed on both systems.** Per scenario, the harness:
1. calls `align` for the legacy system, then for the modernized one;
2. calls `perform` for the legacy system, then for the modernized one, with the same scenario;
3. reads both systems' state;
4. normalizes and compares.

Alternatives considered:
- Accumulate state across scenarios (today's template). Rejected: the rig found that one
  deliberate difference diverges the databases, and every later scenario inherits it.
- Act on the modernized system only (today's bug). Rejected: then there is nothing to compare
  against.

**D4 — The seams are named, and the harness calls them.** Each adapter is a write-once file
under `.derive-spec/parity/adapters/`:

| File | Contract |
|---|---|
| `act.py` | `perform(client, side, scenario) -> list` of compared values; `client` is `None` under `state` |
| `align.py` | `align(side, seed_sql) -> None` |
| `read_db.py` | `read(side, seed_sql) -> {object: [row, ...]}`, holding at least the seeded objects (reading more is stricter, and allowed) |
| `checks.py` | `CHECKS = {key: fn(legacy, modern) -> (ok, reason)}` |
| `deliberate.py` | `DIFFS = {key: fn(legacy, modern) -> (ok, note)}` |
| `normalize.py` | `VOLATILE_KEYS = set()` |

- **Outcomes.** `legacy` and `modern` are each `{"responses": [...], "state": {...}}`, raw (not
  normalized).
- **Sides.** `side` is `"legacy"` or `"modernized"`, passed explicitly. RULE-028's action had to
  detect its side by looking for a port number in the URL.
- **The HTTP client.** Under `http`, the harness builds one client per side from the base URL:
  - `call(method, path, json=None, body=None, headers=None) -> (status, body)`, where the body
    is parsed when it is JSON;
  - `last_headers`, so an action can include the headers it cares about;
  - a cookie jar per side, cleared before each scenario, for form-login apps.
- **Setup errors.** An action that returns an empty list or `None` under `http` is a setup
  error naming the key, so a rejection can't pass vacuously. A stub raising
  `NotImplementedError` is a setup error naming its adapter.

Alternatives considered:
- ds2 ships database readers. Rejected: ds2 is stack-agnostic, and drivers would be new
  dependencies inside a target.
- Keep the seam functions inside the harness. Rejected: that is the known gap. The operator had
  to edit a "DO NOT EDIT" file.

**D5 — Normalization: shipped defaults plus declared keys.** Applied to responses and state
alike before comparing:
- values under `created_at`, `updated_at`, `createdAt`, `updatedAt` (case-insensitive) become
  `<ts>`;
- strings matching `^\$2[aby]\$(\d{2})\$` become `$2b$<cost NN>$<bcrypt>`;
- JWT-shaped strings (three base64url segments starting `eyJ`) become `<jwt>`;
- values under a key in `VOLATILE_KEYS` become `<volatile>`.

Decoding how a database returns stored values (the rig's hex-encoded `bytea` passwords) is
`read`'s job.

Alternative considered: a `parity.volatile` key in config. Rejected: the harness can't parse
YAML with the standard library, and one place (the adapter) is easier to keep right. This
refines what was said while exploring.

**D6 — The harness reports by exit code.**
- **Usage:** `python harness.py <change-dir> [--scenario KEY] [--run-id ID]`.
- **Output:** verdicts go to stdout in the `parity record --stdin` shape, carrying `change`,
  `scenarioHash`, `runId` (default `parity-local`), and today's date. A one-line-per-key
  summary goes to stderr.
- **Exit 0** when no verdict is `failed`, and **exit 1** when any is.
- **Exit 2**, with stdout empty, on a setup error:
  - an unfilled seam, or an action that returns nothing under `http`;
  - a missing `DS2_PARITY_LEGACY_URL` or `DS2_PARITY_MODERN_URL` under `http`;
  - a base URL that refuses connections (probed before the first scenario; any HTTP answer
    counts as reachable);
  - an unreadable `parity/scenarios.json` or `parity/seed.sql`.

Alternative considered: emit the verdicts gathered so far on a setup error. Rejected: a partial
verdict set piped into `parity record` looks complete.

**D7 — The interface is declared once, per workspace.**
- `--interface http|state` on `ds2 parity prepare` (over a run or a target) records the
  declaration in that workspace's `openspec/config.yaml`:
  - `parity.interface: http`;
  - `parity.legacyUrl: DS2_PARITY_LEGACY_URL` and `parity.modernUrl: DS2_PARITY_MODERN_URL`
    (variable names, never values).
- A later prepare without the flag reads it. With no declaration, a run's interface is `state`
  and no key is written, so a default prepare never locks a workspace.
- A target with no declaration of its own uses its run's. Handoff copies the run's harness into
  a fresh target, so without this a target of an `http` run would flip back to `state` on its
  next prepare (found while applying, 2026-11-07).
- Over a target, prepare writes the target's config only when `--interface` is given, and then
  only the interface key and the two variable names. Today's `prepare_target` never writes it,
  and the Go port's config keeps its own text (restored by request on 2026-11-06).
- A flag that contradicts the recorded value is `E_CONFIG` (exit 2), checked before anything is
  written.
- The variable names are fixed and baked into the generated harness. The config records them so
  a reader knows what to set.

Alternatives considered:
- The flag overrides the config. Rejected: it silently rewrites a hand-edited file.
- Configurable variable names. Rejected: every generated harness would then be unique, which
  defeats D8's shipped-template check.
- Config only. Rejected (decided 2026-11-07).

**D8 — Replace while unedited, as a set.**
- `templates.py` keeps `SHIPPED_DIGESTS`: the sha256 of every harness text ds2 has written (the
  three historical versions, and both variants of the new one) and of every adapter stub.
- The set is `harness.py` plus the adapter files that carry a shipped name. Other files in
  `adapters/` are ignored.
- When every present file in the set is a shipped digest, prepare (run or target) and handoff
  export replace the harness and the present stubs with the current templates for the
  workspace's interface (for a target: its own declaration, else the run's). Handoff no longer
  copies the run's bytes over an existing set; only absent files come from the run.
- Otherwise they keep every file in the set. They warn `W_PARITY_HARNESS_KEPT`, naming each
  edited file and saying that moving them aside installs the new templates, only when a newer
  harness exists and is not installed. A set whose harness is already the current template for
  the workspace's interface is kept silently, by prepare and handoff alike. Filling in adapters
  is the normal use, not an edit to warn about;
  without this, every prepare after a team fills its adapters would exit 1 (D10).
- Absent adapter files are written in both cases, as today.
- A test recomputes the digests of the current templates and asserts they are registered, so
  the next template edit can't forget to register itself.

Applied to the real data, the Flask run and the Go target are both kept with the warning,
because their adapters point at the rig. That is the safe outcome: replacing only the harness
would call the new seam signatures on the old adapters. Every prepare over them then exits 1
until their adapters are ported to the new seams or moved aside. That was accepted on
2026-11-07: the warning is true, and no opt-out key is added for workspaces that run their own
rig.

Alternatives considered:
- Replace file by file. Rejected for the reason just given.
- Stay strictly write-once. Rejected (decided 2026-11-07).
- A `parity.harness: own` key that silences the warning, or exempting the warning from exit 1.
  Rejected (decided 2026-11-07): only the two test workspaces run their own rig.

**D9 — Parity config keys are written as text.**
- With no `parity` block, prepare appends the whole block at the end of the file.
- With a block-style `parity` mapping, it inserts only the missing keys after the block's last
  line, at the block's indentation.
- The result must parse to exactly the expected merge. Otherwise it falls back to a re-dump
  (flow or inline values), as change 7's `_append_guidance_text` does for handoff. The two
  share that technique.

Alternative considered: keep the re-dump everywhere. Rejected: it drops the operator's comments,
which change 7 already fixed for handoff.

**D10 — Prepare exits 1 when it warns.** It exits 2 on an error, 1 on warnings only, and 0 when
clean. This follows the 0/1/2 convention and change 7's `parity record`.

Alternative considered: keep exit 0 with warnings. Rejected: scripts would miss a kept harness.

**D11 — Record, status, and the tracker are unchanged.**
- The vocabulary, the `change` backing for `expected_diff`, scenario hashes, and staleness stay
  as they are.
- No `witnessed` field (decided 2026-11-07). The interface is known per workspace, and the 56
  existing verdicts stay current.

## Compatibility

- **Additive:**
  - `--interface`;
  - the `parity.interface`, `parity.legacyUrl`, and `parity.modernUrl` keys;
  - the new adapter files (`checks.py`, `deliberate.py`, `normalize.py`);
  - `W_PARITY_HARNESS_KEPT`.
- **Changed for new or upgraded harnesses:** the seam signatures.
  - `perform(scenario)` → `perform(client, side, scenario)`
  - `read(objects)` plus `reduce(rows, seed_sql)` → `read(side, seed_sql)`
  - `align(seed_sql, legacy_profile, modern_profile)` → `align(side, seed_sql)`

  A workspace with any filled adapter keeps its whole old set (D8).
- **Changed behavior:**
  - `ds2 parity prepare` exits 1 on any warning, including the existing `W_PARITY_MISSING` for
    an authored edge naming an unknown slug.
  - A `parity` block that exists but lacks keys now gains them (D9).
  - The Flask run and the Go target keep their harness sets, so every prepare over them warns
    and exits 1 (D8).
- **Unchanged:** stores, verdicts, the `parity record` input shape, `parity status`, the tracker,
  and `handoff`'s exit codes (the new warning appears in its findings, with exit 0).

## Risks / Trade-offs

- **[The strict rule asks for more checks]** → On the Flask data, 1 of 56 verdicts would change.
  Each failure names the first difference, so the operator sees what to accept.
- **[Normalization hides a meaningful difference]** (a timestamp's semantics, a token's
  lifetime) → Checks see the raw outcomes and can fail an otherwise matching scenario (D2).
- **[A minimal HTTP client]** → It covers JSON, raw bodies, headers, and cookies. An action needing
  more (multipart, streaming) can make its own calls; the client is a convenience, not a
  contract.
- **[Re-seeding every scenario is slow on large seeds]** → `--scenario KEY` runs one. Isolation
  is worth the time: the rig needed it for correctness.
- **[A forgotten digest makes a future upgrade look edited]** → The registry test (D8), plus the
  warning names the file rather than failing silently.

## Migration Plan

Nothing migrates. Existing harnesses keep working as they are, and an unedited one upgrades on
the next prepare.

Real-data check, before archiving. Every ds2 command is pointed only at scratch copies.
1. Copy the Flask run and `go-realworld` into the scratch directory, and take the sha256 of
   both real trees.
2. Run `ds2 parity prepare <run-copy> --interface http`. Expect exit 1 with
   `W_PARITY_HARNESS_KEPT` naming the three filled adapters.
3. Move the copy's adapters aside and prepare again. Expect the HTTP harness and stubs, written.
4. Copy that set into the Go copy's `.derive-spec/parity/`. Fill its adapters for
   `derive-authentication-access-control` from `acts.py`:
   - the actions;
   - RULE-034 and RULE-040 as deliberate differences;
   - `align` and `read` through `psql`, as `run_parity.py` does.

   This change is chosen because its 8 recorded verdicts cover `same` (5), `expected_diff` (2),
   and the unchecked `meets` (RULE-028).
5. Start the rig (`docker compose up -d --build`, then the Go port on `:18080`). Run
   `python .derive-spec/parity/harness.py openspec/changes/archive/2026-11-04-derive-authentication-access-control`.
6. Expected result:
   - the five `same` and two `expected_diff` verdicts are reproduced;
   - RULE-028 is `failed`, naming its first response difference;
   - any other mismatch is investigated and reported, not adjusted away.
7. Pipe the output into `ds2 parity record --stdin <run-copy>`. Expect it to record with no error
   finding (RULE-028's `failed` is valid vocabulary).
8. Confirm both real trees' sha256 are unchanged. Commit nothing in the Go repo.

Rollback removes the flag, the new templates, and the registry. Upgraded harnesses keep working,
because they only call adapters.
