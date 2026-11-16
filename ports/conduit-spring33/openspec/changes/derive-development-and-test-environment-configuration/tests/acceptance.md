<!-- exported by ds2 handoff from run run-20261116-035827 at 2026-11-16T04:24:14+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-development-and-test-environment-configuration

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-004 — Test static file serving with 1-hour cache header

Given: Test environment
When: A static file is requested
Then: Cache-Control is public, max-age=3600

Edge cases: None.
Citation: `config/environments/test.rb:20-23`

## RULE-018 — Development fails loudly on pending migrations

Given: Development with unapplied migrations
When: A page is loaded
Then: An error is raised, so the request is rejected until migrations are run

Edge cases: None.
Citation: `config/environments/development.rb:51-51`

## RULE-041 — Development reloads code and does not eager load

Given: Development
When: Code changes or the app boots
Then: Code is reloaded on change and is not eager loaded at boot

Edge cases: None.
Citation: `config/environments/development.rb:9-12`

## RULE-062 — Test environment raises exceptions and disables CSRF and caching

Given: Test environment
When: Requests are made in tests
Then: Exceptions are raised rather than rendered, CSRF checks are skipped, and the null cache store is used

Edge cases: None.
Citation: `config/environments/test.rb:26-34`

## RULE-063 — Test emails are captured and not delivered

Given: Test environment
When: A mail is sent
Then: It is added to ActionMailer::Base.deliveries and is not sent

Edge cases: None.
Citation: `config/environments/test.rb:44-44`

## RULE-073 — Development shows full errors and server timing

Given: Development
When: A request is handled
Then: Detailed error pages and Server-Timing headers are shown

Edge cases: None.
Citation: `config/environments/development.rb:15-18`

## RULE-074 — Development caching is toggled by a marker file

Given: Development
When: tmp/caching-dev.txt exists
Then: A memory store cache is used, and static files are served with Cache-Control public, max-age=2 days (2*86400 = 172800 s)

Edge cases: The marker file is checked once, at boot.
Citation: `config/environments/development.rb:22-31`

## RULE-075 — Development mailer errors ignored; deprecations logged but disallowed list empty

Given: Development
When: A mail delivery fails or a deprecation fires
Then: No error is raised for mail, and the deprecation is logged

Edge cases: With an empty disallowed list, the :raise setting has no effect.
Citation: `config/environments/development.rb:37-48`

## RULE-080 — Test eager loading only in CI

Given: Test environment
When: ENV CI is non-blank
Then: eager_load is true

Edge cases: None.
Citation: `config/environments/test.rb:17-17`

## RULE-081 — Test deprecations go to stderr

Given: Test environment
When: A deprecation fires
Then: It is printed to stderr and is not raised

Edge cases: With an empty disallowed list, the :raise setting has no effect.
Citation: `config/environments/test.rb:47-53`
