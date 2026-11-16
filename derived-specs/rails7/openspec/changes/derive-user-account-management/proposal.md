# Proposal

## Why

The system needs a clearly specified user account lifecycle: how people register, how they change their own account, what happens to their content when an account is removed, and which account details may be shown to others. These behaviors are currently implicit in the legacy system. Capturing them as behavior contracts lets the rebuilt system reproduce them faithfully and keeps privacy-relevant output (the public representation) from drifting.

## What Changes

- Define user registration (RULE-008): a person supplies username, email, password, and optionally image and bio. If validation fails, registration is rejected with a 422 response carrying the error details. The uniqueness and format rules for those fields belong to the account data rules and are out of scope here.
- Define self-update of an account (RULE-029): an authenticated user can update their own account. If validation fails, the update is rejected with a 422 response and errors. Observed behavior: the password can be changed in this operation without confirming the current password. This is recorded as an open question for design, not as a requirement.
- Define the deletion cascade (RULE-033): when a user is deleted, their articles and comments are deleted with them. Cleanup of comments that other users left on a deleted article, and of tag, favorite and follow associations, is not explicitly handled in the legacy system. This is a suspected defect and a medium-confidence rule, so it is flagged in design.md and not stated as a requirement.
- Define the safe public representation (RULE-056): whenever a user is serialized for output, only email, username, bio and image are included. Nothing else about the account is exposed.

**Out of scope:** authentication and session or token handling, authorization of other resources, the field-level validation rules (uniqueness and format), profile viewing and following, article and comment behavior beyond the deletion cascade, persistence and infrastructure plumbing, and UI or response-envelope formatting.

## Capabilities

### New Capabilities
- `identity-access/user-accounts`: User account lifecycle covering registration (RULE-008), self-update (RULE-029), deletion cascade to the user's articles and comments (RULE-033), and the restricted public representation of a user (RULE-056).

### Modified Capabilities
<!-- None: no existing spec requirements change. -->

## Impact

- **Specs:** adds one new spec, `specs/identity-access/user-accounts/spec.md`, with requirements derived from RULE-008, RULE-029, RULE-033 and RULE-056.
- **Legacy sources traced:** `app/controllers/users_controller.rb:8-24` (registration and self-update) and `app/models/user.rb:22-23, 37-39` (deletion cascade and public representation).
- **APIs:** the user registration and current-user update endpoints, and every response that includes a user.
- **Open items for design.md:** the missing current-password check on password change, and the incomplete cleanup of dependent data after a user is deleted.
- **Dependencies:** none new. Article and comment capabilities are touched only through the deletion cascade.
