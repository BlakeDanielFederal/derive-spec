# Design

## Context

See proposal.md (Why, What Changes) for motivation and scope. This design covers the `social/following` capability: follow and unfollow on the user model, the profile endpoints, and the feed read.

Current legacy state that constrains the approach:

- Follow and unfollow are model-level operations on the user (`app/models/user.rb:29-35`). Both are idempotent. Follow adds the target only if absent. Unfollow removes the link and does not fail if it is missing.
- The follow relationship has no uniqueness guarantee in storage: no unique index on the pair, and both columns are nullable. Idempotence is enforced only by an application-level check (RULE-021).
- The profile controller (`app/controllers/profiles_controller.rb:2-19`) resolves the target user from the URL username for every action. The `show` action skips authentication, so it has no current user and always reports following=false. `follow` and `unfollow` are authenticated and report the real state after the change.
- The feed (`app/controllers/articles_controller.rb:15-19`) selects articles whose author is in the current user's `followers` association, newest first, unpaginated. It is unconfirmed whether that association holds followed users or followers.

Out of scope per the proposal: authentication and tokens, article storage, schema and indexing, routing, serialization format and UI.

## Goals / Non-Goals

**Goals:**
- Specify the social-graph behavior as observable contracts that the rebuild can implement and test.
- Keep confirmed behavior (idempotent follow and unfollow, profile fields, post-change following state) separate from suspected defects, so the rebuild does not copy defects by accident.
- Make clear which behaviors are intentional contracts and which are provisional pending business answers.

**Non-Goals:**
- Deciding the open business questions (self-follow, profile follow status with a token, unknown-username handling, feed direction). They are recorded under Open Questions.
- Designing the storage schema or the authentication mechanism.
- Adding pagination or any feed behavior the legacy system lacks.

## Decisions

1. **Specify follow and unfollow as idempotent state-setting operations (RULE-021, RULE-022).**
   The legacy code is idempotent in both directions, and callers receive the resulting state rather than an error. The rebuild must keep this so that retries are safe.
   Alternative: return a conflict or not-found error on repeats. This was rejected because it would change observable behavior with no evidence the business wants it.

2. **Treat the lack of a uniqueness guarantee as a defect to record, not a contract (RULE-021).**
   The idempotence requirement is about the observable outcome: at most one effective link per pair. The legacy mechanism, a check without a storage constraint, can produce duplicate rows under concurrent requests. The specs state the outcome only. How the rebuild enforces it is left to implementation, subject to the open question below.
   Alternative: copy the legacy check-then-insert exactly. This was rejected because it reproduces a known race.

3. **Record self-follow as currently permitted, but flagged (RULE-021).**
   The legacy code has no guard. Confidence is Medium and the SME has not answered. The spec describes only what is verified and carries the question in Open Questions, so blocking self-follow stays a business decision.
   Alternative: block it now. This was rejected because it would be a guess that changes behavior.

4. **Keep profile `show` reporting following=false as the documented legacy behavior (RULE-037).**
   The cause is structural: the endpoint does not identify the caller. The spec records the observed behavior and marks it provisional. `follow` and `unfollow` return the actual state after the change.
   Alternative: compute the real status when a token is present. This was rejected for now because it is a behavior change that needs a business answer.

5. **Do not specify unknown-username handling as intended behavior (RULE-037).**
   The legacy result is a server error caused by a nil user. It is not a deliberate contract, so it is recorded as a suspected defect and not as a requirement.

6. **Isolate the feed direction as unresolved (RULE-031).**
   The legacy code filters by `followers`, which by name suggests people who follow the user. Confidence is Low. The specs must not assert either direction as intended until the meaning of the association is confirmed. The task breakdown can proceed on the rest of the capability because the feed is a separate read.
   Alternative: assume the feed should use followed users (the usual meaning of a feed). This was rejected because the legacy association could be named inversely, and guessing would either copy or silently fix the behavior.

7. **Keep the feed unpaginated and ordered newest first (RULE-031).**
   Both are observed behavior with no contrary evidence. Pagination is a non-goal.

## Risks / Trade-offs

- [Duplicate follow rows under concurrent requests] → Specify at-most-one-link outcome; the rebuild enforces it in storage (unique pair, non-null columns) once the business confirms. Legacy data may already contain duplicates.
- [Self-follow permitted] → Left open; a self-follow guard would change behavior and may affect feed contents.
- [Profile show misreports following for authenticated followers] → Documented as provisional; clients that rely on it may display wrong state. Changing it needs a business decision.
- [Unknown username causes a server error on show, and likely on follow] → Recorded as a suspected defect; the rebuild should not reproduce a 500, but the intended status code is unconfirmed.
- [Feed may show the wrong population] → The feed spec is Low confidence; shipping it as written could expose articles from followers instead of followed users. It should be confirmed before the feed requirement is treated as final.
- [Trade-off: recording uncertain behavior rather than fixing it] → Keeps traceability to the legacy source at the cost of leaving some requirements provisional.

## Rule Details

- RULE-021 → Follow a user → app/models/user.rb:29-31
- RULE-022 → Unfollow a user → app/models/user.rb:33-35
- RULE-037 → Profile lookup and follow endpoints → app/controllers/profiles_controller.rb:2-19
- RULE-031 → Feed of followed users' articles → app/controllers/articles_controller.rb:15-19

## Open Questions

- RULE-021 (Medium confidence): Should self-follow be blocked? The legacy code has no guard (suspected defect).
- RULE-021 (suspected defect): A race can create duplicate follow rows because there is no unique index on the pair and both columns are nullable. Should the rebuild enforce uniqueness, and should existing duplicates be cleaned up?
- RULE-037 (Medium confidence): Should `show` report the real following status when a valid token is supplied? Today it always returns false.
- RULE-037 (suspected defect): If the username does not exist, the user lookup returns nil. `show` raises NoMethodError (500) rather than returning 404, and `follow` would probably fail when adding nil. Should an unknown username return not-found? The legacy analysis also notes that the order of the lookup relative to the authentication check depends on callback declaration order, which was not fully established.
- RULE-031 (Low confidence, suspected defect): The feed uses `followers`, not followed users, so it may show articles from people who follow the user instead of those the user follows. Does the `followers` association hold the users the current user follows, or the users who follow them?
