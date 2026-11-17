# Design

## Context

See proposal.md (Why, What Changes) for motivation and scope. The behavior being recorded comes from two legacy configuration files, `config/environments/development.rb` and `config/environments/test.rb`. Each rule maps to one or more declarative settings. The settings are read once, at application boot, with no runtime branching except two conditions. One is the presence of the marker file `tmp/caching-dev.txt` (RULE-074). The other is a non-blank `CI` environment variable (RULE-080).

Constraints that shape the approach:
- The rebuilt system must reproduce the observable behavior. The legacy setting names are evidence of that behavior, not an interface to copy.
- Production and staging are out of scope. This change adds no API, data model or dependency changes.
- Suspected defects and unresolved questions are kept out of the specs and listed under Open Questions.

## Goals / Non-Goals

**Goals:**
- Give development and test two distinct, documented behavior profiles. Development favors fast feedback and visible failures. Test favors determinism, isolation from side effects and strictness.
- Keep every behavior traceable to a rule and a legacy citation (see Rule Details).
- Make each profile selectable by environment alone. The only extra inputs are the caching marker file (development) and the CI indicator (test).

**Non-Goals:**
- Designing production or staging configuration, or deployment, logging or framework internals.
- Changing any recorded behavior, including behavior that looks like a defect (see Open Questions).
- Making the marker-file check or the CI check dynamic at runtime.

## Decisions

**1. Treat each environment as a fixed profile resolved at boot.**
The rules (RULE-041, RULE-062, RULE-073 and others) are static settings, so a profile that is read once and then immutable reproduces them exactly.
- Alternative: runtime-toggleable settings. Rejected because the rules and the edge case on RULE-074 say the marker file is checked once, at boot.

**2. Opt-in development caching via a marker file (RULE-074).**
The rules force this design. Caching is off by default so developers see fresh behavior. When `tmp/caching-dev.txt` exists at boot, a memory cache store is used and static files get `Cache-Control: public, max-age=172800`.
- Alternative: an environment variable or flag. Rejected because the contract specifies the marker file.

**3. Development fails loudly (RULE-018, RULE-073).**
Pending migrations reject page loads with an error until migrations are run. Detailed error pages and Server-Timing headers are always shown. This favors visible failures over silent degradation.

**4. Development reloads code and defers loading (RULE-041).**
Code is reloaded on change and is not eager loaded at boot. This favors fast startup and fast edit-reload cycles.

**5. Test isolation and strictness (RULE-062, RULE-063).**
Exceptions are raised instead of rendered, so failures surface in the test. CSRF checks are skipped, so tests need no tokens. The null cache store removes cross-test state. Mail uses the in-memory test delivery method, which captures messages in `ActionMailer::Base.deliveries` and sends nothing external.
- Alternative: render exceptions and keep CSRF on, to be closer to production. Rejected because the rules require determinism and fail-fast behavior.

**6. CI-conditional eager loading in test (RULE-080).**
Eager loading is enabled only when `CI` is non-blank. Local runs stay fast, and CI catches load-time errors across the whole codebase.
- Alternative: always eager load. Rejected because it slows local test runs, and the contract makes it conditional.

**7. Test static files get a 1-hour public cache lifetime (RULE-004).**
The test profile serves static files with `Cache-Control: public, max-age=3600`.

**8. Deprecation handling differs by environment (RULE-075, RULE-081).**
Development logs deprecations. Test prints them to stderr. Neither raises, because the disallowed list is empty in both. This is recorded as-is. The spec records only the observable outcome: deprecations are reported and not raised.

**9. Mailer errors in development are ignored (RULE-075).**
Delivery failures raise no error, so mail problems do not interrupt development.

## Risks / Trade-offs

- [Boot-time-only marker check means toggling caching needs a restart] → Document this in the spec scenario. Do not add runtime detection.
- [Skipped CSRF and non-rendered exceptions in test can hide production-only failures] → Rely on non-test environments for those checks. Keep the test profile strictly separate.
- [Eager loading only in CI means load-time errors may surface only in CI] → Accepted trade-off, as the contract requires it.
- [Ignored mail errors in development can hide broken mail configuration] → Accepted for developer convenience.
- [Empty disallowed-deprecation lists make the raise setting inert, so deprecations never fail a build] → Recorded as behavior. See Open Questions.

## Rule Details

- RULE-004 → Test static file serving with 1-hour cache header → config/environments/test.rb:20-23
- RULE-018 → Development fails loudly on pending migrations → config/environments/development.rb:51-51
- RULE-041 → Development reloads code and does not eager load → config/environments/development.rb:9-12
- RULE-062 → Test environment raises exceptions and disables CSRF and caching → config/environments/test.rb:26-34
- RULE-063 → Test emails are captured and not delivered → config/environments/test.rb:44-44
- RULE-073 → Development shows full errors and server timing → config/environments/development.rb:15-18
- RULE-074 → Development caching is toggled by a marker file → config/environments/development.rb:22-31
- RULE-075 → Development mailer errors ignored; deprecations logged but disallowed list empty → config/environments/development.rb:37-48
- RULE-080 → Test eager loading only in CI → config/environments/test.rb:17-17
- RULE-081 → Test deprecations go to stderr → config/environments/test.rb:47-53

## Open Questions

All ten rules are High confidence. The items below are suspected defects or ambiguities that need a human decision. They do not change the specs as written.

- Suspected defect (RULE-075, development.rb:37-48): `disallowed_deprecation` is `:raise` but `disallowed_deprecation_warnings` is empty, so nothing is ever raised. SME: is the empty list intentional, or should specific deprecations be disallowed?
- Suspected defect (RULE-081, test.rb:47-53): the same inert `:raise` setting with an empty disallowed list. SME: should the test environment fail on certain deprecations?
- RULE-074: the marker file is checked only at boot, so creating or removing it needs a restart. SME: is that acceptable, or is runtime toggling expected in the rebuild?
- RULE-080: "non-blank" is taken to mean any non-empty `CI` value, including `false` or `0`. SME: is that the intended CI detection?
- RULE-004: the legacy file may also gate static file serving on a separate setting. SME: should the 1-hour cache header apply only when static serving is enabled in test?
