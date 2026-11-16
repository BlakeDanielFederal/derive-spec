# Proposal

## Why

The legacy system's production behavior for code loading, error disclosure, logging, static files, upload storage, localization, and schema management is defined only by scattered environment settings. The rebuilt system needs these operational policies stated as explicit, verifiable requirements. Without them, production could drift from legacy behavior, for example by exposing detailed error reports or logging sensitive request values.

## What Changes

- Define how production loads code: everything is loaded up front at boot and kept in memory, so code changes take effect only after a restart (RULE-035).
- Define error disclosure: production users see only a generic error response, never the detailed debug report (RULE-058).
- Define static file serving as opt-in: it is enabled only when the controlling environment variable is set to a non-blank value (RULE-059).
- Define upload storage: files uploaded in production are saved to local disk. Whether local disk suits production, for example with multiple instances or redeploys, is an open question for design.md (RULE-060).
- Define schema handling: running a migration in production does not regenerate the schema file (RULE-061).
- Define log hygiene: request parameters whose names contain the configured sensitive fragments (password, secret, token, key, crypt, salt, certificate, otp, ssn) are masked as [FILTERED] in logs (RULE-064).
- Define log verbosity and tagging: production logs info level and above, and each line is tagged with the request identifier (RULE-076).
- Define production localization and mailer behavior: a missing translation falls back to the default locale, and mailer fragment caching is off (RULE-077).
- Define deprecation and log format behavior: deprecation reports are suppressed and log lines use the standard full formatter (RULE-078).
- Define the log destination: when the stdout-logging variable is non-blank, logs go to standard output with tagged logging. Otherwise the default file logging applies (RULE-079).

No breaking changes. This change records existing legacy behavior.

**Out of scope:** development and test environment settings, except where they are cited for contrast. Also out of scope are hosting and deployment infrastructure, web server and proxy setup, and the contents of the storage service definitions.

## Capabilities

### New Capabilities
- `platform/production-config`: Production runtime policy covering code loading (RULE-035), error disclosure (RULE-058), opt-in static file serving (RULE-059), upload storage location (RULE-060), schema dump behavior (RULE-061), sensitive parameter masking in logs (RULE-064), log level, tagging, formatter and destination (RULE-076, RULE-078, RULE-079), and locale fallback with mailer caching (RULE-077).

### Modified Capabilities

None.

## Impact

- **Legacy sources:** `config/environments/production.rb` (lines 7-13, 16, 24, 34, 46-49, 58-66, 69-72, 78-82, 85) and `config/initializers/filter_parameter_logging.rb` (lines 6-8).
- **Rebuilt system:** the production runtime configuration, including startup behavior, error responses, logging, and storage of uploads.
- **Operations:** the environment variables that toggle static file serving and stdout logging must be preserved or consciously replaced.
- **APIs and dependencies:** no external API changes and no new dependencies.
- **Open questions:** the suitability of local-disk upload storage is deferred to design.md (RULE-060).
