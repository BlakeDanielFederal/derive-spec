# Design

## Context

This change specifies the `engagement/following` capability. See proposal.md - Why for motivation. The legacy behavior is spread over three places:

- The profiles controller handles show, follow and unfollow (`app/controllers/profiles_controller.rb:5-19`).
- The user model holds the relationship logic: follow, unfollow and a membership check (`app/models/user.rb:25-35`). The relationship is stored in a join table `followers` with `follower_id` and `following_id`.
- The routes file maps POST and DELETE on `/api/profiles/:username/follow` to the controller actions (`config/routes.rb:19-23`). The `scope :profiles` block does not add a `/profiles` prefix, so `:username` is the only segment after `/api/profiles`.

Constraints that shape the approach:

- The follow and unfollow actions operate on an authenticated user. The authentication mechanism is outside this change.
- The public profile view skips authentication. The current user is therefore never loaded on that view.
- Neither the controller nor the model guards against an unknown username or against self-follow.

## Goals / Non-Goals

**Goals:**
- Describe the follow, unfollow, duplicate-follow and membership-check behavior as an observable contract.
- Keep the following status derived from the stored relationship, not from request state.
- Record the legacy behavior for the public profile view's following flag as observed.
- Keep suspected defects out of SHALL text and list them for SME decision.

**Non-Goals:**
- Deciding whether self-follow is allowed, or how unknown usernames should be reported. Both are open questions below.
- Fixing the always-false following flag on the public profile view.
- Authentication, token handling, profile content fields, feeds filtered by followed users, and any UI.
- Choosing a storage technology or a framework for the rebuilt system.

## Decisions

### D1. The relationship logic belongs to the user domain, and the profile endpoints delegate to it

The model owns the add, remove and membership operations (RULE-034). The controller resolves the username, calls the model, and reports the following status that the model computes (RULE-028). The spec describes the relationship rules once, and the endpoints are described in terms of them.

- Why: the rules put the behavior in the model and make the controller a thin caller. The response flag is "computed from the model", so it reflects stored state.
- Alternative: put the duplicate check in the endpoint. It would duplicate the rule and let other callers bypass it.

### D2. A repeated follow is a no-op and stays idempotent

Following someone already followed leaves exactly one relationship (RULE-034). This is specified as a requirement because the rule states it directly, with no ambiguity.

- Alternative: reject the repeat with an error. The legacy system does not do this, and the rules give no basis for changing it.

### D3. Follow and unfollow are separate verbs on one address

POST creates the relationship and DELETE removes it, both at the per-username follow address (RULE-037). The spec states the address as `/api/profiles/:username/follow`, which reflects the effective path rather than the route scope's apparent intent.

- Why: the contract that clients see is the effective path, and the missing `/profiles` prefix inside the scope is a legacy detail.

### D4. Legacy gaps are documented, not specified

Unknown username (server error) and self-follow (allowed) are recorded as observed behavior only. Writing SHALL text for them would either enshrine suspected defects or invent behavior the legacy system lacks. They stay in Open Questions until an SME decides, and the specs and tasks can then be updated together.

- Alternative: specify the desired behavior now (404 for unknown user, rejection of self-follow). That would be a guess presented as a contract.

### D5. The public profile view's following flag is specified as observed (always false)

RULE-068 is High confidence, so the observed behavior is stated: the view reports not following, even for an authenticated follower, because the viewer is never identified. Whether this is intended is raised as a suspected defect under Open Questions, not in SHALL text.

- Alternative: specify that the flag reflects the viewer's real status. That contradicts verified legacy behavior.

## Risks / Trade-offs

- [Clients may rely on the always-false flag, or may be misled by it] → Specify it as observed. Flag it as a suspected defect so the SME can decide before any change.
- [Unknown username returns a server error, which is indistinguishable from a real fault] → Record it as observed and keep it out of the contract. Do not let the rebuilt system silently change it.
- [Self-follow can pollute follower counts and feeds] → Leave it unspecified until the SME answers. Tests must not assert either outcome.
- [Routing quirk: the scope adds no `/profiles` prefix] → Specify the effective path and cover it with an address-level scenario.
- [Medium-confidence rules (RULE-028, RULE-034, RULE-037) may hide details not seen in the cited ranges] → A second reader verified them. The open questions list what is still unresolved.

## Rule Details

- RULE-028 → Profile follow/unfollow → app/controllers/profiles_controller.rb:9-19
- RULE-034 → Follow and unfollow users → app/models/user.rb:25-35
- RULE-037 → Follow/unfollow profile lifecycle → config/routes.rb:19-23
- RULE-068 → Public profile always shows not following → app/controllers/profiles_controller.rb:5-7

## Open Questions

- RULE-028 (Medium confidence), suspected defect: an unknown username leaves the target user empty and causes a server error (500), and there is no self-follow guard. SME question: Is following oneself allowed? How should an unknown username be reported?
- RULE-034 (Medium confidence), suspected defect: nothing prevents a user from following themselves. SME question: Is self-following allowed?
- RULE-037 (Medium confidence): SME question: Are self-follow and duplicate follow rejected in the controller or model? Observed in the cited code: the model ignores duplicates, and neither layer rejects self-follow.
- RULE-068 (High confidence), suspected defect: skipping authentication on the profile view means the current user is never loaded, so the following status is never reported correctly. SME question: Should the public profile view report the real following status for an authenticated viewer?
