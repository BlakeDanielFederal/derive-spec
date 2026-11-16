# Tasks

Open Questions in design.md (inert disallowed-deprecation lists, boot-only marker check, CI non-blank meaning, static-serving gate for RULE-004) are not resolved here. These tasks build the behavior exactly as the specs state it. If a decision changes a spec, update the affected group before implementing it.

Parity harness command used in every group: `python .derive-spec/parity/harness.py openspec/changes/derive-development-and-test-environment-configuration`

## 1. Development reloads code and does not eager load (RULE-041)

- [x] 1.1 Write tests for the RULE-041 rows in `tests/test-plan.md` (code change is reloaded without restart; code is not eagerly loaded at boot). Run them and verify they fail (red).
- [x] 1.2 Configure the development profile to reload code on change and not eager load at boot. Verify the code-change and boot scenarios pass.
- [x] 1.3 Re-run the RULE-041 tests, record each row `green` in `tests/test-plan.md` with the exact passing command, run the parity harness, and verify it reports no RULE-041 mismatch.

## 2. Development shows full errors and server timing (RULE-073)

- [x] 2.1 Write tests for the RULE-073 rows (Server-Timing header on handled requests; detailed error page on a failing request). Run them and verify they fail (red).
- [x] 2.2 Enable detailed error pages and Server-Timing headers in the development profile. Verify both scenarios pass.
- [x] 2.3 Re-run the RULE-073 tests, record each row `green` with the exact passing command, run the parity harness, and verify it reports no RULE-073 mismatch.

## 3. Development fails loudly on pending migrations (RULE-018)

- [x] 3.1 Write tests for the RULE-018 rows (page load with unapplied migrations is rejected with an error; page load after migrations are run is served). Run them and verify they fail (red).
- [x] 3.2 Configure development to raise a migration error on page load while migrations are pending. Verify the pending-migration test passes and the migrated-state test still serves the page.
- [x] 3.3 Re-run the RULE-018 tests, record each row `green` with the exact passing command, run the parity harness, and verify it reports no RULE-018 mismatch.

## 4. Development caching is toggled by a marker file (RULE-074)

- [x] 4.1 Write tests for the RULE-074 rows (marker present at boot gives a memory store and `Cache-Control: public, max-age=172800`; marker created after boot changes nothing until the next boot; marker absent means caching is off). Run them and verify they fail (red).
- [x] 4.2 Implement the boot-time marker check `tmp/caching-dev.txt` in the development profile, with a memory cache store and a 172800 s static file cache header when present. Verify all three scenarios pass.
- [x] 4.3 Re-run the RULE-074 tests, record each row `green` with the exact passing command, run the parity harness, and verify it reports no RULE-074 mismatch.

## 5. Development ignores mail errors and logs deprecations (RULE-075)

- [x] 5.1 Write tests for the RULE-075 rows (failed mail delivery raises no error; a deprecation is logged and not raised). Run them and verify they fail (red).
- [x] 5.2 Configure development to ignore mail delivery errors and log deprecations, with an empty disallowed-deprecation list. Verify both scenarios pass.
- [x] 5.3 Re-run the RULE-075 tests, record each row `green` with the exact passing command, run the parity harness, and verify it reports no RULE-075 mismatch.

## 6. Test environment raises exceptions and disables CSRF and caching (RULE-062)

- [x] 6.1 Write tests for the RULE-062 rows (exception is raised rather than rendered; request without a forgery token is not rejected; null store retains nothing). Run them and verify they fail (red).
- [x] 6.2 Configure the test profile to raise exceptions, skip forgery protection, disable caching and use the null cache store. Verify all three scenarios pass.
- [x] 6.3 Re-run the RULE-062 tests, record each row `green` with the exact passing command, run the parity harness, and verify it reports no RULE-062 mismatch.

## 7. Test emails are captured and not delivered (RULE-063)

- [x] 7.1 Write a test for the RULE-063 row (a sent mail appears in `ActionMailer::Base.deliveries` and is not delivered externally). Run it and verify it fails (red).
- [x] 7.2 Configure the test profile to use the in-memory test delivery method. Verify the deliveries test passes.
- [x] 7.3 Re-run the RULE-063 test, record the row `green` with the exact passing command, run the parity harness, and verify it reports no RULE-063 mismatch.

## 8. Test static file serving has a 1-hour cache header (RULE-004)

- [x] 8.1 Write a test for the RULE-004 row (a static file request returns `Cache-Control: public, max-age=3600`). Run it and verify it fails (red).
- [x] 8.2 Configure the test profile to serve static files with a 3600 s public cache header. Verify the header test passes.
- [x] 8.3 Re-run the RULE-004 test, record the row `green` with the exact passing command, run the parity harness, and verify it reports no RULE-004 mismatch.

## 9. Test eager loading only in CI (RULE-080)

- [x] 9.1 Write tests for the RULE-080 rows (CI non-blank enables eager loading; CI unset or blank does not). Run them and verify they fail (red).
- [x] 9.2 Make eager loading in the test profile depend on a non-blank `CI` value, read at boot. Verify both scenarios pass.
- [x] 9.3 Re-run the RULE-080 tests, record each row `green` with the exact passing command, run the parity harness, and verify it reports no RULE-080 mismatch.

## 10. Test deprecations go to stderr (RULE-081)

- [x] 10.1 Write a test for the RULE-081 row (a deprecation is printed to stderr and not raised). Run it and verify it fails (red).
- [x] 10.2 Configure the test profile to send deprecations to stderr, with an empty disallowed-deprecation list. Verify the test passes.
- [x] 10.3 Re-run the RULE-081 test, record the row `green` with the exact passing command, run the parity harness, and verify it reports no RULE-081 mismatch.

## Workflow follow-up

- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
