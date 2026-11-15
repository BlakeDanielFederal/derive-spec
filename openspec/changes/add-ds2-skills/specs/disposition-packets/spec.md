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
