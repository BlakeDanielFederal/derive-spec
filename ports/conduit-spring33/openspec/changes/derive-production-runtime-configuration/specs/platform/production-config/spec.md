# Spec Delta

## Purpose

Defines the production runtime policy for the application: code loading, error disclosure, static file serving, upload storage, schema handling, log content and format, localization fallback and mailer caching. Operators and downstream systems rely on it for predictable production behavior.

## ADDED Requirements

### Requirement: Production loads all code once at boot with no reloading (RULE-035)
In production, the system SHALL load all application code up front when it boots and keep it in memory, so that code changes take effect only after a restart.

**Legacy**: RULE-035 — `config/environments/production.rb:7-13`

#### Scenario: Code is loaded at boot
- **WHEN** the application boots in production
- **THEN** all application code is loaded at startup and cached

#### Scenario: Code change requires restart
- **WHEN** application code is changed while the production application is running
- **THEN** the running application continues to use the previously loaded code until it is restarted

#### Scenario: Rake tasks ignore up-front loading
- **WHEN** a rake task runs in production
- **THEN** the up-front loading of all code is not applied to that task

### Requirement: Production shows only a generic error response (RULE-058)
In production, the system MUST respond to a request that raises an error with the generic error response and MUST NOT show the detailed debug report.

**Legacy**: RULE-058 — `config/environments/production.rb:16-16`

#### Scenario: Request raises an error
- **WHEN** a request raises an error in production
- **THEN** the generic error response is shown
- **THEN** no detailed debug report is shown

### Requirement: Static file serving is opt-in via environment variable (RULE-059)
In production, the system SHALL serve static files only when the static-file-serving environment variable (RAILS_SERVE_STATIC_FILES) is set to a non-blank value. A blank or whitespace-only value MUST count as not set.

**Legacy**: RULE-059 — `config/environments/production.rb:24-24`

#### Scenario: Variable set to a value
- **WHEN** RAILS_SERVE_STATIC_FILES is set to a non-blank value in production
- **THEN** static file serving is on

#### Scenario: Variable blank or whitespace
- **WHEN** RAILS_SERVE_STATIC_FILES is empty or contains only whitespace
- **THEN** static file serving is treated as not enabled

#### Scenario: Variable unset
- **WHEN** RAILS_SERVE_STATIC_FILES is not set
- **THEN** static file serving is not enabled

### Requirement: Uploaded files are stored on local disk (RULE-060)
In production, the system SHALL save files uploaded through the file-upload facility to the local disk storage service defined in the storage configuration.

**Legacy**: RULE-060 — `config/environments/production.rb:34-34`

#### Scenario: File upload in production
- **WHEN** a file is uploaded in production
- **THEN** it is saved to the local disk storage service

### Requirement: Production schema file is not regenerated after migrations (RULE-061)
In production, the system MUST NOT regenerate the schema file after a migration runs.

**Legacy**: RULE-061 — `config/environments/production.rb:85-85`

#### Scenario: Migration runs in production
- **WHEN** a migration runs in production
- **THEN** the schema file is not regenerated

### Requirement: Sensitive request parameters are masked in logs (RULE-064)
The system SHALL replace with [FILTERED] the value of any request parameter whose name contains one of the fragments passw, secret, token, _key, crypt, salt, certificate, otp or ssn when request parameters are written to the log. Matching MUST be by substring of the parameter name, and these fragments MUST be added to any filters already configured.

**Legacy**: RULE-064 — `config/initializers/filter_parameter_logging.rb:6-8`

#### Scenario: Password parameter
- **WHEN** a request carrying a parameter named password is logged
- **THEN** the logged value is [FILTERED]

#### Scenario: Partial name match
- **WHEN** a request carrying a parameter named password_confirmation or api_key is logged
- **THEN** the logged value is [FILTERED]

#### Scenario: Non-sensitive parameter
- **WHEN** a request carrying a parameter whose name contains none of the fragments is logged
- **THEN** the logged value is shown unchanged

### Requirement: Production log level and request tagging (RULE-076)
In production, the system SHALL log only messages at info level and above, and SHALL tag each log line with the request identifier.

**Legacy**: RULE-076 — `config/environments/production.rb:46-49`

#### Scenario: Debug message suppressed
- **WHEN** the application writes a debug-level message in production
- **THEN** the message is not logged

#### Scenario: Info message tagged
- **WHEN** the application writes an info-level message while handling a request
- **THEN** the log line is tagged with the request identifier

### Requirement: Production falls back to default locale and does not cache mailer fragments (RULE-077)
In production, the system SHALL use the default-locale text when a translation is missing, and MUST NOT use fragment caching when rendering mailers.

**Legacy**: RULE-077 — `config/environments/production.rb:58-66`

#### Scenario: Missing translation
- **WHEN** a translation is missing for the active locale in production
- **THEN** the default-locale text is used

#### Scenario: Mailer renders
- **WHEN** a mailer renders in production
- **THEN** mailer fragment caching is not used

### Requirement: Production suppresses deprecation reports and uses the standard log formatter (RULE-078)
In production, the system MUST NOT report deprecations, and SHALL format log lines with the standard full log formatter.

**Legacy**: RULE-078 — `config/environments/production.rb:69-72`

#### Scenario: Deprecated API used
- **WHEN** a deprecated API is used in production
- **THEN** no deprecation is reported

#### Scenario: Log line written
- **WHEN** a log line is written in production
- **THEN** it uses the standard full log formatter

### Requirement: Production logs to standard output when requested (RULE-079)
In production, when the stdout-logging environment variable (RAILS_LOG_TO_STDOUT) is set to a non-blank value, the system SHALL write logs to standard output with the default formatter and tagged logging. When it is unset, the default file logger MUST be used.

**Legacy**: RULE-079 — `config/environments/production.rb:78-82`

#### Scenario: Stdout logging enabled
- **WHEN** RAILS_LOG_TO_STDOUT is non-blank in production
- **THEN** logs are written to standard output with the default formatter and tagged logging

#### Scenario: Stdout logging not enabled
- **WHEN** RAILS_LOG_TO_STDOUT is unset in production
- **THEN** the default file logger is used
