# Spec Delta

## ADDED Requirements

### Requirement: One-shot dispositions
`ds2 packet set <run|target> <key> <keep|change|skip|not-sure> [--note <text>]` SHALL validate as ingest does — a key outside the run's catalog and its reconciled keys is `E_PACKET_UNKNOWN`, a value outside the vocabulary `E_PACKET_VOCAB`, and `change` or `skip` without a note `E_PACKET_NOTE_REQUIRED` — and SHALL append one entry to the run's dispositions store, its note verbatim and its provenance recorded as `set`; the latest answer per key wins.

#### Scenario: A deviation is backed in one command
- **WHEN** `ds2 packet set <target> RULE-003 change --note "count via SQL aggregate, same result"` runs
- **THEN** the run's dispositions store gains a `change` entry for RULE-003 with that note byte-identical and provenance `set`

#### Scenario: A hand key takes a disposition
- **WHEN** `ds2 packet set <target> derive-article-favorites/h1 skip --note "not ported"` runs for a key classified `added`
- **THEN** the store gains a `skip` entry for that key

#### Scenario: A bare skip is refused
- **WHEN** `ds2 packet set <run> RULE-013 skip` runs without `--note`
- **THEN** an `E_PACKET_NOTE_REQUIRED` finding names RULE-013 and nothing is recorded
