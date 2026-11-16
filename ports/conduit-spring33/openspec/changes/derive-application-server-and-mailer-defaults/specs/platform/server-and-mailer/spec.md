# Spec Delta

## Purpose

Defines the shared infrastructure defaults of the application: how the application server listens, runs and scales, and how outgoing email is addressed and laid out. Operators and mailer authors rely on these defaults when no explicit configuration is given.

## ADDED Requirements

### Requirement: Default sender address for outgoing email (RULE-070)
When a mailer built on the common mailer base does not set its own from address, the system MUST set the From header of the email to from@example.com. A mailer or an individual mail call MAY override this default.

**Legacy**: RULE-070 — `app/mailers/application_mailer.rb:2-2` in `ApplicationMailer`

#### Scenario: Mailer without its own sender
- **WHEN** an email is built from a mailer that inherits from the common mailer base and does not set its own from address
- **THEN** the From header of the email is from@example.com

#### Scenario: Sender overridden
- **WHEN** a mailer or an individual mail call sets its own from address
- **THEN** the From header uses the overriding address instead of from@example.com

### Requirement: Shared mailer layout (RULE-071)
The system SHALL wrap the body of every email built from a mailer that inherits from the common mailer base in the layout named "mailer".

**Legacy**: RULE-071 — `app/mailers/application_mailer.rb:3-3` in `ApplicationMailer`

#### Scenario: Email body rendered with shared layout
- **WHEN** the body of an email from a mailer inheriting from the common mailer base is rendered
- **THEN** the content is wrapped by the "mailer" layout

### Requirement: Development worker timeout (RULE-082)
While the server runs in the development environment, or when no environment is set, the system SHALL terminate an unresponsive worker after 3600 seconds. In other environments this timeout is not applied and the server's own default timeout governs.

**Legacy**: RULE-082 — `config/puma.rb:14-14`

#### Scenario: Unresponsive worker in development
- **WHEN** the environment is development and a worker is unresponsive
- **THEN** the worker is terminated after 3600 seconds

#### Scenario: Unresponsive worker with no environment set
- **WHEN** no environment is set (defaulting to development) and a worker is unresponsive
- **THEN** the worker is terminated after 3600 seconds

#### Scenario: Other environment
- **WHEN** the environment is not development and a worker is unresponsive
- **THEN** the 3600-second timeout is not applied and the server's own default timeout governs

### Requirement: Listening port, environment and pidfile defaults (RULE-083)
When the server starts, the system SHALL use port 3000 if no port is configured, the development environment if no environment is configured, and the process-id file tmp/pids/server.pid if no pidfile is configured.

**Legacy**: RULE-083 — `config/puma.rb:18-25`

#### Scenario: No configuration supplied
- **WHEN** the server starts with PORT, RAILS_ENV and PIDFILE unset
- **THEN** it listens on port 3000, runs in the development environment and uses tmp/pids/server.pid as its pidfile

#### Scenario: Explicit configuration supplied
- **WHEN** the server starts with PORT, RAILS_ENV or PIDFILE set
- **THEN** the configured value is used in place of the corresponding default

### Requirement: Server concurrency limits (RULE-084)
When the server starts, the system SHALL use a maximum of 5 threads if RAILS_MAX_THREADS is unset, and SHALL use a minimum thread count equal to the maximum if RAILS_MIN_THREADS is unset.

**Legacy**: RULE-084 — `config/puma.rb:7-9`

#### Scenario: No thread configuration
- **WHEN** the server starts with RAILS_MAX_THREADS and RAILS_MIN_THREADS unset
- **THEN** the maximum is 5 threads and the minimum is 5 threads

#### Scenario: Only maximum configured
- **WHEN** the server starts with RAILS_MAX_THREADS set and RAILS_MIN_THREADS unset
- **THEN** the minimum thread count equals the configured maximum
