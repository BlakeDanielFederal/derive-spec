# Design

## Context

See proposal.md - Why. This change records the production runtime policy of the legacy Rails app. That policy lives in two places: `config/environments/production.rb` and `config/initializers/filter_parameter_logging.rb`. There is no code to port. The rebuilt system has to reproduce a set of settings that the framework applies at boot, and each setting is a verifiable behavior.

Constraints that shape the approach:

- Most settings are static values fixed at boot. Two depend on environment variables (`RAILS_SERVE_STATIC_FILES`, `RAILS_LOG_TO_STDOUT`), and both are tested for a non-blank value.
- Several behaviors come from the framework's defaults, not from these files. Examples are nested-parameter filtering, and rake tasks ignoring `eager_load`. The specs can state these behaviors, but the legacy files do not prove them.
- Development and test set some of the same keys differently, such as `consider_all_requests_local` and the Active Storage service. They are out of scope except as contrast.

## Goals / Non-Goals

**Goals:**
- Express each production policy as a testable contract that the rebuilt runtime can be checked against (see specs and Rule Details).
- Keep operator-facing behavior the same: the two environment toggles, the log destination, and the log content.
- Keep security-relevant defaults safe: generic errors for users, and sensitive parameters masked in logs.

**Non-Goals:**
- Do not redesign hosting, proxying, or deployment.
- Do not decide whether local-disk storage should be replaced (see Open Questions).
- Do not define the contents of the storage service definitions.
- Do not add new configuration knobs or change defaults.

## Decisions

1. **Keep the policy as declarative configuration applied at boot, not runtime logic.**
   Every rule except the two environment toggles is a fixed value. Keeping them declarative preserves the legacy property that behavior is determined at startup and is inspectable in one place.
   *Alternative:* per-request or dynamically switched settings. Rejected because it adds complexity and no rule asks for it.

2. **Load all code up front, with no reloading (RULE-035).**
   The rule fixes eager loading and class caching on. Code changes therefore require a restart, and the deployment process must restart the app. This trades live editing for predictable latency and early load failures.
   *Alternative:* lazy loading with reloading. Rejected because it contradicts the rule.

3. **Treat generic error responses as a hard default (RULE-058).**
   Detailed debug reports are never shown in production. Error detail goes to logs, not to the client. This is a disclosure control, so it is not made configurable.

4. **Make static file serving and stdout logging opt-in through non-blank environment variables (RULE-059, RULE-079).**
   This matches the legacy convention, where a blank or whitespace-only value counts as unset. Keeping the same variable names avoids breaking existing deployment tooling, as the proposal's Operations note requires.
   *Alternative:* always on, or a new configuration mechanism. Rejected because it changes operator-facing behavior without a requirement.

5. **Log filtering by substring match on parameter names, appended to any existing filters (RULE-064).**
   Partial matching means variants such as `password_confirmation` are covered without being listed. Appending keeps filters set elsewhere. The rebuilt system should keep both properties, so that adding a fragment never silently drops an existing one.
   *Alternative:* an exact-name allowlist. Rejected because it misses variants.

6. **Fix log verbosity and format together (RULE-076, RULE-078, RULE-079).**
   Production logs info and above, tags each line with the request id, suppresses deprecation reports, and uses the standard full formatter. When logging to stdout, tagged logging is kept. This supports correlating lines per request and collecting logs from the process stream.

7. **Do not regenerate the schema file after production migrations (RULE-061).**
   A production migration must not rewrite the checked-in schema, because the schema file is a development artifact.

8. **Fall back to the default locale on missing translations, and leave mailer fragment caching off (RULE-077).**
   Users see default-locale text, not a missing-translation marker.

9. **Record local-disk upload storage as the current behavior and flag its suitability (RULE-060).**
   The spec states the legacy behavior. Whether it should persist is a deployment decision recorded as an open question.
   *Alternative:* specify a cloud storage service. Rejected because it would invent a requirement the legacy code does not have.

## Risks / Trade-offs

- [Local-disk uploads are lost or split across instances on redeploy or horizontal scaling] → Flagged under Open Questions. Until it is answered, run a single instance with a persistent volume, or confirm the target's storage model.
- [Restart needed for every code change (RULE-035)] → The deployment process must always restart the app. Document this for operators.
- [A blank or whitespace-only toggle value silently leaves static serving or stdout logging off] → Document the non-blank rule, and verify toggles in deployment checks.
- [Filter fragments are substring-based, so they may mask more than intended (for example `_key` or `otp` inside other names) or miss sensitive names that match no fragment] → Accept this as legacy behavior. Review the fragment list if new sensitive parameter names are introduced.
- [Reliance on framework default behavior (nested parameter filtering, rake ignoring eager_load)] → Include a verification case for each in the rebuilt system, because the legacy files do not prove them.
- [Info-level logging omits debug detail during incidents] → Accepted legacy trade-off. Detail comes from the request-id tag and the error pipeline.

## Rule Details

- RULE-035 → Production loads code once, up front, with no reloading → config/environments/production.rb:7-13
- RULE-058 → Production hides detailed error reports → config/environments/production.rb:16-16
- RULE-059 → Production static file serving is opt-in via environment variable → config/environments/production.rb:24-24
- RULE-060 → Uploaded files stored on local disk in every environment → config/environments/production.rb:34-34
- RULE-061 → Production schema is not dumped after migrations → config/environments/production.rb:85-85
- RULE-064 → Sensitive request parameters are masked in logs → config/initializers/filter_parameter_logging.rb:6-8
- RULE-076 → Production log level and request tagging → config/environments/production.rb:46-49
- RULE-077 → Production locale fallback and mailer caching → config/environments/production.rb:58-66
- RULE-078 → Production suppresses deprecation reports and uses full log formatter → config/environments/production.rb:69-72
- RULE-079 → Production logs to stdout when requested → config/environments/production.rb:78-82

## Open Questions

- RULE-060 (Medium confidence): Is local-disk storage acceptable for production uploads, for example across multiple instances or redeploys? The answer decides whether the rebuilt system keeps this behavior or swaps the storage service. It also affects deployment planning.
- RULE-060 (naming inconsistency, suspected defect): The rule title says "every environment", but the cited evidence shows the test environment uses `:test` (test.rb:37) while only development and production use `:local`. Confirm the intended scope. The spec text should describe production only.
- RULE-058 (panel note): The priority was demoted from P0 by the panel. Line 16 sets the flag to false, which matches the rule. Confirm that the generic error page (such as public/500.html) is actually present and served in the legacy app, since the cited file only sets the flag.
- RULE-064 (framework behavior, not visible in the cited file): Nested parameters are said to be filtered by the Rails default. Confirm this against the target's logging layer.
- RULE-035 (framework behavior, not visible in the cited file): The comment says rake tasks ignore `eager_load`. Confirm this when the rebuilt system's task runner is chosen.
