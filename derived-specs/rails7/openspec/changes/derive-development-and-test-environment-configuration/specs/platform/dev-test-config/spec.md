# Spec Delta

## Purpose

Defines the behavior of the development and test environments so that developers get fast feedback and visible failures, and automated test runs are deterministic, isolated from external side effects, and strict about errors.

## ADDED Requirements

### Requirement: Development reloads code and does not eager load (RULE-041)
In the development environment, the system SHALL reload code when it changes and SHALL NOT eagerly load code at boot.

**Legacy**: RULE-041 — `config/environments/development.rb:9-12`

#### Scenario: Code changes while running
- **WHEN** application code is changed in development
- **THEN** the change is picked up by reloading without restarting the application

#### Scenario: Application boots in development
- **WHEN** the application boots in development
- **THEN** application code is not eagerly loaded

### Requirement: Development shows full errors and server timing (RULE-073)
In the development environment, the system SHALL show detailed error pages and SHALL include Server-Timing headers on handled requests.

**Legacy**: RULE-073 — `config/environments/development.rb:15-18`

#### Scenario: Request handled in development
- **WHEN** a request is handled in development
- **THEN** the response includes a Server-Timing header

#### Scenario: Request fails in development
- **WHEN** a request raises an error in development
- **THEN** a detailed error page is shown

### Requirement: Development fails loudly on pending migrations (RULE-018)
In the development environment, the system MUST raise an error and reject page loads while unapplied migrations exist, until the migrations are run.

**Legacy**: RULE-018 — `config/environments/development.rb:51-51`

#### Scenario: Page loaded with pending migrations
- **WHEN** a page is loaded in development and there are unapplied migrations
- **THEN** an error is raised and the request is rejected

#### Scenario: Migrations applied
- **WHEN** the pending migrations have been run and a page is loaded
- **THEN** the page is served without a migration error

### Requirement: Development caching is toggled by a marker file (RULE-074)
In the development environment, the system SHALL enable caching only when the marker file tmp/caching-dev.txt exists, checked once at boot. When enabled, it SHALL use a memory store cache and serve static files with Cache-Control public, max-age=172800 (2 days).

**Legacy**: RULE-074 — `config/environments/development.rb:22-31`

#### Scenario: Marker file present at boot
- **WHEN** the application boots in development and tmp/caching-dev.txt exists
- **THEN** a memory store cache is used and static files are served with Cache-Control public, max-age=172800

#### Scenario: Marker file created after boot
- **WHEN** tmp/caching-dev.txt is created after the application has booted
- **THEN** caching behavior does not change until the next boot

### Requirement: Development ignores mail errors and logs deprecations (RULE-075)
In the development environment, the system SHALL NOT raise an error when mail delivery fails, and SHALL log deprecation notices. The disallowed-deprecation list is empty, so no deprecation is raised.

**Legacy**: RULE-075 — `config/environments/development.rb:37-48`

#### Scenario: Mail delivery fails
- **WHEN** a mail delivery fails in development
- **THEN** no error is raised

#### Scenario: Deprecation fires
- **WHEN** a deprecation notice fires in development
- **THEN** it is logged and not raised

### Requirement: Test environment raises exceptions and disables CSRF and caching (RULE-062)
In the test environment, the system SHALL raise exceptions rather than render error pages, skip request forgery checks, and disable caching using a null cache store.

**Legacy**: RULE-062 — `config/environments/test.rb:26-34`

#### Scenario: Exception during a test request
- **WHEN** a request raises an exception in the test environment
- **THEN** the exception is raised rather than rendered

#### Scenario: Request without forgery token
- **WHEN** a state-changing request without a forgery token is made in tests
- **THEN** the request is not rejected by forgery protection

#### Scenario: Cache write in tests
- **WHEN** a value is cached in the test environment
- **THEN** the null store retains nothing

### Requirement: Test emails are captured and not delivered (RULE-063)
In the test environment, the system SHALL add sent mail to the in-memory deliveries list and MUST NOT send it.

**Legacy**: RULE-063 — `config/environments/test.rb:44-44`

#### Scenario: Mail sent in tests
- **WHEN** a mail is sent in the test environment
- **THEN** it appears in ActionMailer::Base.deliveries and is not delivered externally

### Requirement: Test static file serving has a 1-hour cache header (RULE-004)
In the test environment, the system SHALL serve static files with Cache-Control public, max-age=3600.

**Legacy**: RULE-004 — `config/environments/test.rb:20-23`

#### Scenario: Static file requested in tests
- **WHEN** a static file is requested in the test environment
- **THEN** the response has Cache-Control public, max-age=3600

### Requirement: Test eager loading only in CI (RULE-080)
In the test environment, the system SHALL eagerly load code only when the CI environment variable is non-blank.

**Legacy**: RULE-080 — `config/environments/test.rb:17-17`

#### Scenario: CI variable set
- **WHEN** the test environment boots with CI non-blank
- **THEN** eager loading is enabled

#### Scenario: CI variable absent or blank
- **WHEN** the test environment boots with CI unset or blank
- **THEN** eager loading is not enabled

### Requirement: Test deprecations go to stderr (RULE-081)
In the test environment, the system SHALL print deprecation notices to stderr and SHALL NOT raise them. The disallowed-deprecation list is empty.

**Legacy**: RULE-081 — `config/environments/test.rb:47-53`

#### Scenario: Deprecation fires in tests
- **WHEN** a deprecation notice fires in the test environment
- **THEN** it is printed to stderr and not raised
