# Design

## Context

This design covers the user account lifecycle of the legacy Rails API: registration, uniqueness, current-user read and update, the public user representation, the routed account operations and account deletion. See proposal.md (Why, What Changes) for motivation and scope.

Constraints that shape the approach:

- Account behavior is split across four legacy places: the User model (uniqueness on create, JSON representation, dependent destroy), the users controller (registration, current-user view and update), the route table, and the database schema (foreign keys with no cascade).
- Validation lives in the model and the controller only relays results. The controller acts on `@current_user`, which authentication supplies. Authentication itself is out of scope.
- The schema has no status or `deleted_at` fields, so retiring an account means destroying it.
- Deletion behavior depends on both application-level `dependent: :destroy` and database foreign keys. The two layers do not fully agree.

## Goals / Non-Goals

**Goals:**
- Keep the account contract of the legacy API observable from outside: routes, status codes, error shapes and the public user fields.
- Keep validation (uniqueness) in the domain layer, separate from request handling.
- Make the deletion semantics explicit, so the rebuild does not silently change what happens to a user's data.

**Non-Goals:**
- Fixing the suspected defects (case-sensitive uniqueness, no uniqueness check on update, orphaned comments and join rows). These are recorded under Open Questions and are not requirements.
- Password strength rules, token and authentication mechanics, and infrastructure plumbing.
- Soft delete or account status. The legacy system has none.

## Decisions

**D1. Keep registration as a thin pass-through over model validation (RULE-027, RULE-016).** The controller accepts only username, email, password, image and bio. It saves and returns 201 with the user, or 422 with `{errors}`. Rationale: the rules place all integrity checks in the model, so the response contract stays stable however the checks evolve. Alternative: validate in the controller. Rejected because it would split the rules across two layers.

**D2. Uniqueness is enforced on create only (RULE-016).** The legacy check is scoped to `on: :create`, and the spec reproduces that scope. Alternative: enforce on every save, which is the safer behavior. It would change the observable contract (an update that currently succeeds could fail), so it is deferred to Open Questions.

**D3. Self-update targets only the authenticated user (RULE-026).** The update acts on the current user and takes no id, so no user can edit another. This is an authorization guarantee that comes from the route shape (`/api/user`) and not from a permission check. Alternative: an id-based update with an ownership check. Rejected because the rules route no such action.

**D4. Preserve the legacy update contract, including the password requirement (RULE-026).** The legacy API answers 422 `{"password":["can't be blank"]}` when PUT omits the password. The design keeps this Rails API contract. See Open Questions for the open spec question.

**D5. Restrict the routed surface (RULE-054, RULE-055).** The routes are POST /api/users, GET /api/users/:id, GET /api/user and PUT /api/user. PATCH and other actions are not routed. Rationale: clients depend on the exact surface, and an unrouted method must keep failing as it does today.

**D6. The public user representation is a whitelist (RULE-050).** Serialization includes only email, username, bio and image. Rationale: a whitelist keeps new columns, such as the password digest, from leaking by default. Alternative: a blacklist. Rejected as fail-open.

**D7. Deletion is a hard delete with an application-level cascade over a database-level cascade (RULE-020, RULE-039).** Destroying a user destroys their articles and comments. The foreign keys block deletion when dependents remain, and the join tables (articles_tags, articles_users, followers) have no constraints. Rationale: the rules describe this layering, and the spec captures it as legacy behavior. Alternatives: database `ON DELETE CASCADE`, or soft delete. Neither is in the legacy contract, so both need a product decision.

## Risks / Trade-offs

- [Duplicate identities through case variants or later updates] → Uniqueness is case-sensitive and create-only, so "Bob" and "bob" can coexist. The spec reproduces the legacy behavior, and the question is raised under Open Questions.
- [Orphaned comments from other users on destroyed articles] → Articles are destroyed without their own comments being cleaned up. Mitigation: record it as an open question and do not assert cleanup in the spec.
- [Orphaned join rows in articles_tags, articles_users and followers] → No constraints and no explicit removal. Mitigation: flagged for a decision before the rebuild.
- [Deletion failing at the database] → Foreign keys can block deletion if the application cascade misses a dependent. Mitigation: test deletion with users who have articles, comments and followers.
- [Update with no password rejected] → This is a usability cost. It is kept for contract compatibility (D4).

## Rule Details

- RULE-016 → User email and username unique on create → app/models/user.rb:8-8
- RULE-020 → User deletion cascades → app/models/user.rb:22-23
- RULE-026 → Current user view and self-update → app/controllers/users_controller.rb:4-24
- RULE-027 → User registration → app/controllers/users_controller.rb:8-16
- RULE-039 → Cascading deletion is not defined for users and articles → db/schema.rb:74-76
- RULE-050 → User JSON exposes only public profile fields → app/models/user.rb:37-39
- RULE-054 → User registration and profile lookup; only show and create → config/routes.rb:7-7
- RULE-055 → Current user read and update → config/routes.rb:8-9

## Open Questions

- **[Spec-affecting] RULE-026 (High confidence): PUT /api/user without the password.** The legacy API answers 422 `{"password":["can't be blank"]}` and succeeds only when the password is resent, because the password is validated on every save. The Rails API contract is kept for now. A person marked this as not sure, so confirm that the rebuild should keep this behavior, since it changes the update requirement.
- **RULE-016 suspected defect:** There is no uniqueness check on update, so an update can create a duplicate email or username. Should uniqueness also apply on update?
- **RULE-016 suspected defect:** The uniqueness check is case-sensitive. Should email and username be compared case-insensitively?
- **RULE-020 (Medium confidence):** Is cascade deletion of a user's content intended? Suspected defect: Article has no dependent option, so comments by other users on the destroyed articles may be orphaned. The followers join rows are not explicitly removed.
- **RULE-039 (Medium confidence):** Does the application delete dependent records in code, and how are accounts and articles retired? The schema has no status or `deleted_at` fields. The join rows in articles_tags, articles_users and followers have no constraints and are left behind.
- **RULE-027 priority:** The panel demoted this rule from P0. Confirm the priority with an SME, since registration is the core onboarding flow.
