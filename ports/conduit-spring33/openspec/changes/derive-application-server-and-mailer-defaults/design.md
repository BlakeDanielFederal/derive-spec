# Design

## Context

The legacy Rails application keeps its shared infrastructure defaults in two places: the Puma server configuration (`config/puma.rb`) and the mailer base class (`app/mailers/application_mailer.rb`). Both are small and declarative. Motivation is in proposal.md (Why); this design only records how the contract is shaped.

Constraints that shape the approach:

- Puma defaults come from environment variables (`PORT`, `RAILS_ENV`, `PIDFILE`, `RAILS_MAX_THREADS`, `RAILS_MIN_THREADS`) with literal fallbacks. The behavior is therefore conditional on what is configured, not fixed.
- The 3600-second worker timeout applies only when the environment is development (or unset, which resolves to development). Other environments use Puma's own default.
- The mailer base declares a default sender and a layout. The file defines no mailer actions, so these defaults only matter for mailers that inherit from it.
- The legacy system performs no validation of configured values. ENV values are strings and are used as given.

## Goals / Non-Goals

**Goals:**
- Express each default as an observable, testable behavior: given a configuration state, when the server starts or an email is built, then a specific value results.
- Keep fallback behavior (what happens when a variable is unset) distinct from override behavior (what happens when it is set), so a rebuild can reproduce both.
- Keep suspected defects out of the requirements and record them for review.

**Non-Goals:**
- Adding validation or range-checking of PORT, thread counts, or other configured values.
- Correcting the placeholder sender or the silent development fallback. This change records existing behavior only.
- Specifying mailer actions, email content, delivery transport, or deployment and hosting plumbing.
- Specifying Puma's own default timeout for non-development environments. That belongs to the server, not to this application.

## Decisions

**D1: Capture defaults as behavior contracts, not as configuration syntax.**
The rules force this because the requirements must survive a rebuild that may not use Puma or Rails. Specs state the resulting values (port 3000, 5 threads, `from@example.com`) and the conditions under which they apply. Alternative: quote the configuration lines. Rejected because it ties the contract to the legacy implementation.

**D2: Preserve the placeholder sender as the specified default (RULE-070).**
This change is a faithful record, so the spec states `from@example.com` as the legacy default and notes that it can be overridden per mailer or per message. Alternative: specify a real sender. Rejected because no source supports a real address, and inventing one would change behavior. The doubt is routed to Open Questions.

**D3: Preserve the development fallback for an unset environment (RULE-083).**
The legacy server runs as development when `RAILS_ENV` is unset, and the worker timeout in RULE-082 is keyed off that same resolved environment. The two are specified together so the timeout is stated against the resolved environment. Alternative: require an explicit environment. Rejected because it changes existing behavior.

**D4: Minimum threads default to the maximum (RULE-084).**
The minimum is specified as derived from the resolved maximum, not as an independent constant. This keeps the pool a fixed size unless the minimum is explicitly set. Alternative: a separate fixed minimum. Rejected because it does not match the legacy relationship.

**D5: Group server and mailer defaults in one capability.**
Both are shared infrastructure defaults with no cross-dependencies, and each rule is small. One capability avoids fragmentation. Alternative: separate server and mailer capabilities. Rejected as unnecessary for five rules.

## Risks / Trade-offs

- [Placeholder sender would ship to real recipients] → Recorded as an open question. The spec records the default as-is and does not endorse it.
- [Unset `RAILS_ENV` silently runs a production deployment as development, including the 3600-second timeout] → Recorded as an open question. Deployments should set the variable explicitly.
- [Non-numeric or out-of-range thread values are used unchecked] → Not validated, matching legacy. A rebuild that adds validation would be a behavior change needing its own change.
- [A 3600-second timeout may hide hung workers in development] → Limited to development. Other environments use the server default.
- [Mailer defaults may be dead code if no mailer exists] → The spec states the contract for inheriting mailers only. Whether any mail is sent is an open question.

## Rule Details

- RULE-070 → Default sender address for outgoing email → app/mailers/application_mailer.rb:2-2
- RULE-071 → Shared mailer layout → app/mailers/application_mailer.rb:3-3
- RULE-082 → Development worker timeout → config/puma.rb:14-14
- RULE-083 → Listening port, environment and pidfile defaults → config/puma.rb:18-25
- RULE-084 → Server concurrency limits → config/puma.rb:7-9

## Open Questions

- RULE-070 (confidence: Medium): Suspected defect: the sender is the unmodified Rails scaffold placeholder `from@example.com`, a non-existent address, and the file defines no mailer actions, so it may never be used. SME question: Does the application send any email? If so, what sender address should be used? Is `from@example.com` meant to be replaced before release?
- RULE-083 (High confidence, suspected risk): A missing `RAILS_ENV` silently runs the server as development, which is risky in production deployments. SME question: Is this fallback intended, or should a missing environment be treated as a configuration error in the rebuild?
- RULE-084 (High confidence, suspected gap): `RAILS_MAX_THREADS` and `RAILS_MIN_THREADS` are strings that are not validated or range-checked. SME question: Should the rebuild reject invalid values, or keep the legacy unchecked behavior?
