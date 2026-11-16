# Verify — derive-authentication-and-token-security

Date: 2026-11-16. Stack: Java 21, Spring Boot 3.3.13, local PostgreSQL 16 (`conduit_test`).

## What was built

| Piece | Class | Legacy |
|---|---|---|
| Token encode/decode (HS256, `{"alg":"HS256"}` header, `exp` = epoch seconds, default now + 48 h; caller's payload map gains `exp`) | `io.conduit.auth.JsonWebToken` | `JsonWebToken.encode/decode` (jwt gem 2.6) |
| Default-on authorization step: last whitespace-separated word of `Authorization`, any scheme; decode failure or unknown `user_id` → 401 `{"errors":"Unauthorized"}`; user looked up on every request | `io.conduit.auth.AuthorizationInterceptor` (+ `AuthWebConfig`) | `ApplicationController#authorize_request` |
| Per-controller / per-action opt-out | `@io.conduit.auth.SkipAuthorization` (class or method) | `skip_before_action :authorize_request[, only: ...]` |
| Current user injection | `@io.conduit.auth.CurrentUser User` handler parameter (null on skipped actions) | `@current_user` |
| POST /api/auth/login (top-level `email`/`password`; 200 user fields + `token`; 401 `{"error":"Unauthorized"}`) | `io.conduit.auth.AuthenticationController` (class-level opt-out) | `AuthenticationController#login` |
| GET /api/tags `{"tags":[names]}` (class-level opt-out) | `io.conduit.tag.TagsController` | `TagsController#index` |

Opt-outs in place now: authentication#login, tags#index, users#create (and users#show, which legacy
routes but never reaches a before_action: 404). profiles#show gets `@SkipAuthorization` on its method
when the profiles change adds it; every other controller is protected by default (fails closed).

## Commands

| Check | Command | Result |
|---|---|---|
| Each test-plan row (14) | the per-test command in its Proof column | each passed on its own |
| Full build | `./gradlew build` | BUILD SUCCESSFUL, 99 tests, 0 failures |
| Parity | `scripts/parity.sh openspec/changes/derive-authentication-and-token-security` (port started with `CONDUIT_SECRET_KEY_BASE=parity-local-secret`) | RULE-006/007/046/053/054: `same`; `ds2 parity status` shows the change closed |

Red before green: all four test classes were first red by compilation (the `io.conduit.auth`
package was moved aside and the test run failed on the missing classes), then green.

## Parity acts (`.derive-spec/parity/adapters/acts_authentication_and_token_security.py`)

- RULE-006: unknown email, wrong password, empty body (all identical 401 `{"error":...}`), then a good login.
- RULE-007: valid token accepted; forged payload with the original signature, `alg: none`, a bad signature and garbage all 401.
- RULE-046: no header, garbage, single-word header, PUT without header → 401; `Token`/`Bearer`/bare/`Foo Bar` prefixes accepted.
- RULE-053: login token header `{"alg":"HS256"}`, claims `{exp, user_id}`, integer `exp` ≈ 48 h ahead.
- RULE-054: tags, registration and login without a token processed; GET /api/user without one → 401.
- Not observable over HTTP (JUnit only): expired tokens and caller-supplied expiry (need the signing
  secret), deleted user (legacy has no delete-user endpoint).

## Deviations and notes

- **No JWT library**: HS256 is hand-rolled on the JDK `HmacSHA256`. jjwt and Nimbus refuse HMAC keys
  under 256 bits, while legacy signs with whatever secret is configured (the parity secret is 19 bytes).
  Decode follows jwt gem 2.6 defaults: HS256 only (so `alg: none` is rejected), `exp`/`nbf` checked with
  no leeway (`exp <= now` is expired), no `iat` check. No extra algorithm pinning (open question kept).
- **Claims** come back as a `Map<String,Object>`; "string or symbol keys" has no Java analogue.
- **Enforcement point** is a Spring MVC `HandlerInterceptor`, not a servlet filter: like a Rails
  before_action it runs after routing (unknown routes stay 404, not 401) and before the body is parsed
  (bad JSON on a protected endpoint without a token is 401). It authorizes only REQUEST dispatches, so a
  404/400/500 rendered through `/error` is never turned into a 401. Spring Security stays `permitAll`.
- **RULE-054 rows "profile viewing" and "article listing"**: the profiles and articles controllers belong
  to later changes, so these tests use test-only probe controllers (a method-level opt-out like
  profiles#show, a controller with no opt-out like articles#index) plus the real login/registration/
  GET /api/user endpoints. GET /api/articles without a token (legacy 401) is not acted in parity yet:
  the port has no articles route, so it would answer 404. The articles change should add it.
- **GET /api/tags** was implemented here (one line in legacy) so the tags exemption is real; the
  article-discovery change owns the rest of tags behavior.
- Open questions in design.md (algorithm pinning, strict `Bearer`, expiry callers, exemption list) kept
  as legacy behavior (operator decision: keep-by-default).
- `ApiOnlyPipelineTest` (setup change) probe controller now carries `@SkipAuthorization`: with
  deny-by-default its probe endpoints would otherwise answer 401.
