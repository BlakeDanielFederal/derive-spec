# Tasks

## 1. Unprefixed duplicate resources for comments, tags and articles (RULE-065)

- [ ] 1.1 Write the route tests for the RULE-065 rows in tests/test-plan.md, covering the unprefixed comments, tags write (create, update, destroy), and articles scenarios and the article identifier difference between the two surfaces. Run them and verify they fail (red) before any implementation.
- [ ] 1.2 Declare the standard seven resource actions (index, show, new, create, edit, update, destroy) for comments, tags and articles outside the `/api` namespace in the target stack. Verify with the comments and tags scenarios that each matching method and path is dispatched to the corresponding controller action.
- [ ] 1.3 Ensure the unprefixed articles route identifies an article by the default identifier, while the `/api` articles route uses slug. Verify with the "Articles identified differently on the two surfaces" scenario test passing on both surfaces.
- [ ] 1.4 Run the RULE-065 tests again, record each test-plan row as `green` together with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-api-routing-surface`. Verify that all RULE-065 rows are green and the harness reports no mismatch for this rule.
- [ ] 1.5 Document the unprefixed routes as observed behavior in the change notes, and keep the authorization and intent questions listed under Open Questions without asserting a verdict. Verify that the notes contain no claim about intent or access control and that the Open Questions entries for RULE-065 are unchanged.

## 2. Public API route surface for auth, users and profiles (RULE-066)

- [ ] 2.1 Write the route tests for the RULE-066 rows in tests/test-plan.md, covering matched dispatch, articles by slug, profiles by username, users limited to show and create, and the unmatched-route case. Run them and verify they fail (red) before any implementation.
- [ ] 2.2 Declare the `/api` routes for authentication login; user show, create, update and current-user; and article favorite, unfavorite and feed. Verify with the matched-dispatch scenario test that each method and path reaches its named action.
- [ ] 2.3 Declare the `/api` routes for comment listing, creation and deletion, and for profile show, follow and unfollow, with articles identified by slug and profiles by username. Verify with the slug and username scenario tests that each path parameter is recognized.
- [ ] 2.4 Limit the user resource under `/api` to the show and create actions. Verify with the "Users limited to show and create" scenario test that the other standard user actions are not routed.
- [ ] 2.5 Confirm that no custom catch-all route is declared and that unmatched requests receive the framework's standard not-found routing error. Verify with the unmatched-route scenario test returning 404 for an undeclared method and path.
- [ ] 2.6 Run the RULE-066 tests again, record each test-plan row as `green` together with the exact command that passed, and run `python .derive-spec/parity/harness.py openspec/changes/derive-api-routing-surface`. Verify that all RULE-066 rows are green and the harness reports no mismatch for this rule.
- [ ] 2.7 Document the `/api` route inventory, stating that the route map enforces no authentication or authorization and that controller-level rules own those controls. Verify that the document lists every declared route and that the RULE-066 priority and controller-coverage questions remain open in Open Questions.

## Workflow follow-up

- Resolve the Open Questions with an SME (intent of the unprefixed routes, article identifier difference, RULE-066 priority, controller coverage per endpoint) before the rebuild carries the unprefixed routes forward.
- Archive the change after the project's review requirements are satisfied.
- Verify the archived result.
