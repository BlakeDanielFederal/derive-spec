# Design

## Context

See proposal.md - Why for motivation. The legacy system is a Rails application. Account lifecycle behavior is split across two places: the users controller handles registration and self-update (`app/controllers/users_controller.rb:8-24`), and the User model handles the deletion cascade and public serialization (`app/models/user.rb:22-23, 37-39`). Field-level validation (uniqueness, format) lives in the model and is out of scope here. Authentication, session and token handling are also out of scope; this design assumes an authenticated current user is supplied to the self-update operation.

Constraints that shape the approach:
- The specs are behavior contracts. Observed behavior that looks like a defect (see Open Questions) is not promoted to a requirement.
- Registration and self-update both reject invalid input with a 422 response carrying error details, so the rebuilt system needs one consistent validation-failure path.
- The public representation is privacy-relevant and must hold for every response that includes a user, not only for one endpoint.

## Goals / Non-Goals

**Goals:**
- Reproduce the registration, self-update, deletion cascade and safe public representation behaviors faithfully (RULE-008, RULE-029, RULE-033, RULE-056).
- Make the public representation a single, central definition so that no endpoint can expose additional account fields by accident.
- Keep the validation-failure response (422 with errors) uniform across registration and self-update.

**Non-Goals:**
- Changing legacy behavior for the open items below. Those are recorded for a human decision, not fixed here.
- Designing authentication, authorization of other resources, profile viewing or following, or the response envelope.
- Defining the uniqueness and format rules for account fields.

## Decisions

**D1. Registration accepts only a fixed allow-list of inputs (RULE-008).** Only username, email, password, image and bio are accepted. The legacy code permits exactly these, so any other submitted attribute is ignored rather than stored. Alternative: accept all attributes and filter later; rejected because it risks mass-assignment of account attributes the contract does not allow.

**D2. Validation is owned by the account data rules, and the operation only reports the outcome (RULE-008, RULE-029).** When validation fails, the operation returns 422 with the errors and persists nothing. Alternative: duplicate field checks in the request handler; rejected because it would split the validation rules across two places and the field rules are explicitly out of scope for this capability.

**D3. Self-update acts only on the authenticated user (RULE-029).** The operation takes the identity from the authenticated context, not from a client-supplied identifier. This is what makes it "own account" update. Alternative: an update-by-id endpoint with an authorization check; rejected because the legacy contract has no such operation.

**D4. Deleting a user destroys their articles and comments through the object lifecycle, not a bare database delete (RULE-033).** The legacy declaration is `dependent: destroy` for both associations, which means each record is loaded and destroyed with its callbacks. The rebuilt system should keep that semantic so that anything attached to those records through callbacks is handled by the existing destroy path. Alternative: database-level cascade or a bulk delete; rejected as the default because it would skip callbacks, which changes observable behavior. Cleanup beyond the user's own articles and comments is not decided here (see Open Questions).

**D5. The public representation is defined once, on the user itself, as an allow-list (RULE-056).** The serialized user contains only email, username, bio and image. An allow-list is chosen over a deny-list so that newly added attributes are private by default. Alternative: per-endpoint serializers; rejected because every response that includes a user must obey the same restriction.

## Risks / Trade-offs

- [Password can be changed on self-update without the current password, so a hijacked session can take over the account] → Not made a requirement. Raised as an open question; if a check is added it changes RULE-029's spec and tasks.
- [Comments by other users on a deleted user's articles, and tag, favorite and follow join rows, may be orphaned or cause a foreign key error on delete] → Not asserted as behavior. Verify against the legacy schema and constraints before implementation; see Open Questions.
- [Destroying records one by one is slower than a bulk delete for users with much content] → Accepted to preserve callback behavior; revisit only if deletion time becomes a problem.
- [The allow-list includes email, so any response with a user exposes the email address] → This is the legacy contract (RULE-056). Flagged for confirmation that email is meant to be public.

## Rule Details

- RULE-008 → User registration → app/controllers/users_controller.rb:8-16
- RULE-029 → Update own account → app/controllers/users_controller.rb:18-24
- RULE-033 → Deleting a user deletes their articles and comments → app/models/user.rb:22-23
- RULE-056 → User public representation limited to safe fields → app/models/user.rb:37-39

## Open Questions

- RULE-029 (suspected defect, High confidence in the observation): the password can be changed through self-update with no current password check. Should the rebuilt system require the current password, or keep the legacy behavior? A requirement would change the spec and tasks, so the answer is needed from a human before the spec is final.
- RULE-033 (suspected defect, Medium confidence): Article has_many :comments with no dependent option, so comments left by other users on a destroyed article may be orphaned or may hit a foreign key error. Join rows for tags, favorites and follows are not handled explicitly in the cited lines. What should the rebuilt system do for these? The panel's note on this rule concerns the priority (P0 demoted); the SME should confirm that the cited `dependent: destroy` lines match the stated Given/When/Then and decide the cleanup scope.
- RULE-056 (confirmation, High confidence): confirm that exposing email in the public representation is intended, since the allow-list includes it.
