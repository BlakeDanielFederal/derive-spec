# Spec Delta

## ADDED Requirements

### Requirement: Packet items are available as data
`ds2 packet items <run> [--group <slug>] [--carry-from <run>] [--json]` SHALL report the items `packet build` would write — per item `key`, `group`, `name`, `given`, `when`, `then`, `labels`, `disposition` (latest or null), `carried` (matched prior answers with their agreement) and `evidence` (current legacy evidence or null) — plus the clean rules per group, writing nothing. It SHALL refuse a partial catalog (`E_EXTRACT_PARTIAL`) and an ungrouped run (`E_CONFIG`) like `packet build`.

#### Scenario: Items match the packet
- **WHEN** `ds2 packet items <run> --json` and `ds2 packet build <run>` run over the same run
- **THEN** the item keys equal the packet's `ds2:item:` ids in order, each item's `labels` equal the packet's flag lines for it, and no file under the run changed after `packet items`

#### Scenario: Carried answers ride along
- **WHEN** `ds2 packet items <run-B> --carry-from <run-A> --json` runs where RULE-003 of B matches an answered rule of A
- **THEN** B's RULE-003 item lists the A rule with its disposition and note and `agree: true`, and `.derive-spec/carry.json` is written exactly as `packet build --carry-from` writes it

#### Scenario: Legacy evidence rides along
- **WHEN** the run's evidence store holds a current `contradicts` for RULE-014 and the run has no evidence for RULE-020
- **THEN** RULE-014's item carries `evidence.legacy: "contradicts"` and RULE-020's carries `evidence: null`, and a run with no acts or evidence store reports `evidence: null` for every item without reading either store

#### Scenario: Options from the config file
- **WHEN** `derive-spec.yaml` sets `output_dir: runs/flask` and `packet.group: auth` and `ds2 packet items --json` runs with no arguments
- **THEN** the items of group `auth` in `runs/flask` are reported, exactly as `ds2 packet items runs/flask --group auth --json` reports them

## MODIFIED Requirements

### Requirement: Item selection and labels are deterministic
Every packet label SHALL come from recorded state, inventing no calls: a `suspectedDefect` → "possible legacy bug: keep or fix"; below-High confidence → "confirm as described" with the SME question; a P0 in `coverage.p0Unjudged` → "the P0 panel did not judge this rule"; a current legacy `contradicts` → "legacy contradicts this rule" with its reason; carried answers or judgments → "carried from run <run-id>". Every other unanswered rule SHALL enter only through its group's bulk question.

#### Scenario: Clean rules appear only in the bulk question
- **WHEN** a group's five rules are all High-confidence with no defects, SME questions, or unjudged P0s, and none carries anything from a prior run
- **THEN** the packet lists none of them individually and shows one bulk question naming all five ids

#### Scenario: A rule carries two labels
- **WHEN** a P0 rule has both a suspected defect and an unjudged panel flag
- **THEN** its packet item lists both labels

#### Scenario: A carried clean rule is listed on its own
- **WHEN** a clean High-confidence rule matches a prior run's answered rule
- **THEN** it is listed individually with the label "carried from run <run-id>" and left out of its group's bulk question

#### Scenario: A contradicted clean rule is listed on its own
- **WHEN** the legacy check's newest evidence for a clean High-confidence rule is `contradicts` with the reason "legacy answered 422"
- **THEN** `packet build` and `packet items` list it individually with the label "legacy contradicts this rule: legacy answered 422", `packet status` counts it as a call needed, and once newer evidence `holds` it returns to the bulk question

#### Scenario: An unreadable evidence store is never read as no contradiction
- **WHEN** the run's `.derive-spec/evidence.json` cannot be read
- **THEN** `packet build`, `packet items` and `packet status` exit 2 with `E_CONFIG` naming the store
