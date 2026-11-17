# Verify — derive-profiles-following

## Build

`./gradlew clean build`: BUILD SUCCESSFUL, 190 tests green (core 74, persistence 50, api 66), after both this change and derive-article-authoring. Per-row commands are in tests/test-plan.md.

## What was built

- core `service/ProfileService` (view, follow, unfollow, isFollowing) returning `service/Profile(user, following)`; port `repository/FollowRepository` (exists, add, remove); `error/NotFoundException` for an unknown username.
- persistence `adapter/FollowRepositoryAdapter` over `FollowJpaRepository` (derived exists/delete queries on the legacy `followers` table).
- api `controller/ProfilesController` with `response/ProfileResponse` / `ProfileView`. Show is public (already in PublicEndpoints; a bad token on show is ignored, as legacy skips authentication there); follow/unfollow need a token.

## Documented routes (task 7.1, run against the built service on :8080)

| Request | Response |
|---|---|
| `GET /api/profiles/:username` (no token needed) | 200 `{"profile":{"username","bio","image","following":false}}` |
| `POST /api/profiles/:username/follow` (token) | 200, same shape, `following` = status after the follow (true); repeat is a no-op |
| `DELETE /api/profiles/:username/follow` (token) | 200, same shape, `following` = status after (false); repeat is a no-op |
| any of the above with an unknown username | 500 (legacy contract, see design.md answers) |
| follow/unfollow without a token | 401 `{"errors":"Unauthorized"}` |
| other methods (PUT profile, GET .../follow) | 404 |

## Parity (`scripts/parity.sh openspec/changes/derive-profiles-following`)

| Key | Verdict |
|---|---|
| RULE-025, 032, 033, 035, 059 | same |

## Contract vs mechanism

- The 500 for an unknown username is a domain `NotFoundException` mapped in `ApiExceptionHandler` to a generic 500 body: legacy's nil dereference is not imitated, only its status kept.
- Follow idempotency is a membership check in the service (design D2), not a swallowed constraint error.
