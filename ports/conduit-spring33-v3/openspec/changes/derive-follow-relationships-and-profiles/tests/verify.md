# Verification — derive-follow-relationships-and-profiles

## Harness run

The port ran on :8083 with the default profile and a random secret set only in its environment (see the authentication change's verify.md). `scripts/parity.sh openspec/changes/derive-follow-relationships-and-profiles` gave a worst exit of 0, and every verdict was recorded with `ds2 parity record`.

| Key | Verdict | Note |
|---|---|---|
| RULE-021 | meets | Two follows: 200, `following: true` both times, one `followers` row. |
| RULE-022 | meets | Unfollow twice: 200, `following: false` both times, no row left. |
| RULE-037 | meets | Show with a follower's token reports `false`; a follow without a token gets 401. |
| RULE-031 | meets | The feed of b holds a's article after a follows b (the legacy direction). |

`ds2 parity status`: 9/9 test rows proven.

## Test suite

`./gradlew build`: BUILD SUCCESSFUL, 220 tests, 0 failures (spotless, checkstyle, `-Werror`). New: `ProfileServiceTest` (core, in-memory fakes), `FollowQueriesTest` (PostgreSQL), `ProfilesControllerTest` (MockMvc with the real security chain), and the follow and feed steps of `ArticleFlowIntegrationTest` (`@SpringBootTest`).

Test-first was not followed strictly. The tests were written right after the code, in the same session, and were not run red first.

## Legacy probes (curl on :3000)

- Unknown username: show, follow and unfollow all answer 500 (NoMethodError / AssociationTypeMismatch). Without a token, follow and unfollow answer 401 first.
- Show ignores the Authorization header completely. A bad token still gives 200, and `following` is always `false`.
- Follow is idempotent and self-follow is allowed: a `followers` row (2, 2) is stored. Unfollow of a pair that is not followed gives 200.

## Mechanism and contract choices

- `ProfileService` (core, `@Transactional`): `show`, `follow` (insert only if `FollowRepository.exists` is false) and `unfollow` (`deleteAll` for the pair, which also clears duplicate rows). Each returns a `Profile(user, following)`, where `following` is read back from storage after the change.
- `ProfilesController` renders `ProfileResponse(ProfileView(username, bio, image, following))`. `GET /api/profiles/*` is added to `PublicEndpoints`, so the header is not read there, as in legacy.
- **Unknown username (bent to the contract).** `UserNotFoundException` is mapped to 500 in the one `@RestControllerAdvice` handler for legacy server errors. That handler is the single place to change once the SME picks 404. Task 3.5 asked for no test of this outcome. The operator brief asked to match legacy's status, so the tests that assert it are named `characterisation_*`.
- **Self-follow and duplicate rows:** there is no guard and no unique pair, as legacy has none (open questions). `characterisation_selfFollowIsRecorded` documents this without endorsing it. Concurrent follows can still race, as in legacy.
- **Feed (provisional, Low confidence).** `ArticleSpecifications.byFollowersOf(userId)` returns articles whose author has a `followers` row with `following_id = userId`. That is legacy's `@current_user.followers`, newest first, unpaged. Entries are rendered like list entries, with `favorited` always false (see the article change).
