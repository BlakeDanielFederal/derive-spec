# Target architecture: Conduit on Java 21 / Spring Boot 3.3

This file is the `target.architecture` input for the derive-spec run that ports the
Rails 7.0 RealWorld (Conduit) app to Spring Boot 3.3. It says how the new service is
built. The derived specs say what it must do.

The structure follows the established Spring Boot 3 RealWorld design used by
`1chz/realworld-java21-springboot3`: a domain core, persistence adapters and a thin
web layer. It is adapted to one rule of this port: the external contract is the
legacy Rails API.

## 1. Contract versus mechanism

- **What must match legacy (the contract):** routes and HTTP methods, status codes,
  JSON field names, nesting and value types, which requests need a token, and the
  rows stored in the database (table and column names as in legacy
  `db/schema.rb`).
- **What is ours to choose (the mechanism):** everything else. That includes error
  message wording, JSON key order, the internal structure of 500 responses, token
  format details beyond the claims the contract needs, logging, configuration and
  code layout.
- **Do not reproduce Rails mechanisms:**
  - strong params or the params wrapper;
  - Ruby exception text or Ruby number parsing;
  - `.json` format suffixes;
  - `RAILS_*` environment variables;
  - ActiveRecord-generated SQL shapes;
  - Puma, mailer or ActiveStorage settings.

  Where legacy behavior is only a side effect of one of these, match the
  observable status code and fields with the idiomatic Spring construct.

## 2. Modules (Gradle multi-project)

| Module | Contains | Depends on |
|---|---|---|
| `module:core` | Domain model (entities, value objects), domain services, repository *interfaces*, domain exceptions | Jakarta Persistence API only; no Spring Web or Security |
| `module:persistence` | Spring Data JPA repositories, repository adapters implementing the core interfaces, `Specification`s, Flyway migrations | core, spring-boot-starter-data-jpa, Flyway, PostgreSQL driver |
| `server:api` | Spring Boot application, controllers, request/response DTOs, security, exception mapping, configuration | core, persistence (runtime), web, validation, security, oauth2-resource-server |

Dependencies point inward: api → core ← persistence. Controllers never touch JPA
repositories directly.

## 3. Web layer (`server:api`)

- **Controllers.** One `@RestController` per resource: users and auth, profiles,
  articles, favorites, comments, tags. Handlers are thin: read the authenticated
  principal, call a domain service, map the result to a response DTO.
- **Request DTOs.** Java `record`s mirroring the legacy JSON envelope (for example
  `record WriteArticleRequest(Params article)`), bound with `@RequestBody` and
  checked with `@Valid` / Jakarta Bean Validation. Field-presence rules of the
  contract live here or in the domain, never in hand-written JSON tree walking.
- **Response DTOs.** Java `record`s serialized by Jackson (`SingleArticleResponse`,
  `MultipleArticlesResponse`, `ProfileResponse`, ...). Use `@JsonProperty` only where
  the legacy field name differs from the Java name (`created_at`, `tagList`,
  `favoritesCount`, `articlesCount`).
- **Errors.** A single `@RestControllerAdvice` maps domain exceptions to the legacy
  status code and the legacy JSON field shape:
  - validation failures give 422 with a field → messages map;
  - authentication failures give 401 `{"errors":"Unauthorized"}`;
  - not-found gives the legacy status for that route.

  Unexpected exceptions give 500 with a generic body. Message text need not match
  legacy.

## 4. Security

- **Configuration.** One `SecurityFilterChain`: stateless sessions, CSRF, form
  login and HTTP basic disabled, CORS from configuration.
  `authorizeHttpRequests` lists the routes that legacy leaves open (for example
  registration, login, profile show, tags). Everything else is `authenticated()`.
- **JWT.** Use `spring-boot-starter-oauth2-resource-server`:
  - `NimbusJwtDecoder.withSecretKey(...)` with HS256, and `NimbusJwtEncoder` to
    issue tokens;
  - claims `user_id` and `exp` (48 h) as in legacy;
  - the secret comes from `@ConfigurationProperties` and must be at least 256
    bits; startup fails if it is shorter or blank.

  Tokens do not need to interoperate with Rails-issued tokens.
- **Header parsing.** A custom `BearerTokenResolver` accepts the legacy header forms
  (`Token <jwt>` and `Bearer <jwt>`).
- **Errors and principal.** A custom `AuthenticationEntryPoint` writes the legacy
  401 body. The authenticated user is injected with `@AuthenticationPrincipal` (or a
  small argument resolver over it), never read from request attributes.
- **Passwords.** `BCryptPasswordEncoder` behind a core `PasswordEncoder` interface.

## 5. Domain and persistence

- **Entities.** JPA entities in `module:core`: `User`, `Article`, `Comment`, `Tag`,
  and the follow and favorite relationships. They are mapped onto the legacy table
  and column names exactly (`users`, `articles`, `comments`, `tags`, `followers`,
  `articles_tags`, `articles_users`; snake_case columns) with `@Table` and
  `@Column`, so stored rows compare 1:1 with legacy.
- **Schema.** Flyway owns it (`V1__...sql` mirroring `db/schema.rb`, including its
  unique indexes and foreign keys). Hibernate `ddl-auto` is `validate`.
- **Queries.** Spring Data repositories with derived queries. Use
  `JpaSpecificationExecutor` with `Specification`s for the article list filters (tag,
  author, favorited) and `Pageable` for offset and limit. No string-built SQL.
- **No N+1 queries.** List endpoints load authors, tags and favorite counts in a
  bounded number of queries: `@EntityGraph`, a fetch join, or one batched aggregate
  query per page.
- **Services.** Domain services hold the business rules (ownership, follow and
  favorite idempotency, slug generation, tag find-or-create) and are
  `@Transactional` at the service boundary.
- **Timestamps.** `@CreatedDate` / `@LastModifiedDate` with JPA auditing, in UTC.

## 6. Configuration and operations

- **Properties.** Use Spring Boot's own: `server.port`, `spring.datasource.*`,
  `spring.datasource.hikari.*`, `logging.*`. App settings go in one
  `@ConfigurationProperties("conduit")` record (signing secret, token lifetime,
  CORS origins), validated at startup.
- **Profiles.** `default` (production-like), `dev` and `test`. Demo seed data loads
  only in `dev` and `test`, through an `ApplicationRunner`.
- **Request IDs and logging.** Request ids and access logging use a servlet filter
  with SLF4J MDC, or Micrometer tracing if present. No custom log formats copied
  from Rails.
- **Out of scope.** Rails environment files, Puma, mailer, ActiveStorage, Action
  Cable and jobs have no counterpart here.

## 7. Testing

- **Unit tests.** Core services, with in-memory fakes of the repository interfaces.
- **Persistence tests.** `@DataJpaTest` against PostgreSQL. Testcontainers when a
  Docker daemon exists; otherwise the local `conduit_test` database.
- **Web tests.** `@WebMvcTest` slices with `MockMvc` for the controllers and
  security, plus a few `@SpringBootTest(webEnvironment = RANDOM_PORT)` end-to-end
  tests.
- **Parity.** The ds2 parity harness is the contract check against legacy: status
  codes, fields and types, and stored rows.

## 8. Packages

```
io.conduit.core        model/ (entities, value objects)  service/  repository/ (interfaces)  error/
io.conduit.persistence jpa/ (Spring Data repos)  adapter/  spec/ (Specifications)
io.conduit.api         controller/  request/  response/  security/  error/  config/
```
