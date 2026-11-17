<!-- exported by ds2 handoff from run run-20261116-035827 at 2026-11-16T04:24:14+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-application-server-and-mailer-defaults

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-070 — Default sender address for outgoing email

Given: A mailer class inherits from ApplicationMailer and does not set its own from address
When: An email is built from that mailer
Then: The From header is set to the placeholder address from@example.com

Edge cases: A subclass or an individual mail call can override the default from address.
Citation: `app/mailers/application_mailer.rb:2-2`
Anchor: ApplicationMailer

## RULE-071 — Shared mailer layout

Given: A mailer inherits from ApplicationMailer
When: The email body is rendered
Then: The 'mailer' layout (in app/views/layouts) wraps the content

Edge cases: none
Citation: `app/mailers/application_mailer.rb:3-3`
Anchor: ApplicationMailer

## RULE-082 — Development worker timeout

Given: RAILS_ENV is development, or unset (which defaults to development)
When: A worker is unresponsive
Then: It is terminated after 3600 seconds

Edge cases: Not applied in other environments, so Puma's default timeout applies there
Citation: `config/puma.rb:14-14`

## RULE-083 — Listening port, environment and pidfile defaults

Given: PORT, RAILS_ENV and PIDFILE are unset
When: Puma starts
Then: It uses port 3000, environment development, and pidfile tmp/pids/server.pid

Edge cases: A missing RAILS_ENV silently runs the server as development, which is risky in production deployments
Citation: `config/puma.rb:18-25`

## RULE-084 — Server concurrency limits

Given: Puma starts
When: RAILS_MAX_THREADS or RAILS_MIN_THREADS is unset
Then: Max threads is 5 and min threads equals max threads

Edge cases: ENV values are strings and are not validated or range-checked
Citation: `config/puma.rb:7-9`
