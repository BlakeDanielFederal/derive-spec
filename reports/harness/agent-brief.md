# Brief for port implementation agents (shared by every change)

You implement OpenSpec changes in a Java port of a legacy Rails app. Work fully
autonomously: the operator is asleep and pre-approved the decisions below. Do not
ask questions; where something is ambiguous, preserve the legacy Rails behavior and
note it in your report.

## Where things are
- Port repo (your working tree): /home/user/derive-spec/ports/conduit-spring33 — Spring Boot 3.3.13, Java 21,
  Gradle wrapper, package `io.conduit`. The setup change is DONE: Flyway schema with the legacy
  table/column names, entities User/Article/Comment/Tag (+ repositories, UserService,
  ArticleService, CommentService, PasswordDigester bcrypt cost 12, ActiveModel-style validation
  errors under io.conduit.common, stateless security under io.conduit.config, signing secret from
  env CONDUIT_SECRET_KEY_BASE, fail-fast when blank). Read the existing code before adding to it;
  extend it, do not duplicate it.
- OpenSpec apply workflow: follow /home/user/derive-spec/ports/conduit-spring33/.claude/skills/openspec-apply-change/SKILL.md.
  From the port root run `openspec instructions apply --change <change-id> --json`, read every
  contextFiles entry (proposal, specs, design, tests/acceptance.md, tests/test-plan.md, tasks.md)
  and work tasks in order, ticking `- [ ]` -> `- [x]` in tasks.md.
- Legacy source (READ ONLY): /home/user/refs/alexeymezenin/ruby-on-rails-realworld-example-app
  (Rails 7.0.4). Acceptance citations are relative to it.
- Running legacy app: http://localhost:3000 (SQLite at /home/user/run/rails-legacy/db/development.sqlite3).
  Probe it freely with curl to see exactly what it returns (status codes, JSON shapes, error
  bodies). Legacy routes: POST /api/users (register, {"user":{...}}), POST /api/auth/login (top-level
  {email,password}; returns the user fields + token, not nested), GET/PUT /api/user, GET
  /api/users/:id, /api/profiles/:username[/follow], /api/articles[/:slug[/favorite|/comments[/:id]]],
  GET /api/articles/feed, GET /api/tags; and outside /api: resources :comments, :tags, :articles.
  Authorization header: legacy takes the LAST word of the header as the JWT ("Token x" or "Bearer x").
  Note: every ArticlesController action requires auth (anonymous GET /api/articles returns 401).
- FORBIDDEN: never open, read, grep or copy anything under /home/user/refs/1chz, /home/user/run/ref-1chz,
  /home/user/gothinkster or /home/user/run/rw-spec. They are held out as an independent comparison.

## Decisions (apply; do not ask)
1. Port behavior = legacy behavior, including its quirks and bugs (status codes, error JSON shapes,
   field names, 500s where Rails raises), unless the change's design.md explicitly decides otherwise.
   Unanswered SME questions in design.md: keep legacy behavior (keep-by-default) and say so.
2. Tests: JUnit 5 against the local PostgreSQL `conduit_test` DB (user/pass conduit/conduit) using the
   existing test setup (`test` profile). Testcontainers is unavailable (no Docker daemon). Test-first:
   write the tests a key's tests/test-plan.md rows name, run them red, implement, run green, then fill
   the row (Test file, Test name, State=green, Proof=exact command that passed). MockMvc or
   @SpringBootTest(webEnvironment=RANDOM_PORT) for HTTP behavior.
3. JWT: match legacy (`jwt` gem HS256, payload {user_id, exp = now + 48h}, key = secret_key_base string).
   Use a small JWT library (e.g. io.jsonwebtoken:jjwt 0.12.x or com.auth0:java-jwt) or Nimbus.
4. JSON: match legacy key names and nesting exactly (e.g. camelCase where Rails emits tagList /
   favoritesCount / articlesCount, snake_case created_at/updated_at where Rails serializes model
   attributes). Timestamps: ISO-8601 with milliseconds and Z like Rails ("2026-11-16T04:28:14.034Z").
5. Parity harness (THE closing check). In .derive-spec/parity/adapters/ the operator already filled
   align.py, read_db.py (+ _db.py) and act.py (a dispatcher). For each key of your change, add an
   action to a module `acts_<change-id minus "derive-", dashes->underscores>.py` with
   `ACTS = {"RULE-NNN": fn(client, side, scenario) -> list}`, using helpers in `_http.py`
   (register/login/signed_up/auth/create_article). Every action sends identical requests to both
   systems (never branch on `side`) and returns the responses the rule is about, as [status, body]
   lists. Before each scenario both databases are emptied and ids restart at 1, so create the data
   each act needs inside the act. Do not edit harness.py, _db.py, align.py, read_db.py or act.py.
   A key that cannot be observed over HTTP at all (pure configuration, schema-only) gets NO action;
   list it in your report as "not HTTP-observable".
   Run it from the port root with both systems up:
     1) build + start the port:  ./gradlew bootJar -q && (CONDUIT_SECRET_KEY_BASE=parity-local-secret nohup java -jar build/libs/conduit-0.1.0.jar > build/port.log 2>&1 &)   (kill any previous instance on :8080 first: `fuser -k 8080/tcp`)
     2) scripts/parity.sh openspec/changes/<change-id>   (runs every key that has an action, one at a time, and lists keys without one; `--scenario RULE-NNN` for one key)
   It records verdicts with `ds2 parity record`. Verdicts: same / meets / failed. Fix every `failed`
   (in the port, or in the act if the act is wrong) and rerun. Then `ds2 parity status . --json` from
   the port root shows per change what is missing. Leave the port running on :8080 when you finish.
   Legacy runs as one shared process: do not restart it, do not edit its files.
6. Do not edit proposal.md, design.md, specs/ or tests/acceptance.md. Only tasks.md checkboxes,
   tests/test-plan.md rows, tests/verify.md (write at the end: what was verified, commands, deviations).
7. `./gradlew build` must pass at the end (all tests, including the earlier changes' tests).
8. Do not git commit; the orchestrator commits.

## Final report (under 400 words)
Endpoints/classes added; test count and final build result; per key the parity verdict (same/meets/
failed/no action) — or run `ds2 parity status . --json` and summarize; deviations from tasks/design
and why; legacy behaviors that surprised you; anything left open.
