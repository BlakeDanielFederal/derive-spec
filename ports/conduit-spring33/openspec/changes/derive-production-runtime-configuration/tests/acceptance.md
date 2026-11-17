<!-- exported by ds2 handoff from run run-20261116-035827 at 2026-11-16T04:24:14+00:00
     Legacy evidence for this change: edit an entry only to correct what the legacy
     system does, and correct its requirement with it. -->

# Acceptance — derive-production-runtime-configuration

The implementation order is in `openspec/INDEX.md`. Confirm these dependencies are complete first: `derive-ruby-on-rails-realworld-example-app-setup` (gate-passed).

Each rule closes on parity: `same`/`meets`, or a disposition-backed
`expected_diff`. What the harness compares is the workspace's declared
`parity.interface` (database state, plus responses under `http`).

## RULE-035 — Production loads code once, up front, with no reloading

Given: Production
When: The app boots
Then: All code is eager loaded and class caching is on, so code changes need a restart

Edge cases: Rake tasks ignore eager_load, per the Rails behavior noted in the comment.
Citation: `config/environments/production.rb:7-13`

## RULE-058 — Production hides detailed error reports

Given: The app runs in production
When: A request raises an error
Then: The generic error response is shown, not the full debug report

Edge cases: None in this file. Development and test set the same flag to true.
Citation: `config/environments/production.rb:16-16`

## RULE-059 — Production static file serving is opt-in via environment variable

Given: Production
When: RAILS_SERVE_STATIC_FILES is set and non-blank
Then: Static file serving is on

Edge cases: A blank or whitespace-only value counts as not set.
Citation: `config/environments/production.rb:24-24`

## RULE-060 — Uploaded files stored on local disk in every environment

Given: Production
When: A file is uploaded through Active Storage
Then: It is saved to the :local service defined in storage.yml

Edge cases: None.
Citation: `config/environments/production.rb:34-34`

## RULE-061 — Production schema is not dumped after migrations

Given: Production
When: A migration runs
Then: db/schema.rb is not regenerated

Edge cases: None.
Citation: `config/environments/production.rb:85-85`

## RULE-064 — Sensitive request parameters are masked in logs

Given: A request carries a parameter whose name contains one of the configured fragments
When: The request parameters are written to the Rails log
Then: The value is replaced with [FILTERED]

Edge cases: Matching is by substring on the parameter name, so 'passw' covers password and password_confirmation; Nested parameters are covered by the Rails filter's default behavior (framework behavior, not visible in this file)
Citation: `config/initializers/filter_parameter_logging.rb:6-8`

## RULE-076 — Production log level and request tagging

Given: Production
When: The app writes log lines
Then: Only info and higher are logged, each tagged with the request_id

Edge cases: None.
Citation: `config/environments/production.rb:46-49`

## RULE-077 — Production locale fallback and mailer caching

Given: Production
When: A translation is missing, or a mailer renders
Then: The default-locale text is used, and mailer fragment caching is not used

Edge cases: None.
Citation: `config/environments/production.rb:58-66`

## RULE-078 — Production suppresses deprecation reports and uses full log formatter

Given: Production
When: Deprecated APIs are used or log lines are written
Then: No deprecation is reported, and lines use the standard Logger::Formatter

Edge cases: None.
Citation: `config/environments/production.rb:69-72`

## RULE-079 — Production logs to stdout when requested

Given: Production
When: RAILS_LOG_TO_STDOUT is non-blank
Then: The logger writes to STDOUT with the default formatter and tagged logging

Edge cases: If it is unset, the default file logger is used.
Citation: `config/environments/production.rb:78-82`
