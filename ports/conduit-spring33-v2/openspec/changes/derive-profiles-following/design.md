# Design

## Context

The legacy Rails app exposes profile viewing and following through a profiles controller (`app/controllers/profiles_controller.rb:5-19`), follow-graph behavior on the user model (`app/models/user.rb:25-35`) and three routes under `/api/profiles/:username` (`config/routes.rb:19-23`). The follow relationship is stored through a `followers` join table (RULE-032). See proposal.md - Why for motivation.

Constraints that shape the approach:
- The controller looks users up by username and returns username, bio, image and following.
- Follow and unfollow delegate to the user model. They then return the current following status.
- The legacy behavior has quirks (always-false following on show, 500 on unknown username, self-follow allowed). The specs state only the verified behavior. The quirks need decisions, listed under Open Questions.

## Goals / Non-Goals

**Goals:**
- Keep the behavior split the legacy code has: route handling, relationship rules on the user, and a separate follow check.
- Make follow idempotent and unfollow a plain removal, as the legacy rules require (RULE-032, RULE-033).
- Keep the three routes keyed by username (RULE-035).
- Make each legacy quirk an explicit decision, not an accidental carry-over.

**Non-Goals:**
- Authentication and session handling, persistence infrastructure, serialization and framework details (see proposal.md out-of-scope).
- Resolving the open questions here. They need SME answers.
- Other social features (feed, favorites, comments).

## Decisions

**D1. Relationship rules live with the user, not the route handler.** RULE-032, RULE-033 and RULE-059 define follow, unfollow and the follow check as operations on a pair of users. The handler (RULE-025) only resolves the username, calls them and reports the status. This keeps the rules testable without HTTP. Alternative: put the logic in the handler. That would couple the rules to the routes and duplicate the idempotency check.

**D2. Follow is idempotent by checking membership before adding.** RULE-032 says B is added unless already present, so repeated calls leave one relationship. Alternative: rely on a uniqueness constraint and swallow the error. That would move a behavior contract into storage details that are out of scope.

**D3. Follow and unfollow return the current following status.** RULE-025 says both return the status after the change. The status comes from the follow check (RULE-059), so there is one definition of "follows".

**D4. Show behavior is specified as legacy-observed, flagged for decision.** RULE-025 is Medium confidence. The specs record only what is verified. The always-false following on show is not written as a requirement. It stays an open question until an SME rules on it. Alternative: silently correct it to the real status. That would change behavior without a decision.

**D5. Routes follow RULE-035.** GET for show, POST for follow, DELETE for unfollow, all by username.

## Risks / Trade-offs

- [Show reports following:false for followers, so clients may mislead users] → Decide the intended behavior (Open Questions) before the rebuild commits.
- [An unknown username gives a server error (500) instead of not-found] → Decide the intended error response. Until then, do not specify the 500 as a contract.
- [Self-follow is allowed, so a user can appear in their own following list] → Decide whether to reject it. Neither RULE-025 nor RULE-032 guards against it.
- [Rebuilding legacy quirks faithfully may lock in defects, while fixing them may break existing clients] → Record the decision per quirk and note any client-visible change.

## Rule Details

- RULE-025 → Profile view, follow and unfollow → app/controllers/profiles_controller.rb:5-19
- RULE-032 → Follow user idempotent → app/models/user.rb:29-31
- RULE-033 → Unfollow user → app/models/user.rb:33-35
- RULE-035 → Profile view and follow/unfollow (routes) → config/routes.rb:19-23
- RULE-059 → Follow check → app/models/user.rb:25-27

## Open Questions

- RULE-025 (Medium confidence): Should show report the real following status for a logged-in viewer? Suspected defect: the legacy show always reports following as false, even for an authenticated follower.
- RULE-025 (Medium confidence): Should an unknown username be rejected with not-found? Suspected defect: the legacy lookup yields a nil user and a NoMethodError (500).
- RULE-025 (Medium confidence): Should following yourself be rejected? Suspected defect: nothing in the controller blocks it.
- RULE-032 (High confidence): Suspected defect: there is no guard against following yourself. This is the same decision as the RULE-025 self-follow question, and the answer should apply to both.

## Answers recorded at implementation (task 1.1)

No SME was available to the implementing agent; per the operator's standing rule ("unanswered design questions: keep the legacy contract"), each question is answered with the legacy behavior, probed against the running legacy app on 2026-11-17. No spec scenario changes.

- Following on show for a logged-in viewer: kept as legacy, show always reports `following: false` (probed: a follower viewing with a token gets false).
- Unknown username: kept as legacy, 500 on show, follow and unfollow (the port maps its domain NotFoundException to a generic 500 body; only the status is contract).
- Self-follow (RULE-025 and RULE-032): kept as legacy, allowed; the response reports `following: true`.
