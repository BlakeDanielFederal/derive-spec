# Proposal

## Why

The rebuilt system needs an explicit, testable contract for the shared infrastructure defaults the legacy application relies on: how the application server listens, runs and scales, and how outgoing email is addressed and laid out. These defaults are currently implicit in configuration, so a rebuild could silently change them. Capturing them now preserves legacy behavior and exposes questionable defaults for review.

## What Changes

- Define the application server's startup defaults: port 3000, development environment and a standard process-id file location when none are configured (RULE-083).
- Define the server's concurrency limits: a maximum of 5 threads, with the minimum defaulting to the maximum when not configured (RULE-084).
- Define the unresponsive-worker timeout in development: a worker is terminated after 3600 seconds (RULE-082). Other environments use the server's own default.
- Define the default sender address for outgoing email, the placeholder from@example.com, which individual mailers or messages may override (RULE-070).
- Define the shared email layout that wraps the body of every email built from the common mailer base (RULE-071).
- No behavior is altered; this change records existing defaults. Suspected defects (the placeholder sender, the silent fallback to development when no environment is set) and open questions are recorded in design.md, not as requirements.

## Capabilities

### New Capabilities
- `platform/server-and-mailer`: Application server startup, concurrency and timeout defaults (RULE-082, RULE-083, RULE-084), and shared outgoing-email defaults for sender address and layout (RULE-070, RULE-071).

### Modified Capabilities

None.

## Impact

- **Affected specs**: adds one new spec, `platform/server-and-mailer`, with a delta spec for the five rules above.
- **Affected legacy sources**: server configuration (`config/puma.rb:7-9, 14, 18-25`) and the shared mailer base (`app/mailers/application_mailer.rb:2-3`).
- **APIs and dependencies**: no external API or dependency changes.
- **Out of scope**: deployment and hosting plumbing, infrastructure provisioning, the content and design of individual emails, mailer actions and delivery transport, and any UI chrome. Validation or range-checking of configured values is also out of scope, since the legacy system does none.
- **Open questions for SMEs**: whether the application sends any email at all, and whether from@example.com is meant to be replaced before release (see RULE-070).
