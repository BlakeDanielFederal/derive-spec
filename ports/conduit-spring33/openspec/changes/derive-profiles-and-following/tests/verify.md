# Verify — derive-profiles-and-following

Date: 2026-11-16. Stack: Java 21, Spring Boot 3.3.13, local PostgreSQL 16 (`conduit_test`).

## What was built

| Endpoint / piece | Class | Legacy |
|---|---|---|
| GET /api/profiles/:username (auth skipped): `{"profile":{"username","bio","image","following":false}}` | `io.conduit.profile.ProfilesController#show` | `ProfilesController#show` |
| POST /api/profiles/:username/follow: same shape, `following` read back from the stored relationship | `ProfilesController#follow` | `ProfilesController#follow` |
| DELETE /api/profiles/:username/follow | `ProfilesController#unfollow` | `ProfilesController#unfollow` |
| follow (no duplicate) / unfollow (all rows for the pair) / follows | `io.conduit.user.UserService#follow/#unfollow/#follows` (+ native queries in `UserRepository`) | `User#follow/#unfollow/#does_follow_another_user` |
| 500 for a nil record | `io.conduit.common.LegacyServerError` (thrown, rendered by the container as 500) | NoMethodError on nil |

## Commands

| Check | Command | Result |
|---|---|---|
| Each test-plan row (9) | the per-test command in its Proof column | passed (`FollowUsersTest` 3, `ProfilesTest` 6) |
| Full build | `./gradlew build` | BUILD SUCCESSFUL, 126 tests, 0 failures |
| Parity | `scripts/parity.sh openspec/changes/derive-profiles-and-following` | RULE-028, RULE-034, RULE-037, RULE-068: all `same` |

Red before green: `FollowUsersTest` was red by compilation (no follow operations), `ProfilesTest` had no
controller (404s); then green. The parity acts are in
`.derive-spec/parity/adapters/acts_profiles_and_following.py`; every key is HTTP-observable.

## Legacy behaviors kept (checked against the running legacy app)

- Show always reports `following: false`, also for an authenticated follower and with a garbage token
  (show skips authorization; RULE-068 open question kept).
- An unknown username answers 500 in show, follow and unfollow; nothing is written. The port's 500 body is
  Spring's error JSON, not Rails' debug page (parity compares the status only).
- A repeated follow adds no row and still answers `following: true`; unfollowing someone not followed
  answers 200 `following: false`. Self-follow is not guarded (not asserted by tests, per design D4).
- The `scope :profiles` adds no segment: `/api/profiles/profiles/:username/follow` is 404.
- Rails' optional `(.:format)` suffix: `/api/profiles/jake.json` is jake's profile; a username segment
  never contains a dot (`/api/profiles/a.b.c` is 404).

## Deviations

- Tasks name `python .derive-spec/parity/harness.py <change>`; the brief's `scripts/parity.sh` wrapper
  (same harness, per key, records verdicts) was used instead.
- No SME answers exist for the design's open questions; legacy behavior is kept (keep-by-default).
