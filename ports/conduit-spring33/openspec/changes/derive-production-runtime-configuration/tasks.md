# Tasks

Each group follows the same order: write the tests from the matching `tests/test-plan.md` rows and see them fail (red), implement, then re-run, record each row `green` with the exact passing command, and run the parity harness (`python .derive-spec/parity/harness.py openspec/changes/derive-production-runtime-configuration`).

Open questions in design.md (local-disk suitability, scope wording of RULE-060, error page presence, nested-parameter filtering, rake behavior) do not change what is built here. Each is covered by a verification case in the relevant group. Operators should settle the storage question before relying on RULE-060 across multiple instances.

## 1. Production loads all code once at boot (RULE-035)

- [x] 1.1 Write tests for the scenarios "Code is loaded at boot", "Code change requires restart" and "Rake tasks ignore up-front loading" from the RULE-035 rows of the test plan. Run them and verify they fail (red).
- [x] 1.2 Configure production to eager load all code and cache classes, with no reloading. Verify that the "Code is loaded at boot" and "Code change requires restart" tests pass.
- [x] 1.3 Confirm in the rebuilt task runner that eager loading is not applied to rake tasks, and verify with the "Rake tasks ignore up-front loading" test.
- [x] 1.4 Record the RULE-035 rows `green` with the exact passing command, document in the operator notes that every code change needs a restart, and run the parity harness, which must report no RULE-035 mismatch.

## 2. Production shows only a generic error response (RULE-058)

- [x] 2.1 Write a request-level test that raises an error in production and asserts the generic error response with no debug report. Run it and verify it fails (red).
- [x] 2.2 Disable detailed error reports for all requests in production, and verify that the test passes.
- [x] 2.3 Add a check that the generic error page exists and is served, which closes the design open question on RULE-058. Verify it by requesting a failing route and inspecting the body.
- [x] 2.4 Record the RULE-058 rows `green` with the exact passing command and run the parity harness.

## 3. Static file serving is opt-in via environment variable (RULE-059)

- [x] 3.1 Write tests for the scenarios "Variable set to a value", "Variable blank or whitespace" and "Variable unset". Cover the values `1`, empty, `"   "` and unset. Run them and verify they fail (red).
- [x] 3.2 Enable static file serving only when RAILS_SERVE_STATIC_FILES is non-blank, treating blank or whitespace-only as unset. Verify that all three scenario tests pass.
- [x] 3.3 Document the non-blank rule for operators, and verify that the documented example command enables static serving as written.
- [x] 3.4 Record the RULE-059 rows `green` with the exact passing command and run the parity harness.

## 4. Uploaded files are stored on local disk (RULE-060)

- [x] 4.1 Write a test that uploads a file in production and asserts that it is saved through the local disk storage service. Run it and verify it fails (red).
- [x] 4.2 Select the local disk storage service for production uploads, and verify that the test passes and the stored file exists on disk.
- [x] 4.3 Document the multi-instance and redeploy risk for local-disk uploads, including the need for a persistent volume. Verify the note appears in the operator docs.
- [x] 4.4 Record the RULE-060 rows `green` with the exact passing command and run the parity harness.

## 5. Production schema file is not regenerated after migrations (RULE-061)

- [x] 5.1 Write a test that runs a migration in production mode and asserts the schema file is unchanged. Run it and verify it fails (red).
- [x] 5.2 Turn off the schema dump after migrations in production, and verify that the test passes with the schema file's checksum unchanged.
- [x] 5.3 Record the RULE-061 rows `green` with the exact passing command and run the parity harness.

## 6. Sensitive request parameters are masked in logs (RULE-064)

- [x] 6.1 Write tests for the scenarios "Password parameter", "Partial name match" and "Non-sensitive parameter". Cover every fragment (passw, secret, token, _key, crypt, salt, certificate, otp, ssn). Add cases for a nested parameter and for filters already configured elsewhere being kept. Run them and verify they fail (red).
- [x] 6.2 Add the fragments to the parameter filter list, appending to existing filters and matching by substring on the name. Verify that the logged values show [FILTERED] for sensitive names and are unchanged for others.
- [x] 6.3 Verify with the nested-parameter test that nested values are masked in the rebuilt logging layer, which closes that design open question.
- [x] 6.4 Record the RULE-064 rows `green` with the exact passing command and run the parity harness.

## 7. Production log level and request tagging (RULE-076)

- [x] 7.1 Write tests for the scenarios "Debug message suppressed" and "Info message tagged". Run them and verify they fail (red).
- [x] 7.2 Set the production log level to info and tag log lines with the request identifier. Verify that a debug message is absent and that an info line during a request carries the request id tag.
- [x] 7.3 Record the RULE-076 rows `green` with the exact passing command and run the parity harness.

## 8. Locale fallback and no mailer fragment caching (RULE-077)

- [x] 8.1 Write tests for the scenarios "Missing translation" and "Mailer renders". Run them and verify they fail (red).
- [x] 8.2 Enable fallback to the default locale and disable mailer fragment caching in production. Verify that a missing key returns the default-locale text and that mailer rendering performs no fragment caching.
- [x] 8.3 Record the RULE-077 rows `green` with the exact passing command and run the parity harness.

## 9. Deprecation reports suppressed and standard log formatter (RULE-078)

- [x] 9.1 Write tests for the scenarios "Deprecated API used" and "Log line written". Run them and verify they fail (red).
- [x] 9.2 Disable deprecation reporting and use the standard full log formatter in production. Verify that using a deprecated API emits no report and that a written log line matches the standard formatter's format.
- [x] 9.3 Record the RULE-078 rows `green` with the exact passing command and run the parity harness.

## 10. Production logs to standard output when requested (RULE-079)

- [x] 10.1 Write tests for the scenarios "Stdout logging enabled" and "Stdout logging not enabled". Cover non-blank, blank and unset values of RAILS_LOG_TO_STDOUT. Run them and verify they fail (red).
- [x] 10.2 When RAILS_LOG_TO_STDOUT is non-blank, send logs to standard output with the default formatter and tagged logging. Otherwise use the default file logger. Verify by capturing the process stdout in the enabled case and by confirming that the log file receives lines in the unset case.
- [x] 10.3 Document the non-blank rule for the toggle, and verify that the documented example command produces stdout logs.
- [x] 10.4 Record the RULE-079 rows `green` with the exact passing command and run the parity harness.

## 11. Integration check

- [x] 11.1 Boot the whole application in production mode with both environment toggles set, then run the full production-config test suite and the parity harness. Verify that every RULE row is `green` and the harness reports no mismatches.
