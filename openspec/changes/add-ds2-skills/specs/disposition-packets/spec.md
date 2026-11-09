# Spec Delta

## ADDED Requirements

### Requirement: Packet items are available as data
`ds2 packet items <run> [--group <slug>] [--carry-from <run>] [--json]` SHALL report the items `packet build` would write — per item `key`, `group`, `name`, `given`, `when`, `then`, `labels`, `disposition` (latest answer or null) and `carried` (matched prior rules with run, disposition, note, agreement) — plus the clean rules per group, writing nothing. It SHALL refuse a partial catalog (`E_EXTRACT_PARTIAL`) and an ungrouped run (`E_CONFIG`) like `packet build`.

#### Scenario: Items match the packet
- **WHEN** `ds2 packet items <run> --json` and `ds2 packet build <run>` run over the same run
- **THEN** the item keys equal the packet's `ds2:item:` ids in order, each item's `labels` equal the packet's flag lines for it, and no file under the run changed after `packet items`

#### Scenario: Carried answers ride along
- **WHEN** `ds2 packet items <run-B> --carry-from <run-A> --json` runs where RULE-003 of B matches an answered rule of A
- **THEN** B's RULE-003 item lists the A rule with its disposition and note and `agree: true`, and `.derive-spec/carry.json` is written exactly as `packet build --carry-from` writes it
