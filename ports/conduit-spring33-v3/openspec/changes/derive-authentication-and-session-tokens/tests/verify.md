# Verification — derive-authentication-and-session-tokens

## Harness run

The port was started on :8083 with the default profile. The signing secret was a fresh random value, at least 32 bytes, set only in the process environment:
`CONDUIT_JWT_SECRET=$(openssl rand -base64 48) SPRING_DATASOURCE_USERNAME=conduit SPRING_DATASOURCE_PASSWORD=conduit java -jar server/api/build/libs/conduit-api.jar`
Then `scripts/parity.sh openspec/changes/derive-authentication-and-session-tokens` ran. Its worst harness exit was 0, and every verdict was recorded with `ds2 parity record`.

| Key | Verdict | Note |
|---|---|---|
| RULE-001 | no act (hand) | The `exp` claim lives inside the signed token, so HTTP alone cannot show it. Proven by `TokenServiceTest`, which reads the raw payload: only `user_id` and `exp`, with `exp` = issuance + 48 h in epoch seconds, HS256. Expired and foreign-secret tokens are rejected. |
| RULE-004 | meets | |
| RULE-005 | meets | All four cases: ok, wrong_password, unknown_email, case_email. |
| RULE-041 | meets | |

`ds2 parity status`: 14/14 test rows proven, 0 red. `missing: [RULE-001]` because it is a hand key.

## Test suite

`./gradlew build`: BUILD SUCCESSFUL, 159 tests (86 before this change and the user-accounts change), 0 failures. The build includes spotless, checkstyle and `-Werror`. Each test-plan row's proof command was re-run with `--rerun` and passed.

Red first: the new test classes were written before the code. They failed to compile against the missing `TokenService`, `JwtConfiguration`, controllers and `UserService.login`.

## Mechanism (Spring, not Rails)

- `JwtConfiguration`: `NimbusJwtEncoder` and `NimbusJwtDecoder.withSecretKey(...)` with HS256, keyed from `ConduitProperties` (32 bytes or more, checked at startup). Decoder validators: `JwtTimestampValidator(Duration.ZERO)` (legacy ruby-jwt has no leeway) and a `user_id` presence check. Decoded `Jwt` objects carry an `iat` that Spring derives from `exp`. The issued token carries only `user_id` and `exp`.
- `TokenService` issues the tokens. Its lifetime is `conduit.jwt.token-lifetime`, 48 h by default.
- `LegacyBearerTokenResolver` reads the token as the last whitespace-separated word of `Authorization`. That covers `Bearer x`, `Token x` and a bare `x`. A missing header means no token, which is anonymous and gets 401 from the entry point. A header of just `Bearer` gives the token "Bearer", which fails to decode and also gets 401. Both match legacy, which was probed.
- `TokenUserConverter` (the resource server's `jwtAuthenticationConverter`) loads the user on every request. A missing, non-numeric or unknown `user_id` throws `InvalidBearerTokenException`, which gives 401. Controllers receive the `User` through `@AuthenticationPrincipal`.
- `PublicEndpoints` (login and sign-up) is used twice: for `permitAll()` and inside the resolver. On an open route the header is not read at all, as legacy skips `authorize_request` there. So a bad token on sign-up still gives 201 (tested). Everything else is `authenticated()`. An unknown route still answers 404, even with a bad token, through the existing `RouteLookup`.
- Login: `UserService.login` looks up the exact email and checks BCrypt. It throws a single `InvalidCredentialsException`, which the advice maps to 401 `{"error":"Unauthorized"}`. That is the singular key, unlike the guard's `{"errors":...}`. The body is optional (`@RequestBody(required = false)`), so an empty POST also gives 401, as in legacy.
- RULE-041: no route exists for user show, update by id, delete, or comment edit. These answer 404 with or without a token, which matches legacy. Legacy routes `users#show` without an action, so it is 404 there too.

## Findings / open

- The spec's open questions (scheme prefix, nil header, nil `user_id`) keep their legacy behavior and are covered by tests.
- Login does no dummy hash for an unknown email, so response timing can differ from a wrong password. The body and status are identical. This is not a contract item.
