# Brief for v3 port implementation agents (shared by every change)

You implement OpenSpec changes in a NEW Java 21 / Spring Boot 3.3 service that replaces a
legacy Rails app. Work fully autonomously; the operator pre-approved the decisions below.
Where something is ambiguous, choose the idiomatic Spring answer that keeps the API
contract (section "Contract") and note it in your report.

## Where things are
- Port repo (your working tree): /home/user/derive-spec/ports/conduit-spring33-v3
- THE ARCHITECTURE: /home/user/derive-spec/ports/conduit-spring33-v3/openspec/target-architecture.md
  (the run's architecture file, copied there by handoff). Read it first and follow it: module
  layout (module:core, module:persistence, server:api), record DTOs with @Valid,
  @RestControllerAdvice, Spring Security oauth2-resource-server with HS256 (NimbusJwtDecoder/
  Encoder), Spring Data repositories + Specifications + Pageable, @EntityGraph or batched
  queries (no N+1), @ConfigurationProperties + profiles, Flyway with ddl-auto=validate.
- OpenSpec apply workflow: follow .claude/skills/openspec-apply-change/SKILL.md in the port repo.
  `openspec instructions apply --change <change-id> --json`, read every contextFiles entry,
  work tasks in order, tick `- [ ]` -> `- [x]` in tasks.md.
- Legacy source (READ ONLY): /home/user/refs/alexeymezenin/ruby-on-rails-realworld-example-app.
  Running legacy app: http://localhost:3000 (Rails 7.0, SQLite at
  /home/user/run/rails-legacy/db/development.sqlite3). Probe it with curl to learn behavior.
- Databases: PostgreSQL 16 on localhost:5432, user/pass conduit/conduit; `conduit_v3` for the
  running app, `conduit_v3_test` for tests. Testcontainers is unavailable (no Docker daemon).
- FORBIDDEN: never open, read, grep or copy anything under /home/user/refs/1chz,
  /home/user/run/ref-1chz, /home/user/gothinkster, /home/user/run/rw-spec, or the v1 port
  (/home/user/run/v1-port-leftovers, /home/user/run/v1-worktree, branch claude/ecstatic-gauss-6fa96c), and the v2 port (/home/user/derive-spec/ports/conduit-spring33-v2 on other branches, branch claude/conduit-v2-spring-idiomatic, http://localhost:8080). The architecture file
  is your only design input besides the change artifacts.

## Contract (must match legacy) vs mechanism (yours)
- MATCH: routes and HTTP methods, status codes, JSON field names / nesting / value types,
  which requests need a token, and stored rows (legacy table/column names). Legacy quirks
  that are part of that contract stay (e.g. login is POST /api/auth/login with top-level
  email/password; registration returns the user without a token; article reads need a token;
  a non-owner gets 401). Unanswered design questions: keep the legacy contract.
- DO NOT REPRODUCE Rails mechanisms: no strong-params / params-wrapper emulation, no Ruby
  exception text, no Ruby number parsing, no `.json` suffix routes, no RAILS_* variables, no
  hand-built SQL mimicking ActiveRecord, no JSON key-order emulation, no Rails-compatible token
  format (our own HS256 tokens with a >= 256-bit secret are fine). Legacy code citations are
  EVIDENCE of behavior: read them to understand WHAT happens, then implement it the Spring way.
  If matching an observable status code or field truly requires unusual code, prefer the
  simplest Spring construct (an exception mapped in the @RestControllerAdvice, a validation
  annotation, a repository query) and explain it in verify.md.

## Tests (test-first)
- For each key: write the tests its tests/test-plan.md rows name, run them red, implement, run
  green, fill the row (Test file, Test name, State=green, Proof=exact command).
- Use the architecture's test layers: unit tests for core services, @DataJpaTest for
  persistence against `conduit_v3_test`, @WebMvcTest/MockMvc for controllers and security, a
  few @SpringBootTest end-to-end tests.

## Parity (the closing check)
- The run has DRAFTED ACTS: openspec/changes/<id>/parity/acts.json. The harness performs them
  itself; you do not write act.py entries unless a drafted act is wrong for the port (then add
  an override as the adapters' docs say, and say why).
- Comparison is contract-only: the operator's .derive-spec/parity/adapters/normalize.py and
  checks.py ignore error message text, key order and 500 bodies. Do not edit harness.py,
  _db.py, align.py, read_db.py, normalize.py or checks.py; report if you think one is wrong.
- Run: build and start the port on :8083 (kill any previous instance: `fuser -k 8083/tcp`),
  then `scripts/parity.sh openspec/changes/<change-id>` from the port root. Fix every `failed`
  verdict in the port (never by imitating a Rails mechanism; if the only fix is mechanism
  imitation, stop and report it). Leave the port running on :8083 at the end.
- Legacy runs as one shared process: do not restart it or edit its files.

## Done means
- `./gradlew build` passes (all modules, all tests).
- All tasks ticked, test-plan rows green, verify.md written, parity verdicts recorded.
- Do not git commit; the orchestrator commits.

## Report (under 400 words)
Classes/modules added; test count and build result; per key the parity verdict; every place you
had to bend the architecture to keep the contract, and why; anything left open.
