# Proposal

## Why

Developers and automated test runs need predictable, distinct environment behavior: development should favor fast feedback and visible failures, while the test environment should be deterministic, isolated from external side effects, and strict about errors. These behaviors are currently only implicit in legacy configuration and have no behavior contract in the rebuilt system.

## What Changes

- Define development-environment behavior:
  - Code is reloaded on change and is not eagerly loaded at boot (RULE-041).
  - Detailed error pages and server timing information are shown for every request (RULE-073).
  - A pending, unapplied data migration causes page loads to fail loudly until migrations are run (RULE-018).
  - Caching is opt-in via a marker file checked once at boot. When it is present, a memory cache is used and static files are served with a 2-day public cache lifetime (RULE-074).
  - Mail delivery errors are ignored, and deprecation notices are logged. The disallowed-deprecation list is empty, so the raise setting has no effect (RULE-075).
- Define test-environment behavior:
  - Exceptions are raised rather than rendered, request forgery checks are skipped, and caching is disabled with a null store (RULE-062).
  - Outgoing mail is captured in memory and never delivered (RULE-063).
  - Static files are served with a 1-hour public cache lifetime (RULE-004).
  - Eager loading is enabled only when the CI indicator is non-blank (RULE-080).
  - Deprecation notices go to stderr and are not raised. The disallowed list is empty, so the raise setting has no effect (RULE-081).

No breaking changes. This change records existing behavior.

## Capabilities

### New Capabilities
- `platform/dev-test-config`: Behavior contract for development and test environment settings: code reloading, error visibility, migration checks, caching, mail handling, deprecation handling and CI-conditional loading (RULE-004, RULE-018, RULE-041, RULE-062, RULE-063, RULE-073, RULE-074, RULE-075, RULE-080, RULE-081).

### Modified Capabilities

None. No existing specs are present under `openspec/specs/`.

## Impact

- Affected: the development and test environment configuration files of the legacy application (`config/environments/development.rb`, `config/environments/test.rb`). The rebuilt system must reproduce the equivalent behavior.
- No API, data model or dependency changes.
- **Out of scope**: production and staging configuration, deployment infrastructure, logging plumbing, the framework's internal mechanisms, UI chrome, and any suspected defects or open questions about these settings (these belong in design.md).
