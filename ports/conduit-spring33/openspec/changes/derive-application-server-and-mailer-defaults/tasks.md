# Tasks

The open questions in design.md (placeholder sender, unset environment fallback, unvalidated thread values) do not change what is built. The design's non-goals say this change records existing behavior only. The tasks below therefore keep the legacy defaults and add no validation.

## 1. Default sender address for outgoing email (RULE-070)

- [x] 1.1 Write tests for the RULE-070 scenarios "Mailer without its own sender" and "Sender overridden", using the rows in tests/test-plan.md. Run them and verify they fail (red) because no default sender exists yet.
- [x] 1.2 Implement the common mailer base so a mailer that sets no from address sends From: from@example.com, and a mailer or an individual mail call can override it. Verify that the "Mailer without its own sender" and "Sender overridden" tests no longer fail.
- [x] 1.3 Re-run the RULE-070 tests and record each test-plan row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-application-server-and-mailer-defaults` and verify it reports no RULE-070 mismatch.

## 2. Shared mailer layout (RULE-071)

- [x] 2.1 Write a test for the RULE-071 scenario "Email body rendered with shared layout", using the rows in tests/test-plan.md. The test renders the body of an email from a mailer inheriting the common base and asserts the content is wrapped by the "mailer" layout. Run it and verify it fails (red).
- [x] 2.2 Implement the "mailer" layout and set it as the layout of the common mailer base. Verify that the rendered body of an inheriting mailer is wrapped by it.
- [x] 2.3 Re-run the RULE-071 test and record each test-plan row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-application-server-and-mailer-defaults` and verify it reports no RULE-071 mismatch.

## 3. Development worker timeout (RULE-082)

- [x] 3.1 Write tests for the RULE-082 scenarios "Unresponsive worker in development", "Unresponsive worker with no environment set" and "Other environment", using the rows in tests/test-plan.md. The tests evaluate the resolved server configuration for each environment state. Run them and verify they fail (red).
- [x] 3.2 Implement the worker timeout of 3600 seconds only when the resolved environment is development, including when no environment is set. Leave the server's own default timeout in force for every other environment. Verify that the development and unset-environment tests see 3600 and that the other-environment test sees no timeout override.
- [x] 3.3 Re-run the RULE-082 tests and record each test-plan row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-application-server-and-mailer-defaults` and verify it reports no RULE-082 mismatch.

## 4. Listening port, environment and pidfile defaults (RULE-083)

- [x] 4.1 Write tests for the RULE-083 scenarios "No configuration supplied" and "Explicit configuration supplied", using the rows in tests/test-plan.md. Cover PORT, RAILS_ENV and PIDFILE unset and set. Run them and verify they fail (red).
- [x] 4.2 Implement the defaults: port 3000, environment development and pidfile tmp/pids/server.pid. A configured PORT, RAILS_ENV or PIDFILE replaces the matching default. Verify that the unset case yields all three defaults and that each set variable overrides only its own default.
- [x] 4.3 Re-run the RULE-083 tests and record each test-plan row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-application-server-and-mailer-defaults` and verify it reports no RULE-083 mismatch.

## 5. Server concurrency limits (RULE-084)

- [x] 5.1 Write tests for the RULE-084 scenarios "No thread configuration" and "Only maximum configured", using the rows in tests/test-plan.md. Run them and verify they fail (red).
- [x] 5.2 Implement the maximum thread count as RAILS_MAX_THREADS, defaulting to 5. Implement the minimum as RAILS_MIN_THREADS, defaulting to the resolved maximum. Add no validation of the values. Verify that unset gives 5 and 5, and that a configured maximum with the minimum unset gives a minimum equal to that maximum.
- [x] 5.3 Re-run the RULE-084 tests and record each test-plan row `green` with the exact command that passed. Run `python .derive-spec/parity/harness.py openspec/changes/derive-application-server-and-mailer-defaults` and verify it reports no RULE-084 mismatch.
