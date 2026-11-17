# Verify — derive-authentication-token-security

## Build

`./gradlew clean build`: BUILD SUCCESSFUL, 103 tests green (core 18, persistence 42, api 43), Spotless and
javac `-Xlint:all -Werror` clean. Per-row commands are in tests/test-plan.md.

## What was built (server:api, io.conduit.api)

- `security/JwtConfig`: `NimbusJwtEncoder` / `NimbusJwtDecoder.withSecretKey(...)` with HS256 over
  `conduit.secret` (>= 256 bits, startup fails otherwise). Validator: `JwtTimestampValidator` with zero
  leeway (legacy ruby-jwt has none).
- `security/TokenService`: claims `user_id` and `exp` only; `exp` = now + `conduit.token-lifetime` (48h),
  truncated to whole epoch seconds; an overload takes an explicit expiry (RULE-048 D3).
- `security/LegacyBearerTokenResolver`: `Bearer <jwt>`, `Token <jwt>` (any case) and a bare `<jwt>`
  (legacy takes the last word of the header). A scheme with no token is an invalid token (401).
- `security/UserJwtAuthenticationConverter` + `UserAuthentication`: loads the user named by `user_id`; a
  token for a deleted user is an `InvalidBearerTokenException`, i.e. the legacy 401. Controllers get the
  `User` with `@AuthenticationPrincipal`.
- `security/PublicEndpoints`: POST /api/auth/login, POST /api/users, GET /api/profiles/*, GET /api/tags.
- `security/RoutedRequestMatcher` + `SecurityConfig`: deny-by-default for every request a controller
  handles; a request no controller handles is permitted and reaches Spring MVC, which answers 404
  (`spring.web.resources.add-mappings=false`, so no static handler swallows it). This replaces the setup
  skeleton's 401-for-everything (known issue 1).
- `controller/AuthController` (POST /api/auth/login), `controller/TagsController` (GET /api/tags, over a
  new core `TagService`/`TagRepository` port and persistence adapter).
- `error/ApiExceptionHandler`: `LoginFailedException` -> 401 `{"error":"Unauthorized"}`; Spring Security
  `AuthenticationException` / `AccessDeniedException` raised inside a handler -> 401
  `{"errors":"Unauthorized"}` instead of the catch-all 500 (known issue 2); an unsupported method -> 404.
- core `UserService.authenticate(email, password)`: one `Optional.empty()` for unknown email and wrong
  password.

## Parity (`scripts/parity.sh openspec/changes/derive-authentication-token-security`)

| Key | Verdict |
|---|---|
| RULE-005, 006, 042, 047, 053 | same |
| RULE-049 | failed (deferred): the act creates an article (`POST /api/articles`, `derive-article-authoring`) before reading the tags; the port answers 404 there, so the tag list is empty. The exemption itself matches (GET /api/tags without a token: 200). Re-run after article authoring. |
| RULE-048 | no action (hand act: exp is inside the JWT); proven by TokenServiceTest. |

Legacy-only act check: all keys hold or are unchecked; no contradiction.

## Contract vs mechanism — where the design bends

- Two 401 bodies: login uses `{"error":...}`, everything else `{"errors":...}` (D6, kept as observed). Done
  with a dedicated exception mapped in the advice, not a second entry point.
- Public endpoints never read the Authorization header (the resolver returns no token for them), so a
  stale token on login, registration, tags or profile show is ignored as legacy ignores it. The same holds
  for unrouted requests, so they stay 404 with any header.
- PATCH /api/user and other unrouted methods on routed paths answer 404 (legacy routing), via an override
  of `handleHttpRequestMethodNotSupported`; Spring would say 405.
- Missing/blank secret: the port fails at startup (architecture), unlike legacy's empty key (task 4.3,
  flagged to the SME).
- Tokens are not interchangeable with Rails-issued ones (different secret); the architecture allows it.
- A missing login body is treated as wrong credentials (401), as legacy does.

## Open (SME)

Error-key unification (`error` vs `errors`), RULE-053 priority, missing-secret behavior — see design.md.

## Parity re-run after derive-article-authoring (2026-11-17)

| Key | Verdict |
|---|---|
| RULE-005, 006, 042, 047, 049, 053 | same |

## Parity re-run after derive-article-discovery, -favorites and -comments (2026-11-17)

`scripts/parity.sh` was re-run on this change with the list, feed, favorite and comment routes in place. RULE-049: `same`. All HTTP-observable keys are `same`; RULE-048 has no HTTP action (unchanged).
