# Spec Delta

## ADDED Requirements

### Requirement: A malformed edge file is refused
When `analysis/depends.json` cannot be parsed, or is not a map from slugs to lists of slugs, `parity prepare` SHALL report `E_CONFIG` naming the file, exit 2, and write neither the index nor any acceptance file.

#### Scenario: A nested list
- **WHEN** `analysis/depends.json` holds `{"alpha": [["setup"]]}`
- **THEN** prepare reports `E_CONFIG` naming the file, exits 2, and writes no `INDEX.md` and no acceptance file

#### Scenario: A string instead of a list
- **WHEN** `analysis/depends.json` holds `{"alpha": "setup"}`
- **THEN** prepare reports `E_CONFIG` naming the file and writes no `INDEX.md`

## MODIFIED Requirements

### Requirement: Default edges plus optional authored ones
When a bootstrap change exists, gate-passed or not, every capability change SHALL depend on it by
construction. A run MAY add edges in an optional hand-edited
`analysis/depends.json` mapping group slug to depended-on slugs; `parity prepare` SHALL
validate them — an edge naming no proposed change is reported by name, an edge to a
gate-failed change is kept, and a cycle is `E_PLAN_CYCLE`, refusing to write the index. An
absent file SHALL mean default edges only.

#### Scenario: A diamond survives validation
- **WHEN** authored edges declare A before B and C, and B and C before D
- **THEN** prepare accepts them and no `E_PLAN_CYCLE` is reported

#### Scenario: A cycle refuses the index
- **WHEN** authored edges declare a cycle among two slugs
- **THEN** prepare reports `E_PLAN_CYCLE` naming the cycle and writes no `INDEX.md`

#### Scenario: A failed bootstrap still leads
- **WHEN** the bootstrap change `derive-setup` is gate-failed and `derive-alpha` is gate-passed
- **THEN** alpha's acceptance names `derive-setup` as a pending dependency, and `parity status` names no first implementable change

### Requirement: Order surfaces where work starts
Each change's acceptance checklist SHALL open with a confirm-deps section naming its
dependencies, marking each one that is not gate-passed as pending, and pointing at
`openspec/INDEX.md` for the order instead of carrying an index position; `parity status`
SHALL name the first implementable change — the first in index order whose dependencies are
all gate-passed.

#### Scenario: Status skips unready dependencies
- **WHEN** `parity status` runs while the bootstrap change is gate-passed and a authored-edge chain behind it is not
- **THEN** the named first implementable change is the first one in index order whose dependencies are all gate-passed

#### Scenario: A frozen checklist does not go stale
- **WHEN** `derive-alpha` was prepared and handed off after this change, and a repaired change `derive-aaa` is later prepared and sorts before it in `INDEX.md`
- **THEN** alpha's acceptance checklist, in the run and in the target, still states its dependencies correctly and names no index position
