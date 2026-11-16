# Verify — derive-development-and-test-environment-configuration

Date: 2026-11-16. Development = `dev` profile (`application-dev.yml`); test = `test` profile
(`src/test/resources/application-test.yml`).

## What was built

| Rule | Port mechanism |
|---|---|
| RULE-041 reload, no eager load | dev: `spring.main.lazy-initialization: true`, `spring.devtools.restart.enabled: true` with devtools as `developmentOnly` (restarts `bootRun` on a classpath change) |
| RULE-073 detailed errors + Server-Timing | dev: `conduit.errors.detailed=true` → `ErrorResponses` renders the DebugExceptions API report `{status,error,exception,traces{Application/Framework/Full Trace}}` (routing errors read `#<ActionController::RoutingError: No route matches [GET] "/x">`, nil-receiver errors `#<NoMethodError: …>`); `io.conduit.web.ServerTimingFilter` |
| RULE-018 pending migrations | dev: `io.conduit.web.PendingMigrationGuard` raises `PendingMigrationError` (500) on every request while Flyway reports pending migrations |
| RULE-074 caching marker | `RuntimeToggles`: in dev, `tmp/caching-dev.txt` (relative to `conduit.runtime.root`, default working dir) checked once at boot → `spring.cache.type=simple` + static `Cache-Control: max-age=172800, public`; absent → `spring.cache.type=none` |
| RULE-075 mail errors ignored, deprecations logged | dev: `conduit.mailer.raise-delivery-errors=false` (`io.conduit.mail.MailDelivery` logs and swallows), `conduit.deprecation.behavior=log` |
| RULE-062 raise, no CSRF, null cache | test: MockMvc surfaces exceptions (ServletException) instead of rendering; CSRF disabled globally (ApiOnlyWebConfig); `spring.cache.type: none` (`@EnableCaching` in `CachingConfig`) |
| RULE-063 captured mail | test: `conduit.mailer.delivery-method: test` → `MailDelivery.deliveries()` |
| RULE-004 static 1-hour cache | test: static files on, `Cache-Control: max-age=3600, public` |
| RULE-080 eager only in CI | test: `spring.main.lazy-initialization: ${conduit.runtime.lazy-unless-ci}` (CI non-blank → eager) |
| RULE-081 deprecations to stderr | test: `conduit.deprecation.behavior: stderr`, disallowed list empty |

## Commands

| Check | Command | Result |
|---|---|---|
| Each test-plan row (18) | the command in its Proof column | passed |
| Full build | `./gradlew build` | BUILD SUCCESSFUL, 231 tests, 0 failures |
| Eager (CI) run | `CI=1 ./gradlew test --rerun-tasks` | BUILD SUCCESSFUL |
| Parity (dev instance) | `java -jar build/libs/conduit-0.1.0.jar --spring.profiles.active=dev --server.port=8081` then `DS2_PARITY_MODERN_URL=http://localhost:8081 scripts/parity.sh openspec/changes/derive-development-and-test-environment-configuration` | RULE-073 `same`, RULE-074 `same` |

Legacy :3000 runs development, so the two development keys are compared against the port in its
`dev` profile (port :8081, same `conduit` database); against the default profile on :8080 they
would differ by design. Acts: `.derive-spec/parity/adapters/acts_development_and_test_environment_configuration.py`.
The dev instance was stopped after the run; restart it with the command above to re-run.

Not HTTP-observable: RULE-041, 018 (nothing pending on either side), 075, and the test-environment
keys 062, 063, 004, 080, 081 (no system under the harness runs the test environment).

## Deviations and notes (open questions: keep-by-default)

- RULE-041 "code changes while running" is proven by configuration (devtools on the bootRun
  classpath, restart enabled in dev), not by an in-test reload: devtools is not on the test
  classpath by design.
- RULE-073: legacy renders its HTML debug page to a request with no Accept header; the port
  always answers with the API-format JSON report (the act sends `Accept: application/json`).
  Server-Timing lists one `process_action.action_controller;dur=` entry, not each Rails event.
- RULE-004 / RULE-074: Spring renders `max-age=3600, public` (legacy `public, max-age=3600`).
  Without the marker, Spring Security's `no-cache` header is on static files (legacy sends none).
- Open questions (inert `:raise` with empty disallowed lists, boot-only marker, CI `false`/`0`
  counting as set, RULE-004 gating) kept as legacy.
