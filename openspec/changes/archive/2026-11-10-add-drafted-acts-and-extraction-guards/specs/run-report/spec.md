# Spec Delta

## ADDED Requirements

### Requirement: The report shows acts and legacy evidence
When the run has an acts store, PIPELINE_REPORT.md SHALL hold a `## Legacy evidence` section with the counts of drafted, hand and missing acts, the current `legacy`, `coverage` and `mutation` results by word, and one line per rule whose current evidence is `contradicts`, `broken`, `missed` or `survived`. The `ds2 status` payload SHALL carry the same counts under `acts`. A run with no acts store SHALL get neither.

#### Scenario: A contradiction is in the report
- **WHEN** RULE-018's current `legacy` evidence is `contradicts` and `ds2 report <out>` runs
- **THEN** the `## Legacy evidence` section lists RULE-018 with `contradicts` and counts it under legacy results

#### Scenario: A run without acts is unchanged
- **WHEN** `ds2 report <out>` runs over a run with no `analysis/acts.json`
- **THEN** the report holds no `## Legacy evidence` heading and the status payload has no `acts` key

### Requirement: The report shows decision sites
When the run has a site inventory, PIPELINE_REPORT.md SHALL hold a `## Decision sites` section with the totals of cited, not-a-rule and open sites, the uninventoried file count, and the five files with the most open sites. The `ds2 status` payload SHALL carry the totals under `sites`. A run with no inventory SHALL get neither.

#### Scenario: Open sites are summarized
- **WHEN** the inventory holds 120 sites of which 20 are open, 12 of them in `conduit/articles/serializers.py`
- **THEN** the `## Decision sites` section reads 20 open of 120 and lists `conduit/articles/serializers.py` first with 12
