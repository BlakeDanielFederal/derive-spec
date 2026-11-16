# Verify — derive-production-runtime-configuration

Date: 2026-11-16. Stack: Java 21, Spring Boot 3.3.13, local PostgreSQL 16. "Production" is the
port's **default profile** (no profile active); development = `dev`, test = `test`.

## What was built

| Rule | Port mechanism | Where |
|---|---|---|
| RULE-035 eager load, no reload | `spring.main.lazy-initialization: false`; devtools is `developmentOnly` (never in the jar) | application.yml, build.gradle |
| RULE-058 generic errors | `io.conduit.config.ErrorResponses` (`conduit.errors.detailed=false`): body `{"status":N,"error":"<reason>"}` (Rails PublicExceptions, API format); `server.error.include-*: never` | ErrorResponses, application.yml |
| RULE-059 static files opt-in | `spring.web.resources.add-mappings: ${conduit.runtime.serve-static-files}`, true only when `RAILS_SERVE_STATIC_FILES` is non-blank (`io.conduit.config.RuntimeToggles`); `public/robots.txt` copied to `classpath:/public/` | RuntimeToggles, application.yml |
| RULE-060 local disk uploads | `io.conduit.storage.DiskStorage`, service `local` → root `storage/`, Active Storage path layout `ab/cd/<key>` (test uses `tmp/storage`) | DiskStorage |
| RULE-061 no schema dump | Flyway only applies the checked-in migrations; nothing writes a schema file | SchemaDumpTest |
| RULE-064 parameter filtering | `io.conduit.web.ParameterFilter` (legacy fragments appended to `conduit.logging.filter-parameters`, case-insensitive substring, nested) used by `io.conduit.web.RequestLogging` (Rails `Started` / `Parameters:` / `Completed` lines) | web package |
| RULE-076 info level + request tag | `logging.level.root: INFO`; `io.conduit.web.RequestIdFilter` (ActionDispatch::RequestId: incoming id cleaned to `[\w-@]`, ≤255, else UUID; `X-Request-Id` response header; MDC `request_id`); pattern prefixes `[request_id] ` | RequestIdFilter, application.yml |
| RULE-077 i18n fallback, no mailer caching | `messages.properties` (legacy en.yml `hello`), `spring.messages.fallback-to-system-locale: false`; `conduit.mailer.perform-caching: false` (mailer renders fresh every time) | application.yml |
| RULE-078 no deprecation reports, Logger::Formatter | `io.conduit.common.Deprecations` behavior `silence`; log pattern `I, [yyyy-MM-ddTHH:mm:ss.SSSSSS #pid]  INFO -- : [tag] msg` | Deprecations, application.yml |
| RULE-079 log destination | `logging.file.name: log/production.log`; `RAILS_LOG_TO_STDOUT` non-blank → console on, file off (`logging.threshold.*` from RuntimeToggles) | RuntimeToggles, application.yml |

## Commands

| Check | Command | Result |
|---|---|---|
| Each test-plan row (20) | the command in its Proof column | passed |
| Full build | `./gradlew build` | BUILD SUCCESSFUL, 231 tests, 0 failures |
| Eager test run | `CI=1 ./gradlew test --rerun-tasks` | BUILD SUCCESSFUL |
| Parity | `scripts/parity.sh openspec/changes/derive-production-runtime-configuration` | RULE-076 `same` |

Logging rules (076/078/079) are proven in a child JVM (`ProductionLoggingTest` runs
`LogProbe` with the real application.yml in a temp working directory) so the test JVM's logging
is not reconfigured. Acts: `.derive-spec/parity/adapters/acts_production_runtime_configuration.py`.

Not HTTP-observable on the harness (legacy :3000 runs **development**, so production-only
behavior cannot be compared): RULE-035, 058, 059, 060, 061, 064, 077, 078, 079 — JUnit rows above.

## Operator notes

- Every code change needs a restart (no reloading in the jar).
- `RAILS_SERVE_STATIC_FILES=1 java -jar build/libs/conduit-0.1.0.jar` serves `public/` files; empty
  or whitespace-only counts as unset.
- Logs go to `log/production.log` under the working directory. `RAILS_LOG_TO_STDOUT=1 java -jar …`
  sends them to stdout instead (empty/whitespace counts as unset). A boot failure is always
  printed to stderr as well (ConduitApplication), so `nohup … > build/port.log` still shows it.
- Uploads go to `storage/` on the local disk of this instance only: with several instances or
  redeploys, mount a persistent shared volume (design open question RULE-060 unanswered).

## Deviations and notes

- Order of work: tests were written right after the configuration skeleton rather than strictly
  before it; each was run green afterwards. No row was skipped.
- RULE-035 "Rake tasks ignore up-front loading" is n/a: the port has no rake-like task runner;
  schema work is Flyway, which runs without booting the application context.
- RULE-058: Rails renders the public error page for an HTML/Accept-less request (empty body,
  no public/404.html exists) and `{"status","error"}` for JSON; the port answers with the JSON
  form for every request.
- Logback timestamps carry milliseconds padded to 6 digits (`.829000`), not microseconds.
- The Hikari pool now follows legacy database.yml (`pool = RAILS_MAX_THREADS`, default 5); test
  `spring.properties` caps the cached test contexts at 8 (connection slots).
