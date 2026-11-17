# Verify — derive-application-server-and-mailer-defaults

Date: 2026-11-16.

## What was built

| Rule | Port mechanism |
|---|---|
| RULE-070 default sender | `io.conduit.mail.ApplicationMailer`: `from@example.com` unless the mailer (`defaultFrom()`) or the mail call sets one |
| RULE-071 shared layout | the legacy `layouts/mailer.html.erb` / `mailer.text.erb` copied to `templates/layouts/`; each part's content replaces `<%= yield %>` |
| RULE-082 dev worker timeout | `RuntimeToggles` sets `conduit.server.worker-timeout=3600s` when the resolved environment is development; absent otherwise (`io.conduit.config.ServerDefaults.Properties`) |
| RULE-083 port / environment / pidfile | `server.port: ${PORT:8080}`; `RAILS_ENV` selects the profile when none is chosen (`io.conduit.config.RailsEnvProfile`: development→dev, test→test, production→default); `spring.pid.file: ${PIDFILE:tmp/pids/server.pid}` written by `ApplicationPidFileWriter` (ConduitApplication) |
| RULE-084 threads | `server.tomcat.threads.max: ${RAILS_MAX_THREADS:5}`, `min-spare: ${RAILS_MIN_THREADS:${RAILS_MAX_THREADS:5}}`, no validation |

Mail delivery (`io.conduit.mail.MailDelivery`) uses SMTP (`spring-boot-starter-mail`,
localhost:25 like ActionMailer's default) except in test.

## Commands

| Check | Command | Result |
|---|---|---|
| Each test-plan row (10) | the command in its Proof column | passed |
| Full build | `./gradlew build` | BUILD SUCCESSFUL, 231 tests, 0 failures |
| Parity | `scripts/parity.sh openspec/changes/derive-application-server-and-mailer-defaults` | no key has an action |

Not HTTP-observable: RULE-070, 071 (legacy defines no mailer action, nothing sends mail),
RULE-082, 083, 084 (process configuration).

## Deviations (operator decisions; open questions keep-by-default)

- RULE-083: with `PORT` unset the port listens on **8080**, not 3000 (legacy occupies 3000 beside
  it and the harness expects 8080); with `RAILS_ENV` unset and no profile the port runs its
  **default, production-like** profile, not development. Consequently RULE-082's "no environment
  set" scenario resolves to development only in the `dev` profile.
- RULE-082: Tomcat has no forked worker processes; the timeout is resolved and exposed but has
  nothing to terminate (legacy's `workers` line is commented out too, so Puma never applies it).
- `from@example.com` kept as the default sender (open question).
