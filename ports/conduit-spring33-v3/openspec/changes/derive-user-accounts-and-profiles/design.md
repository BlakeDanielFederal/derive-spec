# Design

## Context

This design covers the `identity/user-accounts` capability. Motivation and scope are in proposal.md (see Why and What Changes). The legacy behavior comes from two places: the users controller (`app/controllers/users_controller.rb:2-24`) and the user model (`app/models/user.rb:22-39`). The rebuilt system must reproduce the observable contracts of these rules. It must not copy the legacy structure.

Constraints that shape the approach:

- Sign-up is the only unauthenticated user endpoint. The current-user view and profile update need a valid token. Token issuance and verification belong to the separate authentication capability, so this design only assumes an authenticated current user is available to the handlers.
- Profile update has no user identifier. The target is always the authenticated user.
- Serialization of a user is defined on the user model itself, so it applies everywhere a user is output as JSON, not only in the account endpoints.
- Deletion of a user's content is defined as a model-level association cascade. The legacy files read contain no endpoint that triggers it.

## Goals / Non-Goals

**Goals:**

- Preserve the externally visible contracts of RULE-016, RULE-020, RULE-038, RULE-039 and RULE-043 so the specs can be verified against the rebuilt system.
- Keep the public user representation defined in one place, so no endpoint can expose extra fields.
- Keep the content cascade a property of the user record's lifecycle, independent of how deletion is triggered.

**Non-Goals:**

- Deciding how users are retired, or adding a delete-user endpoint. This is unresolved (see Open Questions).
- Fixing or normalizing suspected defects, such as the password requirement on update or the inconsistent error body. The design preserves legacy behavior until an SME decides.
- Login, token issuance, token verification, password hashing and storage, and the follow and profile features. These are covered elsewhere.

## Decisions

**1. One serialization definition for the public user shape (RULE-039, RULE-043, RULE-038).**
A single user-level serializer outputs only email, username, bio and image. Sign-up, current-user and update all reuse it.
- Why: RULE-039 applies wherever a user is serialized. A shared definition makes it impossible for one endpoint to leak another field, such as the password digest.
- Alternative: per-endpoint response builders. Rejected because they could drift apart and expose different fields.

**2. Sign-up returns 201 with the user and a location, and no token (RULE-038).**
The response uses the user root key and public fields only. Failure returns 422 with an `errors` payload. A missing user payload is a 400 bad request. Permitted input is username, email, password, image and bio.
- Why: the rule specifies this. The client logs in separately, as in the legacy behavior. Adding a token would change the contract before the SME has confirmed the priority.
- Alternative: issue a token at sign-up. Rejected for now because it exceeds the cited behavior. It can be revisited after the open question is answered.

**3. Profile update targets only the authenticated user (RULE-016).**
The handler takes the target from the authenticated identity and accepts no id parameter. Success returns 200 with the updated user. Failure returns 422 with the validation errors.
- Why: this removes any chance of one user editing another's account.
- Alternative: a `PUT /users/:id` route with an ownership check. Rejected because it adds an authorization surface and departs from the rule.

**4. Preserve the legacy update validation and error shape as-is, and flag them (RULE-016).**
The legacy update runs the same validations as create, including password presence. Its error body also lacks the `errors` wrapper that sign-up uses. The design keeps both behaviors and records them as open questions instead of deciding.
- Why: both are suspected defects. Neither is confirmed intent, and changing them would alter the contract.
- Alternative: relax the password requirement and unify the error shape now. Rejected as a guess about product intent.

**5. Content cascade lives on the user record (RULE-020).**
Destroying a user destroys their articles and comments. Follower join rows are removed by the many-to-many association. Cascade runs inside the destroy operation.
- Why: the rule is stated at the model level. Placing it there keeps it correct for any future trigger, whether an admin tool, a job or an endpoint.
- Alternative: database-level foreign-key cascade. Not chosen because the legacy behavior is application-level, and it would bypass any destroy callbacks on articles and comments.

## Risks / Trade-offs

- [Requiring a password on every update may block simple profile edits such as a bio change] → Preserve the behavior and ask the SME. Isolate the validation so it can be relaxed without touching the other rules.
- [Update errors lack the `errors` wrapper, so clients need two parsing paths] → Document the difference in the spec scenarios and resolve it once the SME confirms intent.
- [No token at sign-up forces an extra login round trip] → Accepted as legacy behavior. It is recorded as an open question.
- [The cascade is unreachable if no delete path exists, so it cannot be verified end to end] → Verify at the record level and confirm the retirement process with the SME.
- [Destroying a user with many articles and comments may be slow or large in one transaction] → Run the cascade transactionally. Revisit batching only if a trigger is introduced.
- [Registration is open and unauthenticated, so it is open to abuse] → Out of scope for this capability. Rate limiting and similar controls belong to infrastructure.

## Rule Details

- RULE-016 → Update own profile → app/controllers/users_controller.rb:18-24
- RULE-020 → Cascade deletion of user content → app/models/user.rb:22-23
- RULE-038 → Unauthenticated sign-up → app/controllers/users_controller.rb:2-16
- RULE-039 → Public user serialization → app/models/user.rb:37-39
- RULE-043 → Current user view → app/controllers/users_controller.rb:4-6

## Open Questions

- RULE-016 (Medium confidence): Is it intended that a password must be sent on every update? Suspected defect: the legacy validation requires password presence on every save.
- RULE-016 (suspected defect): The update error body has no `errors` wrapper, unlike sign-up. Is the inconsistency intended, or should the shape be unified?
- RULE-020 (Medium confidence): How are users retired? No delete-user endpoint exists in the files read, so it is unknown what triggers the cascade.
- RULE-038 (Medium confidence): Confirm the priority of open registration. The panel demoted it from P0 because registration is a product and onboarding choice, not a compliance or financial control.
- RULE-038 (suspected defect): No token is returned at sign-up, so the client must log in separately. Is this intended?
